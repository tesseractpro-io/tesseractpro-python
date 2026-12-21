from __future__ import annotations

from typing import TYPE_CHECKING

from .._core import parse_model
from .._generated.models import Indicator, IndicatorPage
from .._pagination import AsyncPage, SyncPage

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncIndicatorCatalog", "IndicatorCatalog"]


class IndicatorCatalog:
    """The indicators you can put on a chart (scope `layouts:read`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self, *, query: str | None = None, limit: int | None = None, cursor: str | None = None
    ) -> SyncPage[Indicator]:
        """The built-in indicators, your own scripts and those shared with you,
        with `query` only the ones that hold each of its words
        (`listIndicators`)."""
        response = self._client._request(
            "GET", "/indicators", params={"query": query, "limit": limit, "cursor": cursor}
        )
        page = parse_model(IndicatorPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(query=query, limit=limit, cursor=next_cursor),
        )


class AsyncIndicatorCatalog:
    """The indicators you can put on a chart (scope `layouts:read`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self, *, query: str | None = None, limit: int | None = None, cursor: str | None = None
    ) -> AsyncPage[Indicator]:
        """The built-in indicators, your own scripts and those shared with you,
        with `query` only the ones that hold each of its words
        (`listIndicators`)."""
        response = await self._client._request(
            "GET", "/indicators", params={"query": query, "limit": limit, "cursor": cursor}
        )
        page = parse_model(IndicatorPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(query=query, limit=limit, cursor=next_cursor),
        )
