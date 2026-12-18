from __future__ import annotations

import email.utils
import time

import httpx
from pydantic import ValidationError as _PydanticValidationError

from ._generated.models import FieldError, Problem

__all__ = [
    "APIConnectionError",
    "APIError",
    "APITimeoutError",
    "AuthenticationError",
    "BadRequestError",
    "ConflictError",
    "NotFoundError",
    "PermissionDeniedError",
    "PlanRequiredError",
    "PreconditionFailedError",
    "RateLimitError",
    "ServerError",
    "TesseractProError",
    "ValidationError",
]


class TesseractProError(Exception):
    """Base of every error this library raises."""


class APIConnectionError(TesseractProError):
    """The request did not get a response: DNS, connect or transfer failure."""


class APITimeoutError(APIConnectionError):
    """The request timed out."""


class APIError(TesseractProError):
    """The API answered with an error status.

    `problem` is the RFC 9457 problem the API sent, or `None` when the body was
    not one (for example an error page of a proxy).
    """

    status: int
    code: str | None
    request_id: str | None
    problem: Problem | None
    response: httpx.Response

    def __init__(self, response: httpx.Response, problem: Problem | None) -> None:
        self.response = response
        self.status = response.status_code
        self.problem = problem
        self.code = problem.code if problem is not None else None
        self.request_id = (
            problem.request_id if problem is not None else response.headers.get("Request-Id")
        )
        summary = (problem.detail or problem.title) if problem is not None else None
        message = f"{self.status} {self.code or response.reason_phrase}"
        if summary:
            message += f": {summary}"
        if self.request_id:
            message += f" (request {self.request_id})"
        super().__init__(message)


class BadRequestError(APIError):
    """400: malformed request, bad query parameter, unknown or expired cursor."""


class AuthenticationError(APIError):
    """401: no key, an unknown or revoked key, or an expired key."""


class PlanRequiredError(APIError):
    """402: the account is not on the Pro plan."""


class PermissionDeniedError(APIError):
    """403: missing scope (`scope` names it), blocked key, suspended API access
    or blocked account."""

    @property
    def scope(self) -> str | None:
        return self.problem.scope if self.problem is not None else None


class NotFoundError(APIError):
    """404: no such resource visible to the key (`not-found`), or a market that
    records no trades (`trades-not-recorded`)."""


class ConflictError(APIError):
    """409: the first request with this `Idempotency-Key` is still running."""


class PreconditionFailedError(APIError):
    """412: `If-Match` names a version that is no longer current."""

    @property
    def current_etag(self) -> str | None:
        """The resource's current `ETag`, when the API sent it."""
        etag: str | None = self.response.headers.get("ETag")
        return etag


class ValidationError(APIError):
    """422: well-formed but invalid (`validation-failed` with `errors`,
    `unsupported-timeframe`, `idempotency-key-reused`)."""

    @property
    def errors(self) -> list[FieldError]:
        if self.problem is None or self.problem.errors is None:
            return []
        return self.problem.errors


class RateLimitError(APIError):
    """429: a rate limit was reached; `retry_after` says for how long, in seconds."""

    @property
    def retry_after(self) -> float | None:
        return parse_retry_after(self.response)


class ServerError(APIError):
    """5xx: an internal error (`internal`) or an unavailable dependency (`unavailable`)."""


_BY_STATUS: dict[int, type[APIError]] = {
    400: BadRequestError,
    401: AuthenticationError,
    402: PlanRequiredError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    412: PreconditionFailedError,
    422: ValidationError,
    429: RateLimitError,
}


def error_from_response(response: httpx.Response) -> APIError:
    problem: Problem | None = None
    try:
        problem = Problem.model_validate_json(response.content)
    except _PydanticValidationError:
        problem = None
    cls = _BY_STATUS.get(response.status_code)
    if cls is None:
        cls = ServerError if response.status_code >= 500 else APIError
    return cls(response, problem)


def parse_retry_after(response: httpx.Response) -> float | None:
    """`Retry-After` in seconds: delta-seconds or an HTTP date."""
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            date = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        seconds = date.timestamp() - time.time()
    return max(0.0, seconds)
