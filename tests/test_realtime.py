"""The realtime client against a fake Centrifugo server and the mock REST API."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest

from tesseractpro import (
    AsyncTesseractPro,
    AuthenticationError,
    Resync,
    SubscriptionLimitError,
    SubscriptionPermissionError,
    TesseractPro,
)
from tesseractpro.types import (
    BalanceEnvelope,
    CandleEnvelope,
    DrawingDeletedEnvelope,
    DrawingEnvelope,
    DrawingsClearedEnvelope,
    FillEnvelope,
    MarginWarningEnvelope,
    OrderEnvelope,
    PositionClosedEnvelope,
    PositionsEnvelope,
    QuoteEnvelope,
    TradesEnvelope,
    TradingAccountDeletedEnvelope,
    TradingAccountEnvelope,
)

from . import spec
from .fake_centrifugo import FakeCentrifugo
from .mock_api import MockAPI

USER = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"


@pytest.fixture
def fake() -> Iterator[FakeCentrifugo]:
    with FakeCentrifugo().running() as server:
        yield server


def queue_token(api: MockAPI, fake: FakeCentrifugo, token: str) -> None:
    fake.valid_tokens.add(token)
    body = dict(spec.fixtures("RealtimeToken")[0], token=token, websocket_url=fake.url)
    api.queue("createRealtimeToken", body=body)


def event(name: str, index: int = 0) -> Any:
    return spec.fixtures(name)[index]


async def wait(fake: FakeCentrifugo, predicate: Any) -> None:
    await asyncio.to_thread(fake.wait_for, predicate)


async def test_quotes_are_typed_and_unknown_events_skipped(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt, rt.quotes("btcusdt") as sub:
        assert rt.token is not None
        assert rt.token.token == "t1"
        await asyncio.to_thread(fake.publish, "api_quotes:btcusdt", {"type": "mystery", "v": 1})
        await asyncio.to_thread(
            fake.publish, "api_quotes:btcusdt", dict(event("QuoteEnvelope"), v=2)
        )
        await asyncio.to_thread(fake.publish, "api_quotes:btcusdt", event("QuoteEnvelope"))
        received = await anext(sub)
        assert isinstance(received, QuoteEnvelope)
        assert received.data.price == 101873.5
    assert api.calls_of("createRealtimeToken")[0].request.method == "POST"


async def test_candles_and_trades(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt:
        candles = rt.candles("btcusdt", "1h")
        trades = rt.trades("btcusdt")
        await candles.subscribe()
        await trades.subscribe()
        await asyncio.to_thread(fake.publish, "api_candles:btcusdt:1h", event("CandleEnvelope"))
        await asyncio.to_thread(fake.publish, "api_trades:btcusdt", event("TradesEnvelope"))
        candle = await anext(candles)
        batch = await anext(trades)
        assert isinstance(candle, CandleEnvelope)
        assert candle.data.candle.closed is False
        assert isinstance(batch, TradesEnvelope)
        assert [t.id for t in batch.data.trades] == ["5214900311", "5214900312"]
        await candles.unsubscribe()
        assert [e async for e in candles] == []


async def test_account_channel_recovers_and_resyncs(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    channel = f"api_drawings:{USER}"
    fake.channel(channel).recoverable = True
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt, rt.drawings() as sub:
        assert sub.channel == channel
        await asyncio.to_thread(fake.publish, channel, event("DrawingEnvelope"))
        first = await anext(sub)
        assert isinstance(first, DrawingEnvelope)
        assert first.data.origin.source == "api"

        # A short disconnect: the missed event is recovered, in order, no resync.
        await asyncio.to_thread(fake.drop_connections)
        await wait(fake, lambda f: f.subscribed(channel) == 0)
        await asyncio.to_thread(fake.publish, channel, event("DrawingDeletedEnvelope"))
        recovered = await anext(sub)
        assert isinstance(recovered, DrawingDeletedEnvelope)
        assert fake.subscribes(channel)[-1]["recover"] is True

        # A gap the server cannot fill: the subscription signals a resync.
        fake.recover = False
        await asyncio.to_thread(fake.drop_connections)
        await wait(fake, lambda f: f.subscribed(channel) == 0)
        await asyncio.to_thread(fake.publish, channel, event("DrawingEnvelope", 1))
        assert await anext(sub) == Resync(channel)
        await asyncio.to_thread(fake.publish, channel, event("DrawingsClearedEnvelope"))
        cleared = await anext(sub)
        assert isinstance(cleared, DrawingsClearedEnvelope)
        assert cleared.data.deleted_count == 4


async def test_market_channel_resyncs_after_reconnect(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt, rt.quotes("btcusdt") as sub:
        await asyncio.to_thread(fake.drop_connections)
        assert await anext(sub) == Resync("api_quotes:btcusdt")


async def test_trading_channels_are_typed(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt:
        orders, fills = rt.orders(), rt.fills()
        positions, accounts = rt.positions(), rt.trading_accounts()
        for sub in (orders, fills, positions, accounts):
            await sub.subscribe()
            # No history: the state to start from is read over REST.
            assert await anext(sub) == Resync(sub.channel)
        assert [orders.channel, fills.channel, positions.channel, accounts.channel] == [
            f"api_orders:{USER}",
            f"api_fills:{USER}",
            f"api_positions:{USER}",
            f"api_trading_accounts:{USER}",
        ]
        publications = [
            (orders.channel, "OrderEnvelope", 0),
            (fills.channel, "FillEnvelope", 0),
            (positions.channel, "PositionsEnvelope", 0),
            (positions.channel, "PositionClosedEnvelope", 0),
            (positions.channel, "MarginWarningEnvelope", 0),
            (accounts.channel, "BalanceEnvelope", 0),
            (accounts.channel, "TradingAccountEnvelope", 1),
            (accounts.channel, "TradingAccountDeletedEnvelope", 0),
        ]
        for channel, name, index in publications:
            await asyncio.to_thread(fake.publish, channel, event(name, index))

        order = await anext(orders)
        assert isinstance(order, OrderEnvelope)
        assert order.data.order.status == "open"
        fill = await anext(fills)
        assert isinstance(fill, FillEnvelope)
        assert fill.data.fill.realized_pnl == 86.85
        snapshot, closed, warning = [await anext(positions) for _ in range(3)]
        assert isinstance(snapshot, PositionsEnvelope)
        assert snapshot.data.positions[0].stop_loss is not None
        assert isinstance(closed, PositionClosedEnvelope)
        assert closed.data.reason == "take_profit"
        assert isinstance(warning, MarginWarningEnvelope)
        assert warning.data.margin_ratio == 0.61
        balance, updated, deleted = [await anext(accounts) for _ in range(3)]
        assert isinstance(balance, BalanceEnvelope)
        assert balance.data.balance.available == 98478.55
        assert isinstance(updated, TradingAccountEnvelope)
        assert updated.type == "trading_account.updated"
        assert isinstance(deleted, TradingAccountDeletedEnvelope)


async def test_trading_channel_resyncs_after_every_reconnect(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    # Trading channels keep no history: whatever happened before the subscribe
    # or while disconnected is lost, so the subscription asks for a re-read
    # after the first subscribe and after each reconnect.
    channel = f"api_fills:{USER}"
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt, rt.fills() as sub:
        assert await anext(sub) == Resync(channel)
        for _ in range(2):
            await asyncio.to_thread(fake.drop_connections)
            assert await anext(sub) == Resync(channel)
        await asyncio.to_thread(fake.publish, channel, event("FillEnvelope"))
        assert isinstance(await anext(sub), FillEnvelope)


async def test_trading_channel_needs_trading_read(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.valid_tokens.add("t1")
    body = dict(
        spec.fixtures("RealtimeToken")[0],
        token="t1",
        websocket_url=fake.url,
        channels=["api_quotes:{market}", f"api_drawings:{USER}"],
    )
    api.queue("createRealtimeToken", body=body)
    async with aclient.realtime() as rt:
        with pytest.raises(SubscriptionPermissionError, match="api_orders"):
            await rt.orders().subscribe()


async def test_permission_denied_is_typed(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.channel("api_trades:eurusd").error = (103, "permission denied")
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt:
        with pytest.raises(SubscriptionPermissionError) as raised:
            await rt.trades("eurusd").subscribe()
        assert raised.value.code == 103
        assert raised.value.channel == "api_trades:eurusd"


async def test_subscription_limit_is_typed(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.channel("api_quotes:ethusdt").error = (1429, "too many subscriptions")
    queue_token(api, fake, "t1")
    async with aclient.realtime() as rt:
        with pytest.raises(SubscriptionLimitError):
            async for _ in rt.quotes("ethusdt"):
                pass


async def test_account_channel_needs_the_scope(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.valid_tokens.add("t1")
    body = dict(
        spec.fixtures("RealtimeToken")[0],
        token="t1",
        websocket_url=fake.url,
        channels=["api_quotes:{market}"],
    )
    api.queue("createRealtimeToken", body=body)
    async with aclient.realtime() as rt:
        with pytest.raises(SubscriptionPermissionError):
            await rt.layouts().subscribe()


async def test_token_is_refreshed_before_expiry(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.connect_ttl = 1
    queue_token(api, fake, "t1")
    queue_token(api, fake, "t2")
    queue_token(api, fake, "t3")
    async with aclient.realtime() as rt:
        await wait(fake, lambda f: "t2" in f.refreshes())
        assert rt.token is not None
        assert rt.token.token in {"t2", "t3"}
    assert len(api.calls_of("createRealtimeToken")) >= 2


async def test_refused_token_ends_subscriptions_with_the_api_error(
    aclient: AsyncTesseractPro, api: MockAPI, fake: FakeCentrifugo
) -> None:
    fake.connect_ttl = 1
    queue_token(api, fake, "t1")
    api.problem("createRealtimeToken", 401, "invalid-api-key")
    async with aclient.realtime() as rt, rt.quotes("btcusdt") as sub:
        with pytest.raises(AuthenticationError) as raised:
            await anext(sub)
        assert raised.value.code == "invalid-api-key"


async def test_connect_raises_the_api_error(aclient: AsyncTesseractPro, api: MockAPI) -> None:
    api.problem("createRealtimeToken", 402, "plan-required")
    rt = aclient.realtime()
    with pytest.raises(Exception, match="plan-required"):
        await rt.connect()
    await rt.close()


def test_sync_realtime(client: TesseractPro, api: MockAPI, fake: FakeCentrifugo) -> None:
    queue_token(api, fake, "t1")
    channel = f"api_drawings:{USER}"
    fake.channel(channel).recoverable = True
    with client.realtime() as rt:
        with rt.quotes("btcusdt") as quotes, rt.drawings() as drawings:
            fake.publish("api_quotes:btcusdt", event("QuoteEnvelope"))
            fake.publish(channel, event("DrawingEnvelope"))
            quote = next(quotes)
            drawing = next(drawings)
            assert isinstance(quote, QuoteEnvelope)
            assert isinstance(drawing, DrawingEnvelope)
            assert drawing.data.drawing.global_ is False
        assert list(quotes) == []
        fake.channel("api_trades:eurusd").error = (103, "permission denied")
        with pytest.raises(SubscriptionPermissionError):
            rt.trades("eurusd").subscribe()


def test_sync_trading_channels(client: TesseractPro, api: MockAPI, fake: FakeCentrifugo) -> None:
    queue_token(api, fake, "t1")
    with client.realtime() as rt, rt.orders() as orders, rt.positions() as positions:
        assert next(orders) == Resync(f"api_orders:{USER}")
        assert next(positions) == Resync(f"api_positions:{USER}")
        fake.publish(f"api_orders:{USER}", event("OrderEnvelope"))
        fake.publish(f"api_positions:{USER}", event("PositionsEnvelope"))
        assert isinstance(next(orders), OrderEnvelope)
        assert isinstance(next(positions), PositionsEnvelope)
