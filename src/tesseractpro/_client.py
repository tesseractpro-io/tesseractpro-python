from __future__ import annotations

import time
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
from ._realtime import DEFAULT_REALTIME_TIMEOUT
from ._sync_realtime import Realtime
from .resources.account import Me, RealtimeTokens
from .resources.docs import Docs
from .resources.drawings import Drawings, DrawingTools
from .resources.indicators import IndicatorCatalog
from .resources.layouts import Layouts
from .resources.markets import Markets
from .resources.scripts import Scripts
from .resources.trading import Trading
from .resources.views import Views

__all__ = ["TesseractPro"]


class TesseractPro:
    """Client of the Tesseract Pro API.

    The key comes from `api_key` or the `TESSERACTPRO_API_KEY` environment
    variable. Keys are secrets: use this client on servers only.

        client = TesseractPro()
        for candle in client.markets.candles("btcusdt", timeframe="1h", limit=100).data:
            print(candle.time, candle.close)
    """

    me: Me
    markets: Markets
    layouts: Layouts
    views: Views
    indicators: IndicatorCatalog
    drawing_tools: DrawingTools
    drawings: Drawings
    trading: Trading
    realtime_tokens: RealtimeTokens
    docs: Docs
    scripts: Scripts

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.Client | None = None,
    ) -> None:
        """
        Args:
            api_key: The API key (`tpro_…`); defaults to `TESSERACTPRO_API_KEY`.
            base_url: Defaults to `TESSERACTPRO_BASE_URL`, else
                `https://api.tesseractpro.io/v1`.
            timeout: Seconds per request attempt.
            max_retries: Retries of a request after a 429, a 503 or a network
                error (see the README for which requests are retried).
            http_client: An `httpx.Client` to send requests with (proxies,
                custom transports). The client does not close one it was given.
        """
        self._config = ClientConfig(api_key, base_url, timeout, max_retries)
        self._http = http_client or httpx.Client()
        self._owns_http = http_client is None
        self.me = Me(self)
        self.markets = Markets(self)
        self.layouts = Layouts(self)
        self.views = Views(self)
        self.indicators = IndicatorCatalog(self)
        self.drawing_tools = DrawingTools(self)
        self.drawings = Drawings(self)
        self.trading = Trading(self)
        self.realtime_tokens = RealtimeTokens(self)
        self.docs = Docs(self)
        self.scripts = Scripts(self)

    @property
    def base_url(self) -> str:
        return self._config.base_url

    @property
    def rate_limit(self) -> RateLimitInfo | None:
        """The `RateLimit-*` values of the last response that carried them."""
        return self._config.rate_limit

    def realtime(self, *, timeout: float = DEFAULT_REALTIME_TIMEOUT) -> Realtime:
        """A realtime connection; it connects on first use. Close it when done
        (or use it in a `with` block)."""
        return Realtime(self, timeout=timeout)

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> TesseractPro:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def _sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def _request(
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
                response = self._http.send(config.build(self._http, req))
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
            self._sleep(delay)
            attempt += 1
