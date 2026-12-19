from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Generic, TypeVar, cast

import centrifuge
from pydantic import ValidationError as _PydanticValidationError

from ._base import APIModel
from ._errors import (
    AuthenticationError,
    PermissionDeniedError,
    PlanRequiredError,
    TesseractProError,
)
from ._generated.events import (
    BalanceEnvelope,
    CandleEnvelope,
    DrawingDeletedEnvelope,
    DrawingEnvelope,
    DrawingsClearedEnvelope,
    FillEnvelope,
    LayoutDeletedEnvelope,
    LayoutEnvelope,
    MarginWarningEnvelope,
    OrderEnvelope,
    PositionClosedEnvelope,
    PositionsEnvelope,
    QuoteEnvelope,
    TradesEnvelope,
    TradingAccountDeletedEnvelope,
    TradingAccountEnvelope,
)
from ._generated.models import RealtimeToken
from .timeframe import Timeframe
from .timeframe import timeframe as _timeframe

__all__ = [
    "AsyncRealtime",
    "AsyncSubscription",
    "CandleEvent",
    "DrawingEvent",
    "FillEvent",
    "LayoutEvent",
    "OrderEvent",
    "PositionEvent",
    "QuoteEvent",
    "RealtimeDisconnectedError",
    "RealtimeError",
    "Resync",
    "SubscriptionLimitError",
    "SubscriptionPermissionError",
    "TradesEvent",
    "TradingAccountEvent",
]

logger = logging.getLogger("tesseractpro.realtime")

DEFAULT_REALTIME_TIMEOUT = 10.0

QuoteEvent = QuoteEnvelope
CandleEvent = CandleEnvelope
TradesEvent = TradesEnvelope
LayoutEvent = LayoutEnvelope | LayoutDeletedEnvelope
DrawingEvent = DrawingEnvelope | DrawingDeletedEnvelope | DrawingsClearedEnvelope
OrderEvent = OrderEnvelope
FillEvent = FillEnvelope
PositionEvent = PositionsEnvelope | PositionClosedEnvelope | MarginWarningEnvelope
TradingAccountEvent = BalanceEnvelope | TradingAccountEnvelope | TradingAccountDeletedEnvelope

E = TypeVar("E")

TokenProvider = Callable[[], Awaitable[RealtimeToken]]

# Centrifugo codes the API uses on subscriptions.
PERMISSION_DENIED = 103
SUBSCRIPTION_LIMIT = 1429
# centrifuge-python's own code for unsubscribe() and for a closed client.
_UNSUBSCRIBE_CALLED = 0
_CLIENT_CLOSED = 2


class RealtimeError(TesseractProError):
    """A realtime subscription or connection ended with an error."""

    def __init__(self, code: int, reason: str, channel: str | None = None) -> None:
        self.code = code
        self.reason = reason
        self.channel = channel
        where = f" on {channel}" if channel else ""
        super().__init__(f"realtime error {code}{where}: {reason}")


class SubscriptionPermissionError(RealtimeError):
    """Code 103: the key may not read this channel (scope, or another user's channel)."""


class SubscriptionLimitError(RealtimeError):
    """Code 1429: over the account's or the connection's market subscription limit
    (`client.me.get().rate_limits`)."""


class RealtimeDisconnectedError(RealtimeError):
    """The connection ended for good: closed by the server (for example after the
    key was revoked or blocked) or no new connection token was issued."""


@dataclass(frozen=True)
class Resync:
    """The subscription was re-established without the events it missed.

    `layouts()` and `drawings()` recover missed events after short
    disconnects; this marks a gap they could not recover. Market channels keep
    no history, so it follows every reconnect; trading channels keep none
    either and yield it after every subscribe, the first included. Re-read the
    state over REST.
    """

    channel: str


class _Closed:
    pass


_CLOSED = _Closed()

_QUOTE_TYPES: Mapping[str, type[APIModel]] = {"quote": QuoteEnvelope}
_CANDLE_TYPES: Mapping[str, type[APIModel]] = {"candle": CandleEnvelope}
_TRADES_TYPES: Mapping[str, type[APIModel]] = {"trades": TradesEnvelope}
_LAYOUT_TYPES: Mapping[str, type[APIModel]] = {
    "layout.created": LayoutEnvelope,
    "layout.updated": LayoutEnvelope,
    "layout.deleted": LayoutDeletedEnvelope,
}
_DRAWING_TYPES: Mapping[str, type[APIModel]] = {
    "drawing.created": DrawingEnvelope,
    "drawing.updated": DrawingEnvelope,
    "drawing.deleted": DrawingDeletedEnvelope,
    "drawings.cleared": DrawingsClearedEnvelope,
}
_ORDER_TYPES: Mapping[str, type[APIModel]] = {"order.updated": OrderEnvelope}
_FILL_TYPES: Mapping[str, type[APIModel]] = {"fill": FillEnvelope}
_POSITION_TYPES: Mapping[str, type[APIModel]] = {
    "positions": PositionsEnvelope,
    "position.closed": PositionClosedEnvelope,
    "margin.warning": MarginWarningEnvelope,
}
_TRADING_ACCOUNT_TYPES: Mapping[str, type[APIModel]] = {
    "balance": BalanceEnvelope,
    "trading_account.created": TradingAccountEnvelope,
    "trading_account.updated": TradingAccountEnvelope,
    "trading_account.deleted": TradingAccountDeletedEnvelope,
}


