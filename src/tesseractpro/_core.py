from __future__ import annotations

import os
import random
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TypeVar
from urllib.parse import quote

import httpx

from ._base import APIModel
from ._errors import TesseractProError, parse_retry_after
from ._version import __version__

DEFAULT_BASE_URL = "https://api.tesseractpro.io/v1"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2

INITIAL_RETRY_DELAY = 0.5
MAX_RETRY_DELAY = 8.0
MAX_RETRY_AFTER = 60.0
"""A `Retry-After` longer than this is not waited for: the error is raised."""

_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})

Params = Mapping[str, str | int | None]


@dataclass(frozen=True)
class RateLimitInfo:
    """The `RateLimit-*` headers of the last response that carried them."""

    limit: int | None
    """Requests the bucket allows per window."""
    remaining: int | None
    """Requests left in the current window."""
    reset: int | None
    """Seconds until the bucket is full again."""


@dataclass(frozen=True)
class PreparedRequest:
    method: str
    url: str
    params: dict[str, str | int]
    headers: dict[str, str]
    json: Any
    retry_safe: bool
    """Whether a network error or a 503 may be retried: idempotent methods, and
    POSTs, which always carry an `Idempotency-Key`."""


class ClientConfig:
    def __init__(
        self,
        api_key: str | None,
        base_url: str | None,
        timeout: float,
        max_retries: int,
    ) -> None:
        key = api_key if api_key is not None else os.environ.get("TESSERACTPRO_API_KEY")
        if not key:
            raise TesseractProError(
                "no API key: pass api_key=… or set the TESSERACTPRO_API_KEY environment variable"
            )
        if max_retries < 0:
            raise ValueError("max_retries must be 0 or more")
        self.api_key = key
        self.base_url = (
            base_url or os.environ.get("TESSERACTPRO_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.rate_limit: RateLimitInfo | None = None

    def prepare(
        self,
        method: str,
        path: str,
        *,
        params: Params | None = None,
        json: Any = None,
        idempotency_key: str | None = None,
        if_match: str | None = None,
    ) -> PreparedRequest:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": f"tesseractpro-python/{__version__}",
        }
        if method == "POST":
            # One key per call, reused by every retry of it.
            headers["Idempotency-Key"] = idempotency_key or str(uuid.uuid4())
        elif idempotency_key is not None:
            raise ValueError("idempotency_key applies to POST requests only")
        if if_match is not None:
            headers["If-Match"] = if_match
        return PreparedRequest(
            method=method,
            url=self.base_url + path,
            params={k: v for k, v in (params or {}).items() if v is not None},
            headers=headers,
            json=json,
            retry_safe=method in _IDEMPOTENT_METHODS or method == "POST",
        )

    def build(
        self, client: httpx.Client | httpx.AsyncClient, req: PreparedRequest
    ) -> httpx.Request:
        return client.build_request(
            req.method,
            req.url,
            params=req.params or None,
            headers=req.headers,
            json=req.json,
            timeout=self.timeout,
        )

    def retry_delay(
        self, req: PreparedRequest, attempt: int, response: httpx.Response | None
    ) -> float | None:
        """Seconds to wait before retry number `attempt + 1`, or `None` for no retry.

        Retried: 429 for every method (the API refuses a rate-limited request
        before acting on it), and 503 and network errors for requests that are
        safe to repeat. `Retry-After` is honoured; without it the delay grows
        exponentially with jitter.
        """
        if attempt >= self.max_retries:
            return None
        if response is None:
            if not req.retry_safe:
                return None
        elif response.status_code == 429:
            pass
        elif response.status_code == 503:
            if not req.retry_safe:
                return None
        else:
            return None
        if response is not None:
            retry_after = parse_retry_after(response)
            if retry_after is not None:
                return retry_after if retry_after <= MAX_RETRY_AFTER else None
        backoff = min(MAX_RETRY_DELAY, INITIAL_RETRY_DELAY * 2**attempt)
        return backoff * (0.5 + random.random() / 2)

    def record_rate_limit(self, response: httpx.Response) -> None:
        headers = response.headers
        if "RateLimit-Limit" not in headers and "RateLimit-Remaining" not in headers:
            return
        self.rate_limit = RateLimitInfo(
            limit=_int_header(headers, "RateLimit-Limit"),
            remaining=_int_header(headers, "RateLimit-Remaining"),
            reset=_int_header(headers, "RateLimit-Reset"),
        )


def _int_header(headers: httpx.Headers, name: str) -> int | None:
    value = headers.get(name)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def path_param(value: object) -> str:
    return quote(str(value), safe="")


def epoch_ms(value: int | datetime | None) -> int | None:
    """Epoch milliseconds from an int (taken as epoch ms) or an aware datetime."""
    if value is None or isinstance(value, int):
        return value
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return int(value.timestamp() * 1000)


def resolve_if_match(value: str | APIModel | None) -> str | None:
    """`If-Match` from a tag, or from the `etag` a resource was read with."""
    if value is None or isinstance(value, str):
        return value
    if value.etag is None:
        raise ValueError(
            f"this {type(value).__name__} has no etag (it was not read on its own over "
            "REST); fetch it with get() or pass the ETag string"
        )
    return value.etag


M = TypeVar("M", bound=APIModel)


def parse_model(model: type[M], response: httpx.Response) -> M:
    result = model.model_validate_json(response.content)
    result._etag = response.headers.get("ETag")
    return result
