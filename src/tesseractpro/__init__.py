"""Official Python client for the Tesseract Pro API (REST and realtime).

    from tesseractpro import TesseractPro, AsyncTesseractPro

Keys are secrets: use this library on servers, never in code shipped to users.
"""

from ._async_client import AsyncTesseractPro
from ._client import TesseractPro
from ._core import DEFAULT_BASE_URL, RateLimitInfo
from ._errors import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    PlanRequiredError,
    PreconditionFailedError,
    RateLimitError,
    ServerError,
    TesseractProError,
    ValidationError,
)
from ._pagination import AsyncPage, SyncPage
from ._realtime import (
    AsyncRealtime,
    AsyncSubscription,
    CandleEvent,
    DrawingEvent,
    LayoutEvent,
    QuoteEvent,
    RealtimeDisconnectedError,
    RealtimeError,
    Resync,
    SubscriptionLimitError,
    SubscriptionPermissionError,
    TradesEvent,
)
from ._sync_realtime import Realtime, Subscription
from ._version import __version__
from .timeframe import Timeframe, TimeframeError

__all__ = [
    "DEFAULT_BASE_URL",
    "APIConnectionError",
    "APIError",
    "APITimeoutError",
    "AsyncPage",
    "AsyncRealtime",
    "AsyncSubscription",
    "AsyncTesseractPro",
    "AuthenticationError",
    "BadRequestError",
    "CandleEvent",
    "ConflictError",
    "DrawingEvent",
    "LayoutEvent",
    "NotFoundError",
    "PermissionDeniedError",
    "PlanRequiredError",
    "PreconditionFailedError",
    "QuoteEvent",
    "RateLimitError",
    "RateLimitInfo",
    "Realtime",
    "RealtimeDisconnectedError",
    "RealtimeError",
    "Resync",
    "ServerError",
    "Subscription",
    "SubscriptionLimitError",
    "SubscriptionPermissionError",
    "SyncPage",
    "TesseractPro",
    "TesseractProError",
    "Timeframe",
    "TimeframeError",
    "TradesEvent",
    "ValidationError",
    "__version__",
]