def parse_event(data: object, types: Mapping[str, type[APIModel]]) -> APIModel | None:
    """The typed event of a publication, or `None` for an event this library
    does not know (another type, or a payload version other than 1)."""
    if not isinstance(data, dict):
        return None
    model = types.get(cast(Any, data.get("type")))
    if model is None or data.get("v") != 1:
        return None
    return model.model_validate(data)


class AsyncSubscription(Generic[E]):
    """A subscription to one channel. Iterate it for typed events.

    `async for event in sub` subscribes on first use and yields the channel's
    events, plus a `Resync` when events were missed. It raises
    `SubscriptionPermissionError` (103), `SubscriptionLimitError` (1429) or
    another `RealtimeError` when the subscription ends with an error, and stops
    after `unsubscribe()`.
    """

    def __init__(
        self,
        realtime: AsyncRealtime,
        channel: str,
        types: Mapping[str, type[APIModel]],
        *,
        account: bool = False,
        resync_on_first_subscribe: bool = False,
    ) -> None:
        self.channel = channel
        """The channel name; for account channels the namespace until subscribed."""
        self._account = account
        self._realtime = realtime
        self._types = types
        self._queue: asyncio.Queue[E | Resync | BaseException | _Closed] = asyncio.Queue()
        self._sub: Any = None
        # Channels without history resync after the first subscribe too.
        self._subscribed_before = resync_on_first_subscribe
        self._done = False

    async def subscribe(self) -> None:
        """Subscribes and waits until the subscription is active (or raises)."""
        if self._sub is None:
            client = await self._realtime._connected_client()
            if self._account:
                self.channel = self._realtime._account_channel(self.channel)
                self._account = False
            if client.get_subscription(self.channel) is not None:
                raise ValueError(f"already subscribed to {self.channel}")
            self._sub = client.new_subscription(self.channel, events=_SubscriptionEvents(self))
            self._realtime._subscriptions.add(self)
            await self._sub.subscribe()
        try:
            await self._sub.ready(timeout=self._realtime.timeout)
        except centrifuge.SubscriptionUnsubscribedError:
            # The reason is queued; raise it here as the iterator would.
            item = self._queue.get_nowait() if not self._queue.empty() else None
            if isinstance(item, BaseException):
                self._done = True
                raise item from None
            raise RealtimeError(0, "unsubscribed", self.channel) from None
        except centrifuge.OperationTimeoutError:
            raise RealtimeError(0, "timed out waiting for the subscription", self.channel) from None

    async def unsubscribe(self) -> None:
        """Ends the subscription; iteration stops."""
        if self._sub is not None and not self._done:
            await self._sub.unsubscribe()
            client = self._realtime._client
            if client is not None:
                client.remove_subscription(self._sub)
        self._finish(_CLOSED)

    async def __aenter__(self) -> AsyncSubscription[E]:
        await self.subscribe()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.unsubscribe()

    def __aiter__(self) -> AsyncIterator[E | Resync]:
        return self

    async def __anext__(self) -> E | Resync:
        if self._done and self._queue.empty():
            raise StopAsyncIteration
        if self._sub is None:
            await self.subscribe()
        item = await self._queue.get()
        if isinstance(item, _Closed):
            self._done = True
            raise StopAsyncIteration
        if isinstance(item, BaseException):
            self._done = True
            raise item
        return item

    # Called from the centrifuge client's event handlers.

    def _finish(self, item: BaseException | _Closed) -> None:
        if not self._done:
            self._done = True
            self._queue.put_nowait(item)
        self._realtime._subscriptions.discard(self)

    def _on_subscribed(self, recovered: bool) -> None:
        if self._subscribed_before and not recovered:
            self._queue.put_nowait(Resync(self.channel))
        self._subscribed_before = True

    def _on_publication(self, data: object) -> None:
        try:
            event = parse_event(data, self._types)
        except _PydanticValidationError as error:
            self._queue.put_nowait(error)
            return
        if event is not None:
            self._queue.put_nowait(cast(E, event))

    def _on_unsubscribed(self, code: int, reason: str) -> None:
        if code == _UNSUBSCRIBE_CALLED:
            self._finish(_CLOSED)
        elif code == _CLIENT_CLOSED:
            self._finish(self._realtime._fatal or _CLOSED)
        elif code == PERMISSION_DENIED:
            self._finish(SubscriptionPermissionError(code, reason, self.channel))
        elif code == SUBSCRIPTION_LIMIT:
            self._finish(SubscriptionLimitError(code, reason, self.channel))
        else:
            self._finish(RealtimeError(code, reason, self.channel))


