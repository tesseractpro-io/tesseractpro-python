"""Every operation of the spec has a method on both clients, and each method's
request matches the spec (checked by the mock) and parses the response."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from tesseractpro import AsyncPage, AsyncTesseractPro, SyncPage, TesseractPro
from tesseractpro.types import (
    Chart,
    ChartIndicator,
    DocHit,
    DocPage,
    Drawing,
    DrawingTool,
    Fill,
    Indicator,
    IndicatorOutput,
    Layout,
    LayoutSummary,
    Market,
    Me,
    Order,
    PointDict,
    Position,
    Quote,
    RealtimeToken,
    Script,
    ScriptCheck,
    ScriptSummary,
    TradingAccount,
    TradingBalance,
    View,
    ViewList,
)

from . import spec
from .mock_api import MockAPI

LAYOUT = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
DRAWING = "0c4d2a1b-6e8f-4a0b-9c1d-2e3f4a5b6c7d"
TOOL = "7f0c6a52-2b8e-4c41-9a51-0d2f3c8e9b10"
ACCOUNT = "8a3e5c1f-2b4d-4e6f-9a1b-3c5d7e9f0a2b"
ORDER = "4f2a9c7e-1b3d-4e5f-8a6b-7c9d0e1f2a3b"
SCRIPT = "2b7d4c1e-9f3a-4e6b-8c2d-1a5f7e9b3c4d"
INDICATOR = "6f1e2d3c-4b5a-4968-8778-695a4b3c2d1e"
RSI = '//@version=6\nindicator("RSI")\nplot(ta.rsi(close, 14))\n'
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
    "listViews": (
        "views.list",
        lambda c: c.views.list(),
        lambda c: c.views.list(),
        ViewList,
    ),
    "getView": (
        "views.get",
        lambda c: c.views.get("current"),
        lambda c: c.views.get("current"),
        View,
    ),
    "setChartView": (
        "views.set_range",
        lambda c: c.views.set_range("current", span="2W"),
        lambda c: c.views.set_range("current", span="2W"),
        View,
    ),
    "addViewIndicator": (
        "views.add_indicator",
        lambda c: c.views.add_indicator("current", script_id=SCRIPT, inputs={"input_0": 21}),
        lambda c: c.views.add_indicator("current", script_id=SCRIPT, inputs={"input_0": 21}),
        ChartIndicator,
    ),
    "listIndicators": (
        "indicators.list",
        lambda c: c.indicators.list(query="vwap"),
        lambda c: c.indicators.list(query="vwap"),
        Indicator,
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
    "listTradingAccounts": (
        "trading.accounts.list",
        lambda c: c.trading.accounts.list(),
        lambda c: c.trading.accounts.list(),
        TradingAccount,
    ),
    "createTradingAccount": (
        "trading.accounts.create",
        lambda c: c.trading.accounts.create(
            name="Breakout plan", market_type="futures", initial_balance=50000
        ),
        lambda c: c.trading.accounts.create(
            name="Breakout plan", market_type="futures", initial_balance=50000
        ),
        TradingAccount,
    ),
    "getTradingAccount": (
        "trading.accounts.get",
        lambda c: c.trading.accounts.get(ACCOUNT),
        lambda c: c.trading.accounts.get(ACCOUNT),
        TradingAccount,
    ),
    "deleteTradingAccount": (
        "trading.accounts.delete",
        lambda c: c.trading.accounts.delete(ACCOUNT),
        lambda c: c.trading.accounts.delete(ACCOUNT),
        type(None),
    ),
    "resetTradingAccount": (
        "trading.accounts.reset",
        lambda c: c.trading.accounts.reset(ACCOUNT),
        lambda c: c.trading.accounts.reset(ACCOUNT),
        TradingAccount,
    ),
    "getTradingBalance": (
        "trading.accounts.balance",
        lambda c: c.trading.accounts.balance(ACCOUNT),
        lambda c: c.trading.accounts.balance(ACCOUNT),
        TradingBalance,
    ),
    "listPositions": (
        "trading.positions.list",
        lambda c: c.trading.positions.list(ACCOUNT),
        lambda c: c.trading.positions.list(ACCOUNT),
        Position,
    ),
    "getPosition": (
        "trading.positions.get",
        lambda c: c.trading.positions.get(ACCOUNT, "btcusdt"),
        lambda c: c.trading.positions.get(ACCOUNT, "btcusdt"),
        Position,
    ),
    "updatePosition": (
        "trading.positions.update",
        lambda c: c.trading.positions.update(
            ACCOUNT, "btcusdt", stop_loss_price=99500, take_profit_price=None
        ),
        lambda c: c.trading.positions.update(
            ACCOUNT, "btcusdt", stop_loss_price=99500, take_profit_price=None
        ),
        Position,
    ),
    "closePosition": (
        "trading.positions.close",
        lambda c: c.trading.positions.close(ACCOUNT, "btcusdt"),
        lambda c: c.trading.positions.close(ACCOUNT, "btcusdt"),
        Order,
    ),
    "listOrders": (
        "trading.orders.list",
        lambda c: c.trading.orders.list(ACCOUNT, state="closed", market="btcusdt", limit=10),
        lambda c: c.trading.orders.list(ACCOUNT, state="closed", market="btcusdt", limit=10),
        Order,
    ),
    "placeOrder": (
        "trading.orders.place",
        lambda c: c.trading.orders.place(
            ACCOUNT,
            market="btcusdt",
            side="buy",
            type="limit",
            quantity=0.05,
            price=101000,
            post_only=True,
            leverage=10,
        ),
        lambda c: c.trading.orders.place(
            ACCOUNT,
            market="btcusdt",
            side="buy",
            type="limit",
            quantity=0.05,
            price=101000,
            post_only=True,
            leverage=10,
        ),
        Order,
    ),
    "getOrder": (
        "trading.orders.get",
        lambda c: c.trading.orders.get(ACCOUNT, ORDER),
        lambda c: c.trading.orders.get(ACCOUNT, ORDER),
        Order,
    ),
    "modifyOrder": (
        "trading.orders.modify",
        lambda c: c.trading.orders.modify(ACCOUNT, ORDER, price=100500),
        lambda c: c.trading.orders.modify(ACCOUNT, ORDER, price=100500),
        Order,
    ),
    "cancelOrder": (
        "trading.orders.cancel",
        lambda c: c.trading.orders.cancel(ACCOUNT, ORDER),
        lambda c: c.trading.orders.cancel(ACCOUNT, ORDER),
        Order,
    ),
    "listFills": (
        "trading.fills.list",
        lambda c: c.trading.fills.list(ACCOUNT, market="btcusdt", realized=True, limit=50),
        lambda c: c.trading.fills.list(ACCOUNT, market="btcusdt", realized=True, limit=50),
        Fill,
    ),
    "searchDocs": (
        "docs.search",
        lambda c: c.docs.search("relative strength index", book="tscript", language="en", limit=5),
        lambda c: c.docs.search("relative strength index", book="tscript", language="en", limit=5),
        DocHit,
    ),
    "getDoc": (
        "docs.get",
        lambda c: c.docs.get("tscript", path="reference/ta", language="nl"),
        lambda c: c.docs.get("tscript", path="reference/ta", language="nl"),
        DocPage,
    ),
    "listScripts": (
        "scripts.list",
        lambda c: c.scripts.list(limit=20),
        lambda c: c.scripts.list(limit=20),
        ScriptSummary,
    ),
    "getScript": (
        "scripts.get",
        lambda c: c.scripts.get(SCRIPT),
        lambda c: c.scripts.get(SCRIPT),
        Script,
    ),
    "createScript": (
        "scripts.create",
        lambda c: c.scripts.create(name="RSI bands", source=RSI, description="RSI."),
        lambda c: c.scripts.create(name="RSI bands", source=RSI, description="RSI."),
        Script,
    ),
    "updateScript": (
        "scripts.update",
        lambda c: c.scripts.update(SCRIPT, name="RSI 70/30", if_match='"s1"'),
        lambda c: c.scripts.update(SCRIPT, name="RSI 70/30", if_match='"s1"'),
        Script,
    ),
    "listChartIndicators": (
        "layouts.charts.indicators.list",
        lambda c: c.layouts.charts.indicators.list(LAYOUT, "chart-1"),
        lambda c: c.layouts.charts.indicators.list(LAYOUT, "chart-1"),
        ChartIndicator,
    ),
    "addIndicator": (
        "layouts.charts.indicators.add",
        lambda c: c.layouts.charts.indicators.add(
            LAYOUT, "chart-1", script_id=SCRIPT, inputs={"input_0": 21}
        ),
        lambda c: c.layouts.charts.indicators.add(
            LAYOUT, "chart-1", script_id=SCRIPT, inputs={"input_0": 21}
        ),
        ChartIndicator,
    ),
    "removeIndicator": (
        "layouts.charts.indicators.remove",
        lambda c: c.layouts.charts.indicators.remove(LAYOUT, "chart-1", INDICATOR),
        lambda c: c.layouts.charts.indicators.remove(LAYOUT, "chart-1", INDICATOR),
        type(None),
    ),
    "getIndicatorOutput": (
        "layouts.charts.indicators.output",
        lambda c: c.layouts.charts.indicators.output(LAYOUT, "chart-1", INDICATOR, bars=10),
        lambda c: c.layouts.charts.indicators.output(LAYOUT, "chart-1", INDICATOR, bars=10),
        IndicatorOutput,
    ),
    "checkScript": (
        "scripts.check",
        lambda c: c.scripts.check('//@version=6\nindicator("RSI")\nplot(ta.rsi(close, 14))\n'),
        lambda c: c.scripts.check('//@version=6\nindicator("RSI")\nplot(ta.rsi(close, 14))\n'),
        ScriptCheck,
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


def test_trading_request_details(client: TesseractPro, api: MockAPI) -> None:
    client.trading.accounts.create(name="Spot", market_type="spot")
    client.trading.orders.place(
        ACCOUNT,
        market="btcusdt",
        side="sell",
        type="oco",
        quantity=0.1,
        price=106000,
        stop_price=99500,
        reduce_only=True,
        idempotency_key="oco-1",
    )
    client.trading.positions.update(ACCOUNT, "btcusdt", take_profit_price=None)
    client.trading.fills.list(ACCOUNT, realized=False)
    client.trading.orders.list(ACCOUNT)
    create, place, update, fills, orders = api.calls
    assert create.body == {"name": "Spot", "market_type": "spot"}
    assert place.body == {
        "market": "btcusdt",
        "side": "sell",
        "type": "oco",
        "quantity": 0.1,
        "price": 106000,
        "stop_price": 99500,
        "reduce_only": True,
    }
    assert place.request.headers["Idempotency-Key"] == "oco-1"
    # None removes the take profit; the stop loss, not passed, stays as it is.
    assert update.body == {"take_profit_price": None}
    assert fills.query == {"realized": False}
    assert orders.query == {}


def test_oco_placement_returns_both_orders(client: TesseractPro, api: MockAPI) -> None:
    api.queue("placeOrder", body=spec.fixtures("OrderPlacement")[1])
    orders = client.trading.orders.place(
        ACCOUNT,
        market="btcusdt",
        side="sell",
        type="oco",
        quantity=0.1,
        price=106000,
        stop_price=99500,
    )
    assert [o.type for o in orders] == ["limit", "stop"]
    assert orders[0].group_id == orders[1].group_id


def test_trading_updates_need_a_field(client: TesseractPro) -> None:
    with pytest.raises(ValueError, match="stop_loss_price"):
        client.trading.positions.update(ACCOUNT, "btcusdt")
    with pytest.raises(ValueError, match="price"):
        client.trading.orders.modify(ACCOUNT, ORDER)
