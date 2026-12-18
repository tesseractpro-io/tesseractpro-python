from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from .._core import parse_model, path_param, resolve_if_match
from .._generated.models import Chart, Layout, LayoutPage, LayoutSummary
from .._pagination import AsyncPage, SyncPage
from ..timeframe import Timeframe
from ..timeframe import timeframe as _timeframe

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncCharts", "AsyncLayouts", "Charts", "Layouts"]


def _chart_update(market: str | None, timeframe: str | Timeframe | None) -> dict[str, str]:
    body: dict[str, str] = {}
    if market is not None:
        body["market"] = market
    if timeframe is not None:
        body["timeframe"] = _timeframe(timeframe)
    if not body:
        raise ValueError("give market, timeframe or both")
    return body


def _chart_path(layout_id: str | UUID, chart_id: str) -> str:
    return f"/layouts/{path_param(layout_id)}/charts/{path_param(chart_id)}"


class Charts:
    """The charts of a layout."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def get(self, layout_id: str | UUID, chart_id: str) -> Chart:
        """One chart of a layout (`getChart`). Its `etag` is the layout's."""
        return parse_model(Chart, self._client._request("GET", _chart_path(layout_id, chart_id)))

    def update(
        self,
        layout_id: str | UUID,
        chart_id: str,
        *,
        market: str | None = None,
        timeframe: str | Timeframe | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> Chart:
        """Sets a chart's market, timeframe or both; nothing else in the layout
        changes (`updateChart`). With `if_match` (an ETag, or a layout or chart
        read before) the change applies only while the layout is unchanged."""
        response = self._client._request(
            "PATCH",
            _chart_path(layout_id, chart_id),
            json=_chart_update(market, timeframe),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Chart, response)


class Layouts:
    """Layouts and their charts (scopes `layouts:read`, `layouts:write`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client
        self.charts = Charts(client)

    def list(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> SyncPage[LayoutSummary]:
        """The layouts the key's owner may edit, newest change first (`listLayouts`)."""
        response = self._client._request(
            "GET", "/layouts", params={"limit": limit, "cursor": cursor}
        )
        page = parse_model(LayoutPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(limit=limit, cursor=next_cursor),
        )

    def get(self, layout_id: str | UUID) -> Layout:
        """One layout with its charts (`getLayout`)."""
        response = self._client._request("GET", f"/layouts/{path_param(layout_id)}")
        return parse_model(Layout, response)


class AsyncCharts:
    """The charts of a layout."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def get(self, layout_id: str | UUID, chart_id: str) -> Chart:
        """One chart of a layout (`getChart`). Its `etag` is the layout's."""
        response = await self._client._request("GET", _chart_path(layout_id, chart_id))
        return parse_model(Chart, response)

    async def update(
        self,
        layout_id: str | UUID,
        chart_id: str,
        *,
        market: str | None = None,
        timeframe: str | Timeframe | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> Chart:
        """Sets a chart's market, timeframe or both; nothing else in the layout
        changes (`updateChart`). With `if_match` (an ETag, or a layout or chart
        read before) the change applies only while the layout is unchanged."""
        response = await self._client._request(
            "PATCH",
            _chart_path(layout_id, chart_id),
            json=_chart_update(market, timeframe),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Chart, response)


class AsyncLayouts:
    """Layouts and their charts (scopes `layouts:read`, `layouts:write`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client
        self.charts = AsyncCharts(client)

    async def list(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> AsyncPage[LayoutSummary]:
        """The layouts the key's owner may edit, newest change first (`listLayouts`)."""
        response = await self._client._request(
            "GET", "/layouts", params={"limit": limit, "cursor": cursor}
        )
        page = parse_model(LayoutPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(limit=limit, cursor=next_cursor),
        )

    async def get(self, layout_id: str | UUID) -> Layout:
        """One layout with its charts (`getLayout`)."""
        response = await self._client._request("GET", f"/layouts/{path_param(layout_id)}")
        return parse_model(Layout, response)
