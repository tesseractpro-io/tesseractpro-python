from __future__ import annotations

import asyncio
from types import TracebackType
from typing import Any

import httpx

from ._core import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT,
    ClientConfig,
    Params,
    RateLimitInfo,
)
from ._errors import APIConnectionError, APITimeoutError, error_from_response
from ._realtime import DEFAULT_REALTIME_TIMEOUT, AsyncRealtime
from .resources.account import AsyncMe, AsyncRealtimeTokens
from .resources.docs import AsyncDocs
from .resources.drawings import AsyncDrawings, AsyncDrawingTools
from .resources.indicators import AsyncIndicatorCatalog
from .resources.layouts import AsyncLayouts
from .resources.markets import AsyncMarkets
from .resources.scripts import AsyncScripts
from .resources.trading import AsyncTrading
from .resources.views import AsyncViews

__all__ = ["AsyncTesseractPro"]


class AsyncTesseractPro:
    """Async client of the Tesseract Pro API.

    The key comes from `api_key` or the `TESSERACTPRO_API_KEY` environment
    variable. Keys are secrets: use this client on servers only.

        async with AsyncTesseractPro() as client:
            page = await client.markets.candles("btcusdt", timeframe="1h", limit=100)
    """

    me: AsyncMe
    markets: AsyncMarkets
    layouts: AsyncLayouts
    views: AsyncViews
    indicators: AsyncIndicatorCatalog
    drawing_tools: AsyncDrawingTools
    drawings: AsyncDrawings
    trading: AsyncTrading
    realtime_tokens: AsyncRealtimeTokens
    docs: AsyncDocs
    scripts: AsyncScripts

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        """
        Args:
            api_key: The API key (`tpro_…`); defaults to `TESSERACTPRO_API_KEY`.
            base_url: Defaults to `TESSERACTPRO_BASE_URL`, else
                `https://api.tesseractpro.io/v1`.
            timeout: Seconds per request attempt.
            max_retries: Retries of a request after a 429, a 503 or a network
                error (see the README for which requests are retried).
            http_client: An `httpx.AsyncClient` to send requests with (proxies,
                custom transports). The client does not close one it was given.
        """
        self._config = ClientConfig(api_key, base_url, timeout, max_retries)
        self._http = http_client or httpx.AsyncClient()
        self._owns_http = http_client is None
        self.me = AsyncMe(self)
        self.markets = AsyncMarkets(self)
        self.layouts = AsyncLayouts(self)
        self.views = AsyncViews(self)
        self.indicators = AsyncIndicatorCatalog(self)
        self.drawing_tools = AsyncDrawingTools(self)
        self.drawings = AsyncDrawings(self)
        self.trading = AsyncTrading(self)
        self.realtime_tokens = AsyncRealtimeTokens(self)
        self.docs = AsyncDocs(self)
        self.scripts = AsyncScripts(self)

    @property
    def base_url(self) -> str:
        return self._config.base_url

    @property
    def rate_limit(self) -> RateLimitInfo | None:
        """The `RateLimit-*` values of the last response that carried them."""
        return self._config.rate_limit

    def realtime(self, *, timeout: float = DEFAULT_REALTIME_TIMEOUT) -> AsyncRealtime:
        """A realtime connection; it connects on first use. Close it when done
        (or use it in an `async with` block)."""
        return AsyncRealtime(self.realtime_tokens.create, timeout=timeout)

    async def close(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def __aenter__(self) -> AsyncTesseractPro:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.close()

    async def _sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Params | None = None,
        json: Any = None,
        idempotency_key: str | None = None,
        if_match: str | None = None,
    ) -> httpx.Response:
        config = self._config
        req = config.prepare(
            method,
            path,
            params=params,
            json=json,
            idempotency_key=idempotency_key,
            if_match=if_match,
        )
        attempt = 0
        while True:
            try:
                response = await self._http.send(config.build(self._http, req))
            except httpx.TimeoutException as error:
                delay = config.retry_delay(req, attempt, None)
                if delay is None:
                    raise APITimeoutError(f"{method} {path}: {error}") from error
            except httpx.TransportError as error:
                delay = config.retry_delay(req, attempt, None)
                if delay is None:
                    raise APIConnectionError(f"{method} {path}: {error}") from error
            else:
                config.record_rate_limit(response)
                if response.is_success:
                    return response
                delay = config.retry_delay(req, attempt, response)
                if delay is None:
                    raise error_from_response(response)
            await self._sleep(delay)
            attempt += 1
