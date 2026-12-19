"""The examples run against the mock REST API and the fake realtime server."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from . import spec
from .conftest import API_KEY
from .fake_centrifugo import FakeCentrifugo
from .mock_api import MockAPI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
USER = "3f6c1d2e-8a4b-4c3d-9e1f-2a3b4c5d6e7f"


@pytest.fixture
def fake() -> Iterator[FakeCentrifugo]:
    with FakeCentrifugo().running() as server:
        yield server


def start(name: str, base_url: str, *args: str) -> subprocess.Popen[str]:
    env = dict(os.environ, TESSERACTPRO_API_KEY=API_KEY, TESSERACTPRO_BASE_URL=base_url)
    return subprocess.Popen(
        [sys.executable, str(EXAMPLES / name), *args],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def finish(process: subprocess.Popen[str]) -> str:
    out, err = process.communicate(timeout=30)
    assert process.returncode == 0, err
    return out


def queue_token(api: MockAPI, fake: FakeCentrifugo) -> None:
    fake.valid_tokens.add("t1")
    body = dict(spec.fixtures("RealtimeToken")[0], token="t1", websocket_url=fake.url)
    api.queue("createRealtimeToken", body=body)


def test_candles(api: MockAPI) -> None:
    with api.serve() as base_url:
        out = finish(start("candles.py", base_url, "btcusdt", "--count", "2"))
    assert not api.failures
    assert api.calls[0].query == {"timeframe": "1h", "limit": 2}
    # The mock answers with the contract's example page of three candles.
    assert out.count("\n") == 3
    assert "(forming)" in out


def test_draw(api: MockAPI) -> None:
    with api.serve() as base_url:
        out = finish(start("draw.py", base_url))
    assert not api.failures
    create = api.calls_of("createDrawing")[0]
    assert create.body["market"] == "btcusdt"
    assert create.body["timeframe"] == "1h"
    assert len(create.body["points"]) == 2
    assert out.startswith("drew Ray")


def test_watch_drawings(api: MockAPI, fake: FakeCentrifugo) -> None:
    channel = f"api_drawings:{USER}"
    fake.channel(channel).recoverable = True
    queue_token(api, fake)
    with api.serve() as base_url:
        process = start("watch_drawings.py", base_url, "--count", "2")
        fake.wait_for(lambda f: f.subscribed(channel) == 1, timeout=20)
        fake.publish(channel, spec.fixtures("DrawingEnvelope")[0])
        fake.publish(channel, spec.fixtures("DrawingDeletedEnvelope")[0])
        out = finish(process)
    assert not api.failures
    assert out.splitlines()[0].startswith("drawing.updated 0c4d2a1b")
    assert out.splitlines()[1].startswith("drawing.deleted")


def test_orders(api: MockAPI) -> None:
    with api.serve() as base_url:
        out = finish(start("orders.py", base_url, "btcusdt", "--amount", "1000"))
    assert not api.failures
    place = api.calls_of("placeOrder")[0]
    # As many lots of 0.00001 as $1000 buys at the contract's quote of 101873.5,
    # 2% below it on the tick of 0.01.
    assert place.body == {
        "market": "btcusdt",
        "side": "buy",
        "type": "limit",
        "quantity": 0.00981,
        "price": 99836.03,
    }
    assert api.calls_of("modifyOrder")[0].body == {"price": 98817.3}
    assert [c.operation_id for c in api.calls][-3:] == ["placeOrder", "modifyOrder", "cancelOrder"]
    assert out.splitlines()[-1].startswith("cancelled ")


def test_orders_reports_the_rejection(api: MockAPI) -> None:
    api.problem("placeOrder", 422, "order-rejected", reason="insufficient-margin")
    with api.serve() as base_url:
        process = start("orders.py", base_url)
        _, err = process.communicate(timeout=30)
    assert process.returncode == 1
    assert "rejected: insufficient-margin" in err


def test_position(api: MockAPI) -> None:
    api.problem("getPosition", 404, "not-found")
    with api.serve() as base_url:
        out = finish(start("position.py", base_url, "--leverage", "10"))
    assert not api.failures
    place = api.calls_of("placeOrder")[0].body
    assert (place["type"], place["side"], place["leverage"]) == ("market", "buy", 10)
    # The position shows up on the second read; then it is protected and closed.
    assert len(api.calls_of("getPosition")) == 2
    assert api.calls_of("updatePosition")[0].body == {
        "stop_loss_price": 99225.0,
        "take_profit_price": 105300.0,
    }
    assert len(api.calls_of("closePosition")) == 1
    assert out.splitlines()[-1] == "closed at 102118.5, realized 86.85"


def test_watch_fills(api: MockAPI, fake: FakeCentrifugo) -> None:
    channel = f"api_fills:{USER}"
    queue_token(api, fake)
    with api.serve() as base_url:
        process = start("watch_fills.py", base_url, "--count", "1")
        fake.wait_for(lambda f: f.subscribed(channel) == 1, timeout=20)
        fake.publish(channel, spec.fixtures("FillEnvelope")[0])
        out = finish(process)
    assert not api.failures
    # The channel keeps no history: the example first reads the latest fills of
    # both accounts over REST, then prints the live one.
    assert len(api.calls_of("listFills")) == 2
    lines = out.splitlines()
    assert lines[0].endswith("(re-read)")
    assert lines[-1] == "10:05:51 btcusdt sell 0.1 at 102118.5  realized 86.85"


def test_stream_quotes(api: MockAPI, fake: FakeCentrifugo) -> None:
    markets = ["btcusdt", "ethusdt", "eurusd"]
    queue_token(api, fake)
    api.queue(
        "listQuotes",
        body={"data": [dict(spec.fixtures("Quote")[0], market=m) for m in markets]},
    )
    with api.serve() as base_url:
        process = start("stream_quotes.py", base_url, *markets, "--count", "1")
        for market in markets:
            channel = f"api_quotes:{market}"
            fake.wait_for(lambda f, c=channel: f.subscribed(c) == 1, timeout=20)
            quote = dict(spec.fixtures("QuoteEnvelope")[0])
            quote["data"] = dict(quote["data"], market=market)
            fake.publish(channel, quote)
        out = finish(process)
    assert not api.failures
    lines = out.splitlines()
    assert len(lines) == 6
    assert sorted(line.split()[0] for line in lines[3:]) == sorted(markets)
