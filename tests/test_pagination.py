from __future__ import annotations

from typing import Any

import pytest

from tesseractpro import AsyncTesseractPro, TesseractPro

from . import spec
from .mock_api import MockAPI


def _market(market_id: str) -> dict[str, Any]:
    return dict(spec.fixtures("Market")[0], id=market_id)


def _queue_pages(api: MockAPI) -> None:
    api.queue("listMarkets", body={"data": [_market("a"), _market("b")], "next_cursor": "c1"})
    api.queue("listMarkets", body={"data": [_market("c")], "next_cursor": "c2"})
    api.queue("listMarkets", body={"data": [], "next_cursor": "c3"})
    api.queue("listMarkets", body={"data": [_market("d")], "next_cursor": None})


def test_iterating_a_page_follows_next_cursor(client: TesseractPro, api: MockAPI) -> None:
    _queue_pages(api)
    page = client.markets.list(asset_type="crypto", limit=2)
    assert [m.id for m in page.data] == ["a", "b"]
    assert page.has_next_page()
    assert [m.id for m in page] == ["a", "b", "c", "d"]
    queries = [c.query for c in api.calls]
    assert queries == [
        {"asset_type": "crypto", "limit": 2},
        {"asset_type": "crypto", "limit": 2, "cursor": "c1"},
        {"asset_type": "crypto", "limit": 2, "cursor": "c2"},
        {"asset_type": "crypto", "limit": 2, "cursor": "c3"},
    ]


def test_next_page_and_last_page(client: TesseractPro, api: MockAPI) -> None:
    api.queue("listLayouts", body={"data": [], "next_cursor": "c1"})
    api.queue("listLayouts", body={"data": [], "next_cursor": None})
    last = client.layouts.list().next_page()
    assert not last.has_next_page()
    with pytest.raises(StopIteration):
        last.next_page()
    assert len(list(client.layouts.list().iter_pages())) == 1


def test_candle_paging_keeps_the_query(client: TesseractPro, api: MockAPI) -> None:
    page = {"market": "btcusdt", "timeframe": "1h", "data": spec.fixtures("Candle")}
    api.queue("listCandles", body={**page, "next_cursor": "older"})
    api.queue("listCandles", body={**page, "next_cursor": None})
    candles = list(client.markets.candles("btcusdt", timeframe="1h", end=1766059200000, limit=2))
    assert len(candles) == 4
    assert api.calls[1].query == {
        "timeframe": "1h",
        "end": 1766059200000,
        "limit": 2,
        "cursor": "older",
    }


async def test_async_iteration_follows_next_cursor(
    aclient: AsyncTesseractPro, api: MockAPI
) -> None:
    _queue_pages(api)
    page = await aclient.markets.list(asset_type="crypto", limit=2)
    assert [m.id async for m in page] == ["a", "b", "c", "d"]
    assert len(api.calls) == 4


async def test_async_next_page(aclient: AsyncTesseractPro, api: MockAPI) -> None:
    layout = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
    drawing = spec.fixtures("Drawing")[0]
    api.queue("listDrawings", body={"data": [drawing], "next_cursor": "n"})
    api.queue("listDrawings", body={"data": [drawing], "next_cursor": None})
    first = await aclient.drawings.list(layout, market="btcusdt")
    second = await first.next_page()
    assert not second.has_next_page()
    with pytest.raises(StopAsyncIteration):
        await second.next_page()
    assert api.calls[1].query == {"market": "btcusdt", "cursor": "n"}
