from __future__ import annotations

import asyncio
import threading
from collections.abc import Coroutine, Iterator
from types import TracebackType
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from ._generated.models import RealtimeToken
from ._realtime import (
    DEFAULT_REALTIME_TIMEOUT,
    AsyncRealtime,
    AsyncSubscription,
    CandleEvent,
    DrawingEvent,
    FillEvent,
    LayoutEvent,
    OrderEvent,
    PositionEvent,
    QuoteEvent,
    Resync,
    TradesEvent,
    TradingAccountEvent,
)
from .timeframe import Timeframe

if TYPE_CHECKING:
    from ._client import TesseractPro

__all__ = ["Realtime", "Subscription"]

E = TypeVar("E")
R = TypeVar("R")


class Subscription(Generic[E]):
    """A subscription to one channel; iterate it for typed events.

    `for event in sub` subscribes on first use, blocks for each event and
    yields `Resync` when events were missed. It raises the same errors as
    `AsyncSubscription` and stops after `unsubscribe()`.
    """

    def __init__(self, realtime: Realtime, subscription: AsyncSubscription[E]) -> None:
        self._realtime = realtime
        self._async = subscription

    @property
    def channel(self) -> str:
        return self._async.channel

    def subscribe(self) -> None:
        """Subscribes and waits until the subscription is active (or raises)."""
        self._realtime._run(self._async.subscribe())

    def unsubscribe(self) -> None:
        """Ends the subscription; iteration stops."""
        self._realtime._run(self._async.unsubscribe())

    def __enter__(self) -> Subscription[E]:
        self.subscribe()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.unsubscribe()

    def __iter__(self) -> Iterator[E | Resync]:
        return self

    def __next__(self) -> E | Resync:
        try:
            return self._realtime._run(self._async.__anext__())
        except StopAsyncIteration:
            raise StopIteration from None


class Realtime:
    """A realtime connection of one API key, for synchronous code.

    The connection runs on an event loop in a background thread; methods block
    until done. It connects on first use (or `connect()`), refreshes its token
    before it expires, and is closed with `close()` or a `with` block.
    """

    def __init__(self, client: TesseractPro, *, timeout: float = DEFAULT_REALTIME_TIMEOUT) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name="tesseractpro-realtime", daemon=True
        )
        self._thread.start()
        self._closed = False

        async def token() -> RealtimeToken:
            # The REST call blocks; it runs on the loop's default executor.
            return await asyncio.get_running_loop().run_in_executor(
                None, client.realtime_tokens.create
            )

        self._async = AsyncRealtime(token, timeout=timeout)

    @property
    def token(self) -> RealtimeToken | None:
        """The connection token in use (its `channels` list what the key may read)."""
        return self._async.token

    def connect(self) -> None:
        """Gets a token and connects; raises the API error if no token is issued."""
        self._run(self._async.connect())

    def close(self) -> None:
        """Ends every subscription and the connection, and stops the thread."""
        if self._closed:
            return
        self._closed = True
        try:
            self._run(self._async.close())
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
            self._loop.close()

    def __enter__(self) -> Realtime:
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def quotes(self, market: str) -> Subscription[QuoteEvent]:
        """Latest price and 24-hour change of a market (`api_quotes:<market>`)."""
        return Subscription(self, self._async.quotes(market))

    def candles(self, market: str, timeframe: str | Timeframe) -> Subscription[CandleEvent]:
        """The forming candle, then each closed one (`api_candles:<market>:<timeframe>`)."""
        return Subscription(self, self._async.candles(market, timeframe))

    def trades(self, market: str) -> Subscription[TradesEvent]:
        """Batches of executed trades of a market that records them (`api_trades:<market>`)."""
        return Subscription(self, self._async.trades(market))

    def layouts(self) -> Subscription[LayoutEvent]:
        """Layout events of the key's owner (`api_layouts:<user_id>`, `layouts:read`)."""
        return Subscription(self, self._async.layouts())

    def drawings(self) -> Subscription[DrawingEvent]:
        """Drawing events of the key's owner (`api_drawings:<user_id>`, `drawings:read`)."""
        return Subscription(self, self._async.drawings())

    def orders(self) -> Subscription[OrderEvent]:
        """Order changes of the owner's paper trading accounts (`api_orders:<user_id>`,
        `trading:read`); a `Resync` after every subscribe, the first included."""
        return Subscription(self, self._async.orders())

    def fills(self) -> Subscription[FillEvent]:
        """Fills of the owner's paper trading accounts (`api_fills:<user_id>`,
        `trading:read`); a `Resync` after every subscribe, the first included."""
        return Subscription(self, self._async.fills())

    def positions(self) -> Subscription[PositionEvent]:
        """Open positions, closes and margin warnings (`api_positions:<user_id>`,
        `trading:read`); a `Resync` after every subscribe, the first included."""
        return Subscription(self, self._async.positions())

    def trading_accounts(self) -> Subscription[TradingAccountEvent]:
        """Balances and account changes (`api_trading_accounts:<user_id>`,
        `trading:read`); a `Resync` after every subscribe, the first included."""
        return Subscription(self, self._async.trading_accounts())

    def _run(self, coro: Coroutine[Any, Any, R]) -> R:
        if self._closed and not self._loop.is_running():
            coro.close()
            raise RuntimeError("the realtime connection is closed")
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result()
