from __future__ import annotations

import httpx
import pytest

from tesseractpro import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AsyncTesseractPro,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
    OrderRejectedError,
    PermissionDeniedError,
    PlanRequiredError,
    PreconditionFailedError,
    RateLimitError,
    ServerError,
    TesseractPro,
    TradingAccountDisabledError,
    TradingDisabledError,
    TradingSuspendedError,
    ValidationError,
)

from .mock_api import MockAPI

LAYOUT = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
DRAWING = "0c4d2a1b-6e8f-4a0b-9c1d-2e3f4a5b6c7d"
ACCOUNT = "8a3e5c1f-2b4d-4e6f-9a1b-3c5d7e9f0a2b"


@pytest.mark.parametrize(
    ("status", "code", "error"),
    [
        (400, "invalid-request", BadRequestError),
        (401, "invalid-api-key", AuthenticationError),
        (401, "api-key-expired", AuthenticationError),
        (402, "plan-required", PlanRequiredError),
        (403, "api-key-blocked", PermissionDeniedError),
        (403, "account-blocked", PermissionDeniedError),
        (404, "not-found", NotFoundError),
        (500, "internal", ServerError),
    ],
)
def test_problem_maps_to_typed_error(
    client: TesseractPro, api: MockAPI, status: int, code: str, error: type[APIError]
) -> None:
    api.problem("updateChart", status, code, detail="explanation")
    with pytest.raises(error) as raised:
        client.layouts.charts.update(LAYOUT, "chart-1", timeframe="1h")
    assert raised.value.status == status
    assert raised.value.code == code
    assert raised.value.request_id == "req_test"
    assert raised.value.problem is not None
    assert raised.value.problem.detail == "explanation"
    assert str(raised.value) == f"{status} {code}: explanation (request req_test)"


def test_insufficient_scope_names_the_scope(client: TesseractPro, api: MockAPI) -> None:
    api.problem("listDrawingTools", 403, "insufficient-scope", scope="drawings:read")
    with pytest.raises(PermissionDeniedError) as raised:
        client.drawing_tools.list()
    assert raised.value.scope == "drawings:read"


def test_trades_not_recorded(client: TesseractPro, api: MockAPI) -> None:
    api.problem("listTrades", 404, "trades-not-recorded")
    with pytest.raises(NotFoundError) as raised:
        client.markets.trades("eurusd")
    assert raised.value.code == "trades-not-recorded"


def test_validation_error_lists_fields(client: TesseractPro, api: MockAPI) -> None:
    api.problem(
        "createDrawing",
        422,
        "validation-failed",
        errors=[
            {"field": "points", "message": "the tool takes 2 points, got 1"},
            {"field": "constants.width", "message": "must be at most 10"},
        ],
    )
    with pytest.raises(ValidationError) as raised:
        client.drawings.create(
            LAYOUT,
            market="btcusdt",
            timeframe="1h",
            tool_id="t",
            points=[{"time": 1.0, "price": 1.0}],
        )
    assert [e.field for e in raised.value.errors] == ["points", "constants.width"]


def test_precondition_failed_carries_current_etag(client: TesseractPro, api: MockAPI) -> None:
    api.problem("updateDrawing", 412, "precondition-failed", headers={"ETag": '"d42"'})
    with pytest.raises(PreconditionFailedError) as raised:
        client.drawings.update(DRAWING, hidden=True, if_match='"d1"')
    assert raised.value.current_etag == '"d42"'


def test_conflict(client: TesseractPro, api: MockAPI) -> None:
    api.problem("createDrawing", 409, "idempotency-in-progress")
    with pytest.raises(ConflictError):
        client.drawings.create(
            LAYOUT,
            market="btcusdt",
            timeframe="1h",
            tool_id="t",
            points=[{"time": 1.0, "price": 1.0}],
            idempotency_key="k1",
        )


def test_rate_limit_error_after_retries(
    client: TesseractPro, api: MockAPI, sleeps: list[float]
) -> None:
    for _ in range(3):
        api.problem("getMe", 429, "rate-limited", headers={"Retry-After": "7"})
    with pytest.raises(RateLimitError) as raised:
        client.me.get()
    assert raised.value.retry_after == 7
    assert sleeps == [7, 7]


def test_non_problem_error_body(client: TesseractPro, api: MockAPI) -> None:
    api.queue_raw("getMe", lambda r: httpx.Response(502, text="<html>bad gateway</html>"))
    with pytest.raises(ServerError) as raised:
        client.me.get()
    assert raised.value.problem is None
    assert raised.value.code is None
    assert raised.value.status == 502


def test_network_error_is_typed(client: TesseractPro, api: MockAPI) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    for _ in range(3):
        api.queue_raw("getMe", fail)
    with pytest.raises(APIConnectionError):
        client.me.get()


async def test_timeout_is_typed(aclient: AsyncTesseractPro, api: MockAPI) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    for _ in range(3):
        api.queue_raw("getMe", fail)
    with pytest.raises(APITimeoutError):
        await aclient.me.get()


def _place(client: TesseractPro) -> None:
    client.trading.orders.place(
        ACCOUNT, market="btcusdt", side="buy", type="limit", quantity=0.05, price=101000
    )


def test_order_rejected_carries_the_reason(client: TesseractPro, api: MockAPI) -> None:
    api.problem(
        "placeOrder",
        422,
        "order-rejected",
        detail="A buy limit at or above the market would fill at once.",
        reason="limit-would-fill",
    )
    with pytest.raises(OrderRejectedError) as raised:
        _place(client)
    assert raised.value.reason == "limit-would-fill"
    assert isinstance(raised.value, ValidationError)
    assert raised.value.status == 422


def test_order_rejected_with_a_reason_added_later(client: TesseractPro, api: MockAPI) -> None:
    # Reasons may be added within v1; the mock only serves the current ones.
    body = {
        "type": "https://api.tesseractpro.io/problems/order-rejected",
        "title": "The order is rejected",
        "status": 422,
        "code": "order-rejected",
        "request_id": "req_test",
        "reason": "some-new-reason",
    }
    api.queue_raw("cancelOrder", lambda r: httpx.Response(422, json=body))
    with pytest.raises(OrderRejectedError) as raised:
        client.trading.orders.cancel(ACCOUNT, DRAWING)
    assert raised.value.reason == "some-new-reason"


@pytest.mark.parametrize(
    ("status", "code", "error", "base"),
    [
        (403, "trading-suspended", TradingSuspendedError, PermissionDeniedError),
        (403, "trading-account-disabled", TradingAccountDisabledError, PermissionDeniedError),
        (403, "insufficient-scope", PermissionDeniedError, PermissionDeniedError),
        (422, "validation-failed", ValidationError, ValidationError),
        (503, "trading-disabled", TradingDisabledError, ServerError),
    ],
)
def test_trading_problem_codes_are_typed(
    client: TesseractPro,
    api: MockAPI,
    status: int,
    code: str,
    error: type[APIError],
    base: type[APIError],
) -> None:
    # A 503 is retried first; queue one answer per attempt.
    for _ in range(3 if status == 503 else 1):
        api.problem("placeOrder", status, code, headers={"Retry-After": "1"})
    with pytest.raises(error) as raised:
        _place(client)
    assert type(raised.value) is error
    assert isinstance(raised.value, base)
    assert raised.value.code == code


async def test_async_errors_are_typed(aclient: AsyncTesseractPro, api: MockAPI) -> None:
    api.problem("getDrawing", 404, "not-found")
    with pytest.raises(NotFoundError):
        await aclient.drawings.get(DRAWING)