class _SubscriptionEvents:
    """centrifuge-python subscription callbacks, forwarded to the subscription."""

    def __init__(self, owner: AsyncSubscription[Any]) -> None:
        self._owner = owner

    async def on_subscribing(self, ctx: Any) -> None:
        pass

    async def on_subscribed(self, ctx: Any) -> None:
        self._owner._on_subscribed(bool(ctx.recovered))

    async def on_unsubscribed(self, ctx: Any) -> None:
        self._owner._on_unsubscribed(int(ctx.code), str(ctx.reason))

    async def on_publication(self, ctx: Any) -> None:
        self._owner._on_publication(ctx.pub.data)

    async def on_join(self, ctx: Any) -> None:
        pass

    async def on_leave(self, ctx: Any) -> None:
        pass

    async def on_error(self, ctx: Any) -> None:
        logger.warning("subscription %s: %s", self._owner.channel, ctx.error)


class _ClientEvents:
    """centrifuge-python client callbacks."""

    def __init__(self, owner: AsyncRealtime) -> None:
        self._owner = owner

    async def on_connecting(self, ctx: Any) -> None:
        logger.debug("connecting: %s %s", ctx.code, ctx.reason)

    async def on_connected(self, ctx: Any) -> None:
        logger.debug("connected")

    async def on_disconnected(self, ctx: Any) -> None:
        self._owner._on_disconnected(int(ctx.code), str(ctx.reason))

    async def on_error(self, ctx: Any) -> None:
        logger.warning("realtime connection: %s", ctx.error)

    async def on_subscribed(self, ctx: Any) -> None:
        pass

    async def on_subscribing(self, ctx: Any) -> None:
        pass

    async def on_unsubscribed(self, ctx: Any) -> None:
        pass

    async def on_publication(self, ctx: Any) -> None:
        pass

    async def on_join(self, ctx: Any) -> None:
        pass

    async def on_leave(self, ctx: Any) -> None:
        pass


