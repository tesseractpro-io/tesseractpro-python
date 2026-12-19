"""Retries: which requests, how long between them, and the Idempotency-Key."""

from __future__ import annotations

import email.utils
import time
import uuid

import httpx
import pytest

from tesseractpro import (
    APIConnectionError,
    AsyncTesseractPro,
    RateLimitError,
    ServerError,
    TesseractPro,
)
from tesseractpro.types import PointDict

from .conftest import API_KEY
from .mock_api import BASE_URL, MockAPI

LAYOUT = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
DRAWING = "0c4d2a1b-6e8f-4a0b-9c1d-2e3f4a5b6c7d"
POINTS: list[PointDict] = [
    {"time": 1765958400000.0, "price": 1.0},
    {"time": 1766044800000.0, "price": 2.0},
]


def _connect_error(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refused", request=request)


def _create(client: TesseractPro, idempotency_key: str | None = None) -> None:
    client.drawings.create(
        LAYOUT,
        market="btcusdt",
        timeframe="1h",
        tool_id="t",
        points=POINTS,
        idempotency_key=idempotency_key,
    )


def test_429_honours_retry_after(client: TesseractPro, api: MockAPI, sleeps: list[float]) -> None:
    api.problem("getMe", 429, "rate-limited", headers={"Retry-After": "3"})
    assert client.me.get().plan == "pro"
    assert sleeps == [3]
    assert len(api.calls) == 2


def test_retry_after_as_http_date(client: TesseractPro, api: MockAPI, sleeps: list[float]) -> None:
    when = email.utils.formatdate(time.time() + 5, usegmt=True)
    api.problem("getMe", 503, "unavailable", headers={"Retry-After": when})
    client.me.get()
    assert len(sleeps) == 1
    assert 3 < sleeps[0] <= 5


def test_503_backs_off_exponentially_with_jitter(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    api.problem("getMe", 503, "unavailable")
    api.problem("getMe", 503, "unavailable")
    client.me.get()
    assert len(sleeps) == 2
    assert 0.25 <= sleeps[0] <= 0.5
    assert 0.5 <= sleeps[1] <= 1.0


def test_gives_up_after_max_retries(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    for _ in range(3):
        api.problem("getMe", 503, "unavailable")
    with pytest.raises(ServerError):
        client.me.get()
    assert len(api.calls) == 3
    assert len(sleeps) == 2


def test_max_retries_zero(api: MockAPI, sleeps: list[float]) -> None:
    http = httpx.Client(transport=api.transport())
    client = TesseractPro(API_KEY, base_url=BASE_URL, http_client=http, max_retries=0)
    api.problem("getMe", 429, "rate-limited", headers={"Retry-After": "1"})
    with pytest.raises(RateLimitError):
        client.me.get()
    assert len(api.calls) == 1


def test_long_retry_after_is_not_waited_for(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    api.problem("getMe", 429, "rate-limited", headers={"Retry-After": "600"})
    with pytest.raises(RateLimitError) as raised:
        client.me.get()
    assert raised.value.retry_after == 600
    assert sleeps == []


def test_other_errors_are_not_retried(client: TesseractPro, api: MockAPI) -> None:
    api.problem("getMe", 500, "internal")
    with pytest.raises(ServerError):
        client.me.get()
    assert len(api.calls) == 1


def test_network_errors_are_retried_for_reads(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    api.queue_raw("getMe", _connect_error)
    client.me.get()
    assert len(api.calls) == 2
    assert len(sleeps) == 1


def test_post_retries_reuse_the_idempotency_key(client: TesseractPro, api: MockAPI) -> None:
    api.queue_raw("createDrawing", _connect_error)
    api.problem("createDrawing", 503, "unavailable")
    _create(client)
    keys = [c.request.headers["Idempotency-Key"] for c in api.calls]
    assert len(keys) == 3
    assert len(set(keys)) == 1
    assert uuid.UUID(keys[0]).version == 4


def test_each_post_gets_its_own_key(client: TesseractPro, api: MockAPI) -> None:
    _create(client)
    _create(client)
    first, second = (c.request.headers["Idempotency-Key"] for c in api.calls)
    assert first != second


def test_caller_idempotency_key_is_sent(client: TesseractPro, api: MockAPI) -> None:
    _create(client, idempotency_key="order-4711")
    assert api.calls[0].request.headers["Idempotency-Key"] == "order-4711"


ACCOUNT = "8a3e5c1f-2b4d-4e6f-9a1b-3c5d7e9f0a2b"


@pytest.mark.parametrize("idempotency_key", [None, "breakout-2026-12-19-1"])
def test_trading_writes_retry_with_one_idempotency_key(
    client: TesseractPro, api: MockAPI, idempotency_key: str | None
) -> None:
    # A placement that timed out may still have been placed: the retry carries
    # the same key, so the server answers with the first order instead of a second.
    api.queue_raw("placeOrder", _connect_error)
    api.problem("placeOrder", 503, "unavailable")
    api.problem("closePosition", 503, "trading-disabled")
    client.trading.orders.place(
        ACCOUNT,
        market="btcusdt",
        side="buy",
        type="market",
        quantity=0.01,
        idempotency_key=idempotency_key,
    )
    client.trading.positions.close(ACCOUNT, "btcusdt", idempotency_key=idempotency_key)
    client.trading.accounts.reset(ACCOUNT, idempotency_key=idempotency_key)
    client.trading.accounts.create(name="Test", market_type="spot", idempotency_key=idempotency_key)
    for operation, attempts in [
        ("placeOrder", 3),
        ("closePosition", 2),
        ("resetTradingAccount", 1),
        ("createTradingAccount", 1),
    ]:
        keys = {c.request.headers["Idempotency-Key"] for c in api.calls_of(operation)}
        assert len(api.calls_of(operation)) == attempts
        assert len(keys) == 1
        if idempotency_key is not None:
            assert keys == {idempotency_key}


def test_patch_is_not_retried_after_503_or_network_error(
    client: TesseractPro, api: MockAPI
) -> None:
    api.problem("updateDrawing", 503, "unavailable")
    with pytest.raises(ServerError):
        client.drawings.update(DRAWING, hidden=True)
    api.queue_raw("updateDrawing", _connect_error)
    with pytest.raises(APIConnectionError):
        client.drawings.update(DRAWING, hidden=True)
    assert len(api.calls) == 2


def test_patch_is_retried_after_429(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    api.problem("updateDrawing", 429, "rate-limited", headers={"Retry-After": "1"})
    client.drawings.update(DRAWING, hidden=True)
    assert len(api.calls) == 2
    assert sleeps == [1]


def test_delete_is_retried_after_503(client: TesseractPro, api: MockAPI) -> None:
    api.problem("deleteDrawing", 503, "unavailable")
    client.drawings.delete(DRAWING)
    assert len(api.calls) == 2


async def test_async_retries(aclient: AsyncTesseractPro, api: MockAPI, sleeps: list[float]) -> None:
    api.problem("createRealtimeToken", 429, "rate-limited", headers={"Retry-After": "2"})
    api.queue_raw("createRealtimeToken", _connect_error)
    await aclient.realtime_tokens.create()
    keys = {c.request.headers["Idempotency-Key"] for c in api.calls}
    assert len(api.calls) == 3
    assert len(keys) == 1
    assert sleeps[0] == 2
