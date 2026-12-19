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
    OrderRejectedError,
    PermissionDeniedError,
    PlanRequiredError,
    PreconditionFailedError,
    RateLimitError,
    ServerError,
    TesseractProError,
    TradingAccountDisabledError,
    TradingDisabledError,
    TradingSuspendedError,
    ValidationError,
)
from ._pagination import AsyncPage, SyncPage
from ._realtime import (
    AsyncRealtime,
    AsyncSubscription,
    CandleEvent,
    DrawingEvent,
    FillEvent,
    LayoutEvent,
    OrderEvent,
    PositionEvent,
    QuoteEvent,
    RealtimeDisconnectedError,
    RealtimeError,
    Resync,
    SubscriptionLimitError,
    SubscriptionPermissionError,
    TradesEvent,
    TradingAccountEvent,
)
from ._sync_realtime import Realtime, Subscription
from ._version import __version__
from .sizing import (
    estimated_liquidation_price,
    quantity_from_amount,
    required_margin,
    round_to_tick,
)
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
    "FillEvent",
    "LayoutEvent",
    "NotFoundError",
    "OrderEvent",
    "OrderRejectedError",
    "PermissionDeniedError",
    "PlanRequiredError",
    "PositionEvent",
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
    "TradingAccountDisabledError",
    "TradingAccountEvent",
    "TradingDisabledError",
    "TradingSuspendedError",
    "ValidationError",
    "__version__",
    "estimated_liquidation_price",
    "quantity_from_amount",
    "required_margin",
    "round_to_tick",
]
