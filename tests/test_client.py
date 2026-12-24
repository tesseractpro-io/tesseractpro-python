from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest

from tesseractpro import (
    DEFAULT_BASE_URL,
    AsyncTesseractPro,
    RateLimitInfo,
    TesseractPro,
    TesseractProError,
    Timeframe,
    TimeframeError,
)

from .conftest import API_KEY
from .mock_api import MockAPI

LAYOUT = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"
DRAWING = "0c4d2a1b-6e8f-4a0b-9c1d-2e3f4a5b6c7d"


def test_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TESSERACTPRO_API_KEY", API_KEY)
    client = TesseractPro()
    assert client.base_url == DEFAULT_BASE_URL == "https://api.tesseractpro.io/v1"


def test_base_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TESSERACTPRO_BASE_URL", "http://localhost:8080/v1/")
    assert TesseractPro(API_KEY).base_url == "http://localhost:8080/v1"
    assert TesseractPro(API_KEY, base_url="https://x.invalid/v1").base_url == "https://x.invalid/v1"


def test_missing_key() -> None:
    with pytest.raises(TesseractProError, match="TESSERACTPRO_API_KEY"):
        TesseractPro()
    with pytest.raises(TesseractProError):
        AsyncTesseractPro()


def test_sends_the_key_as_bearer(client: TesseractPro, api: MockAPI) -> None:
    client.me.get()
    assert api.calls[0].request.headers["Authorization"] == f"Bearer {API_KEY}"


def test_rate_limit_info(client: TesseractPro, api: MockAPI) -> None:
    assert client.rate_limit is None
    api.queue(
        "getMe",
        headers={"RateLimit-Limit": "600", "RateLimit-Remaining": "12", "RateLimit-Reset": "9"},
    )
    client.me.get()
    assert client.rate_limit == RateLimitInfo(limit=600, remaining=12, reset=9)


def test_etag_and_if_match_shorthand(client: TesseractPro, api: MockAPI) -> None:
    api.queue("getDrawing", headers={"ETag": '"d100"'})
    drawing = client.drawings.get(DRAWING)
    assert drawing.etag == '"d100"'
    client.drawings.update(drawing.id, hidden=True, if_match=drawing)
    client.drawings.delete(drawing.id, if_match=drawing)
    assert [c.request.headers.get("If-Match") for c in api.calls[1:]] == ['"d100"', '"d100"']


def test_if_match_needs_an_etag(client: TesseractPro, api: MockAPI) -> None:
    drawing = next(iter(client.drawings.list(LAYOUT, market="btcusdt")))
    assert drawing.etag is None
    with pytest.raises(ValueError, match="no etag"):
        client.drawings.update(drawing.id, hidden=True, if_match=drawing)


def test_chart_if_match_takes_a_layout(client: TesseractPro, api: MockAPI) -> None:
    api.queue("getLayout", headers={"ETag": '"l7"'})
    layout = client.layouts.get(LAYOUT)
    chart = layout.charts[0]
    client.layouts.charts.update(layout.id, chart.id, timeframe=Timeframe(4, "h"), if_match=layout)
    call = api.calls[-1]
    assert call.request.headers["If-Match"] == '"l7"'
    assert call.body == {"timeframe": "4h"}


def test_chart_scaling(client: TesseractPro, api: MockAPI) -> None:
    client.layouts.charts.update(
        LAYOUT,
        "chart-1",
        scaling={"15m": {"mode": "locked", "ratio": 4.25}, "1h": {"mode": "auto"}},
    )
    assert api.calls[-1].body == {
        "scaling": {"15m": {"mode": "locked", "ratio": 4.25}, "1h": {"mode": "auto"}}
    }


def test_global_field_by_its_json_name(client: TesseractPro, api: MockAPI) -> None:
    drawing = client.drawings.get(DRAWING)
    assert drawing.global_ is False
    assert drawing.model_dump(mode="json")["global"] is False


def test_points_accept_models_and_dicts(client: TesseractPro, api: MockAPI) -> None:
    point = client.drawings.get(DRAWING).points[0]
    client.drawings.update(DRAWING, points=[point, {"time": 1766044800000.5, "price": 2.0}])
    assert api.calls[-1].body == {
        "points": [
            {"time": point.time, "price": point.price},
            {"time": 1766044800000.5, "price": 2.0},
        ]
    }


def test_datetimes_become_epoch_ms(client: TesseractPro, api: MockAPI) -> None:
    end = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    client.markets.trades("btcusdt", end=end)
    assert api.calls[0].query == {"end": 1797595200000}
    with pytest.raises(ValueError, match="timezone-aware"):
        client.markets.trades("btcusdt", end=datetime(2026, 12, 18))


def test_arguments_are_checked_before_sending(client: TesseractPro, api: MockAPI) -> None:
    with pytest.raises(TimeframeError):
        client.markets.candles("btcusdt", timeframe="0.5")
    with pytest.raises(ValueError, match="market, timeframe"):
        client.layouts.charts.update(LAYOUT, "chart-1")
    with pytest.raises(ValueError, match="at least one"):
        client.drawings.update(DRAWING)
    with pytest.raises(ValueError, match="at least one market"):
        client.markets.quotes([])
    assert api.calls == []


def test_quotes_take_one_market(client: TesseractPro, api: MockAPI) -> None:
    client.markets.quotes("btcusdt")
    assert api.calls[0].query == {"markets": ["btcusdt"]}


def test_path_parameters_are_encoded(client: TesseractPro, api: MockAPI) -> None:
    client.markets.get("btc.d")
    assert api.calls[0].request.url.raw_path == b"/v1/markets/btc.d"


def test_given_http_client_is_not_closed(api: MockAPI) -> None:
    http = httpx.Client(transport=api.transport())
    with TesseractPro(API_KEY, base_url="https://api.tesseractpro.io/v1", http_client=http) as c:
        c.me.get()
    assert not http.is_closed


async def test_async_context_manager(api: MockAPI) -> None:
    http = httpx.AsyncClient(transport=api.transport())
    async with AsyncTesseractPro(
        API_KEY, base_url="https://api.tesseractpro.io/v1", http_client=http
    ) as c:
        me = await c.me.get()
    assert str(me.user_id) == "5d1e8c3a-0f2b-4a6d-8e9c-1b2a3c4d5e6f"
    await http.aclose()