class AsyncRealtime:
    """A realtime connection of one API key.

    Connects on first use (or `connect()`), with a token from
    `POST /v1/realtime/token` that it refreshes before it expires. Close it
    with `close()` or use it as an async context manager.
    """

    def __init__(
        self, token_provider: TokenProvider, *, timeout: float = DEFAULT_REALTIME_TIMEOUT
    ) -> None:
        self.timeout = timeout
        self._token_provider = token_provider
        self._client: Any = None
        self._token: RealtimeToken | None = None
        self._lock: asyncio.Lock | None = None
        self._closing = False
        self._fatal: BaseException | None = None
        self._subscriptions: set[AsyncSubscription[Any]] = set()

    @property
    def token(self) -> RealtimeToken | None:
        """The connection token in use (its `channels` list what the key may read)."""
        return self._token

    async def connect(self) -> None:
        """Gets a token and connects; raises the API error if no token is issued."""
        await self._connected_client()

    async def close(self) -> None:
        """Ends every subscription and the connection."""
        self._closing = True
        for sub in list(self._subscriptions):
            sub._finish(_CLOSED)
        if self._client is not None:
            await self._client.disconnect()
            # disconnect() closes the WebSocket in a background task; wait for it
            # so the socket is closed when close() returns (centrifuge-python
            # 0.7 keeps those tasks in `_background_tasks`).
            pending = list(getattr(self._client, "_background_tasks", ()))
            if pending:
                await asyncio.wait(pending, timeout=self.timeout)

    async def __aenter__(self) -> AsyncRealtime:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    def quotes(self, market: str) -> AsyncSubscription[QuoteEvent]:
        """Latest price and 24-hour change of a market (`api_quotes:<market>`)."""
        return AsyncSubscription(self, f"api_quotes:{market}", _QUOTE_TYPES)

    def candles(self, market: str, timeframe: str | Timeframe) -> AsyncSubscription[CandleEvent]:
        """The forming candle, then each closed one (`api_candles:<market>:<timeframe>`)."""
        channel = f"api_candles:{market}:{_timeframe(timeframe)}"
        return AsyncSubscription(self, channel, _CANDLE_TYPES)

    def trades(self, market: str) -> AsyncSubscription[TradesEvent]:
        """Batches of executed trades of a market that records them (`api_trades:<market>`)."""
        return AsyncSubscription(self, f"api_trades:{market}", _TRADES_TYPES)

    def layouts(self) -> AsyncSubscription[LayoutEvent]:
        """Layout events of the key's owner (`api_layouts:<user_id>`, `layouts:read`).

        Missed events are recovered after short disconnects; a `Resync` marks a
        gap that could not be recovered.
        """
        return AsyncSubscription(self, "api_layouts", _LAYOUT_TYPES, account=True)

    def drawings(self) -> AsyncSubscription[DrawingEvent]:
        """Drawing events of the key's owner (`api_drawings:<user_id>`, `drawings:read`).

        Missed events are recovered after short disconnects; a `Resync` marks a
        gap that could not be recovered.
        """
        return AsyncSubscription(self, "api_drawings", _DRAWING_TYPES, account=True)

    def orders(self) -> AsyncSubscription[OrderEvent]:
        """Every change of an order on any of the owner's paper trading accounts,
        with the whole order (`api_orders:<user_id>`, `trading:read`).

        The channel keeps no history: it yields a `Resync` after every subscribe,
        the first included;
        re-read open orders over REST.
        """
        return self._trading("api_orders", _ORDER_TYPES)

    def fills(self) -> AsyncSubscription[FillEvent]:
        """Every fill on any of the owner's paper trading accounts
        (`api_fills:<user_id>`, `trading:read`).

        The channel keeps no history: it yields a `Resync` after every subscribe,
        the first included;
        re-read fills over REST.
        """
        return self._trading("api_fills", _FILL_TYPES)

    def positions(self) -> AsyncSubscription[PositionEvent]:
        """All open positions of an account after each change (at most 4 a second
        while only marks move), closes with their reason, and margin warnings
        (`api_positions:<user_id>`, `trading:read`).

        The channel keeps no history: it yields a `Resync` after every subscribe,
        the first included;
        re-read positions over REST.
        """
        return self._trading("api_positions", _POSITION_TYPES)

    def trading_accounts(self) -> AsyncSubscription[TradingAccountEvent]:
        """Balances (at most 4 a second while only open profit or loss moves) and
        paper trading accounts created, changed or deleted
        (`api_trading_accounts:<user_id>`, `trading:read`).

        The channel keeps no history: it yields a `Resync` after every subscribe,
        the first included;
        re-read accounts and balances over REST.
        """
        return self._trading("api_trading_accounts", _TRADING_ACCOUNT_TYPES)

    def _trading(
        self, namespace: str, types: Mapping[str, type[APIModel]]
    ) -> AsyncSubscription[Any]:
        """A trading channel of the key's owner. These keep no history, so the
        state to start from is read over REST: a `Resync` follows every
        subscribe, the first included."""
        return AsyncSubscription(
            self, namespace, types, account=True, resync_on_first_subscribe=True
        )

    def _account_channel(self, namespace: str) -> str:
        """The account channel of the key's owner, from the token's channel list."""
        assert self._token is not None
        for pattern in self._token.channels:
            if pattern.startswith(namespace + ":") and "{" not in pattern:
                return pattern
        raise SubscriptionPermissionError(
            PERMISSION_DENIED,
            f"the key's scopes do not include {namespace} (see token.channels)",
            namespace,
        )

    async def _connected_client(self) -> Any:
        if self._closing:
            raise RealtimeDisconnectedError(0, "the realtime connection is closed")
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            if self._fatal is not None:
                raise self._fatal
            if self._client is None:
                token = await self._token_provider()
                self._token = token
                self._client = centrifuge.Client(
                    str(token.websocket_url),
                    events=_ClientEvents(self),
                    token=token.token,
                    get_token=self._refresh_token,
                    timeout=self.timeout,
                    name="tesseractpro-python",
                )
                await self._client.connect()
            try:
                await self._client.ready(timeout=self.timeout)
            except centrifuge.ClientDisconnectedError:
                raise self._fatal or RealtimeDisconnectedError(0, "disconnected") from None
            except centrifuge.OperationTimeoutError:
                raise RealtimeError(0, "timed out waiting for the connection") from None
            return self._client

    async def _refresh_token(self) -> str:
        try:
            token = await self._token_provider()
        except (AuthenticationError, PlanRequiredError, PermissionDeniedError) as error:
            # No new token will be issued: end the connection with this error.
            self._fatal = error
            raise centrifuge.UnauthorizedError(str(error)) from error
        self._token = token
        return token.token

    def _on_disconnected(self, code: int, reason: str) -> None:
        if self._closing:
            return
        if self._fatal is None:
            self._fatal = RealtimeDisconnectedError(code, reason)
        for sub in list(self._subscriptions):
            sub._finish(self._fatal)
