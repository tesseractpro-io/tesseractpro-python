from __future__ import annotations

from typing import TYPE_CHECKING

from .._core import parse_model
from .._generated.models import Me as MeModel
from .._generated.models import RealtimeToken

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncMe", "AsyncRealtimeTokens", "Me", "RealtimeTokens"]


class Me:
    """The key in use (any scope)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def get(self) -> MeModel:
        """The key, its owner and its rate limits (`getMe`)."""
        return parse_model(MeModel, self._client._request("GET", "/me"))


class RealtimeTokens:
    """Connection tokens for the realtime WebSocket. `client.realtime()` uses
    these for you."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def create(self) -> RealtimeToken:
        """Exchanges the key for a 15-minute connection token (`createRealtimeToken`)."""
        return parse_model(RealtimeToken, self._client._request("POST", "/realtime/token"))


class AsyncMe:
    """The key in use (any scope)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def get(self) -> MeModel:
        """The key, its owner and its rate limits (`getMe`)."""
        return parse_model(MeModel, await self._client._request("GET", "/me"))


class AsyncRealtimeTokens:
    """Connection tokens for the realtime WebSocket. `client.realtime()` uses
    these for you."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def create(self) -> RealtimeToken:
        """Exchanges the key for a 15-minute connection token (`createRealtimeToken`)."""
        return parse_model(RealtimeToken, await self._client._request("POST", "/realtime/token"))
