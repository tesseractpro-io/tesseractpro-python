"""Every operation of the spec has a method on both clients, and each method's
request matches the spec (checked by the mock) and parses the response."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from tesseractpro import AsyncPage, AsyncTesseractPro, SyncPage, TesseractPro
from tesseractpro.types import (
    Chart,
    Drawing,
    DrawingTool,
    Layout,
    LayoutSummary,
    Market,
    Me,
    PointDict,
    Quote,
    RealtimeToken,
)

from . import spec
from .mock_api import MockAPI

LAYOUT = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
DRAWING = "0c4d2a1b-6e8f-4a0b-9c1d-2e3f4a5b6c7d"
TOOL = "7f0c6a52-2b8e-4c41-9a51-0d2f3c8e9b10"
POINTS: list[PointDict] = [
    {"time": 1765958400000.0, "price": 101250.5},
    {"time": 1766044800000.0, "price": 1.0},
]

SyncCall = Callable[[TesseractPro], Any]
AsyncCall = Callable[[AsyncTesseractPro], Awaitable[Any]]

# operationId → (method path, sync call, async call, expected result type)
OPERATIONS: dict[str, tuple[str, SyncCall, AsyncCall, type]] = {
    "getMe": ("me.get", lambda c: c.me.get(), lambda c: c.me.get(), Me),
    "listMarkets": (
        "markets.list",
        lambda c: c.markets.list(asset_type="crypto", q="btc", limit=10),
        lambda c: c.markets.list(asset_type="crypto", q="btc", limit=10),
        Market,
    ),
    "getMarket": (
        "markets.get",
        lambda c: c.markets.get("btcusdt"),
        lambda c: c.markets.get("btcusdt"),
        Market,
    ),
    "listQuotes": (
        "markets.quotes",
        lambda c: c.markets.quotes(["btcusdt", "eurusd"]),
        lambda c: c.markets.quotes(["btcusdt", "eurusd"]),
        Quote,
    ),
    "listCandles": (
        "markets.candles",
        lambda c: c.markets.candles("btcusdt", timeframe="1h", start=0, end=1766059200000),
        lambda c: c.markets.candles("btcusdt", timeframe="1h", start=0, end=1766059200000),
        object,
    ),
    "listTrades": (
        "markets.trades",
        lambda c: c.markets.trades("btcusdt", limit=100),
        lambda c: c.markets.trades("btcusdt", limit=100),
        object,
    ),
    "listLayouts": (
        "layouts.list",
        lambda c: c.layouts.list(limit=5),
        lambda c: c.layouts.list(limit=5),
        LayoutSummary,
    ),
    "getLayout": (
        "layouts.get",
        lambda c: c.layouts.get(LAYOUT),
        lambda c: c.layouts.get(LAYOUT),
        Layout,
    ),
    "getChart": (
        "layouts.charts.get",
        lambda c: c.layouts.charts.get(LAYOUT, "chart-1"),
        lambda c: c.layouts.charts.get(LAYOUT, "chart-1"),
        Chart,
    ),
    "updateChart": (
        "layouts.charts.update",
        lambda c: c.layouts.charts.update(LAYOUT, "chart-1", market="ethusdt", timeframe="4h"),
        lambda c: c.layouts.charts.update(LAYOUT, "chart-1", market="ethusdt", timeframe="4h"),
        Chart,
    ),
    "listDrawingTools": (
        "drawing_tools.list",
        lambda c: c.drawing_tools.list(),
        lambda c: c.drawing_tools.list(),
        DrawingTool,
    ),
    "listDrawings": (
        "drawings.list",
        lambda c: c.drawings.list(LAYOUT, market="btcusdt", timeframe="1h"),
        lambda c: c.drawings.list(LAYOUT, market="btcusdt", timeframe="1h"),
        Drawing,
    ),
    "createDrawing": (
        "drawings.create",
        lambda c: c.drawings.create(
            LAYOUT,
            market="btcusdt",
            timeframe="1h",
            tool_id=TOOL,
            points=POINTS,
            constants={"color": "#2962ff"},
            hidden=False,
            global_=True,
        ),
        lambda c: c.drawings.create(
            LAYOUT,
            market="btcusdt",
            timeframe="1h",
            tool_id=TOOL,
            points=POINTS,
            constants={"color": "#2962ff"},
            hidden=False,
            global_=True,
        ),
        Drawing,
    ),
    "getDrawing": (
        "drawings.get",
        lambda c: c.drawings.get(DRAWING),
        lambda c: c.drawings.get(DRAWING),
        Drawing,
    ),
    "updateDrawing": (
        "drawings.update",
        lambda c: c.drawings.update(DRAWING, points=POINTS, if_match='"d1"'),
        lambda c: c.drawings.update(DRAWING, points=POINTS, if_match='"d1"'),
        Drawing,
    ),
    "deleteDrawing": (
        "drawings.delete",
        lambda c: c.drawings.delete(DRAWING, if_match='"d1"'),
        lambda c: c.drawings.delete(DRAWING, if_match='"d1"'),
        type(None),
    ),
    "createRealtimeToken": (
        "realtime_tokens.create",
        lambda c: c.realtime_tokens.create(),
        lambda c: c.realtime_tokens.create(),
        RealtimeToken,
    ),
}


def test_every_operation_has_a_method() -> None:
    assert set(OPERATIONS) == set(spec.operations()), "operations without a method, or stale"


@pytest.mark.parametrize("operation_id", sorted(OPERATIONS))
def test_method_exists_on_both_clients(operation_id: str) -> None:
    path = OPERATIONS[operation_id][0]
    for cls in (TesseractPro, AsyncTesseractPro):
        client = cls("tpro_test")
        target: Any = client
        for part in path.split("."):
            target = getattr(target, part)
        assert callable(target), f"{cls.__name__}.{path}"


def _check_result(result: Any, expected: type) -> None:
    if isinstance(result, SyncPage | AsyncPage):
        items = result.data
    elif isinstance(result, list):
        items = result
    else:
        items = [result]
    assert items or expected is type(None)
    for item in items:
        assert isinstance(item, expected)


@pytest.mark.parametrize("operation_id", sorted(OPERATIONS))
def test_sync_call_matches_spec(operation_id: str, client: TesseractPro, api: MockAPI) -> None:
    _, call, _, expected = OPERATIONS[operation_id]
    _check_result(call(client), expected)
    assert [c.operation_id for c in api.calls] == [operation_id]


@pytest.mark.parametrize("operation_id", sorted(OPERATIONS))
async def test_async_call_matches_spec(
    operation_id: str, aclient: AsyncTesseractPro, api: MockAPI
) -> None:
    _, _, call, expected = OPERATIONS[operation_id]
    _check_result(await call(aclient), expected)
    assert [c.operation_id for c in api.calls] == [operation_id]


def test_request_details(client: TesseractPro, api: MockAPI) -> None:
    client.markets.quotes(["btcusdt", "eurusd"])
    client.markets.candles("btc.d", timeframe="15m", limit=3)
    client.drawings.create(
        LAYOUT, market="btcusdt", timeframe="1D", tool_id=TOOL, points=POINTS, global_=True
    )
    quotes, candles, create = api.calls
    assert quotes.query == {"markets": ["btcusdt", "eurusd"]}
    assert candles.path_params == {"market": "btc.d"}
    assert candles.query == {"timeframe": "15m", "limit": 3}
    assert create.body["global"] is True
    assert "hidden" not in create.body
    assert create.request.headers["User-Agent"].startswith("tesseractpro-python/")
