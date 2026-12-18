from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import httpx
import pytest

from tesseractpro import AsyncTesseractPro, TesseractPro

from .mock_api import BASE_URL, MockAPI

API_KEY = "tpro_" + "k" * 43


@pytest.fixture(autouse=True)
def _no_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TESSERACTPRO_API_KEY", raising=False)
    monkeypatch.delenv("TESSERACTPRO_BASE_URL", raising=False)


@pytest.fixture
def api() -> MockAPI:
    return MockAPI()


@pytest.fixture
def sleeps() -> list[float]:
    """The delays the clients waited between retries (they do not really sleep)."""
    return []


@pytest.fixture
def client(
    api: MockAPI, sleeps: list[float], monkeypatch: pytest.MonkeyPatch
) -> Iterator[TesseractPro]:
    http = httpx.Client(transport=api.transport())
    tp = TesseractPro(API_KEY, base_url=BASE_URL, http_client=http)
    monkeypatch.setattr(tp, "_sleep", sleeps.append)
    yield tp
    http.close()


@pytest.fixture
async def aclient(
    api: MockAPI, sleeps: list[float], monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncTesseractPro]:
    http = httpx.AsyncClient(transport=api.transport())
    tp = AsyncTesseractPro(API_KEY, base_url=BASE_URL, http_client=http)

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr(tp, "_sleep", sleep)
    yield tp
    await http.aclose()
