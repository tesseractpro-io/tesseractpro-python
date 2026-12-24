from __future__ import annotations

import builtins
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, TypedDict
from uuid import UUID

from .._core import parse_model, path_param, resolve_if_match
from .._generated.models import (
    Chart,
    ChartIndicator,
    ChartIndicatorList,
    IndicatorOutput,
    Layout,
    LayoutPage,
    LayoutSummary,
)
from .._pagination import AsyncPage, SyncPage
from ..timeframe import Timeframe
from ..timeframe import timeframe as _timeframe

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncCharts", "AsyncIndicators", "AsyncLayouts", "Charts", "Indicators", "Layouts"]


class _ChartScalingRatio(TypedDict, total=False):
    ratio: float | None


class ChartScalingDict(_ChartScalingRatio):
    """The scaling to set on one timeframe: `auto`, `free`, or `locked` with its
    `ratio` in price units per bar."""

    mode: Literal["auto", "locked", "free"]


def _chart_update(
    market: str | None,
    timeframe: str | Timeframe | None,
    scaling: Mapping[str, ChartScalingDict] | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if market is not None:
        body["market"] = market
    if timeframe is not None:
        body["timeframe"] = _timeframe(timeframe)
    if scaling is not None:
        body["scaling"] = {name: dict(value) for name, value in scaling.items()}
    if not body:
        raise ValueError("give at least one of market, timeframe and scaling")
    return body


def _chart_path(layout_id: str | UUID, chart_id: str) -> str:
    return f"/layouts/{path_param(layout_id)}/charts/{path_param(chart_id)}"


def indicator_body(script_id: str | UUID, inputs: Mapping[str, Any] | None) -> dict[str, Any]:
    body: dict[str, Any] = {"script_id": str(script_id)}
    if inputs is not None:
        body["inputs"] = dict(inputs)
    return body


def _indicator_path(layout_id: str | UUID, chart_id: str, indicator_id: str) -> str:
    return f"{_chart_path(layout_id, chart_id)}/indicators/{path_param(indicator_id)}"


class Indicators:
    """The indicators on a chart (scopes `layouts:read`, `layouts:write`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(self, layout_id: str | UUID, chart_id: str) -> builtins.list[ChartIndicator]:
        """The indicators on a chart (`listChartIndicators`)."""
        response = self._client._request("GET", f"{_chart_path(layout_id, chart_id)}/indicators")
        return parse_model(ChartIndicatorList, response).data

    def add(
        self,
        layout_id: str | UUID,
        chart_id: str,
        *,
        script_id: str | UUID,
        inputs: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> ChartIndicator:
        """Puts an indicator script on a chart (`addIndicator`); open apps show
        it at once. With `if_match` only while the layout is unchanged."""
        response = self._client._request(
            "POST",
            f"{_chart_path(layout_id, chart_id)}/indicators",
            json=indicator_body(script_id, inputs),
            idempotency_key=idempotency_key,
            if_match=resolve_if_match(if_match),
        )
        return parse_model(ChartIndicator, response)

    def remove(
        self,
        layout_id: str | UUID,
        chart_id: str,
        indicator_id: str,
        *,
        if_match: str | Layout | Chart | None = None,
    ) -> None:
        """Takes an indicator off a chart (`removeIndicator`)."""
        self._client._request(
            "DELETE",
            _indicator_path(layout_id, chart_id, indicator_id),
            if_match=resolve_if_match(if_match),
        )

    def output(
        self, layout_id: str | UUID, chart_id: str, indicator_id: str, *, bars: int | None = None
    ) -> IndicatorOutput:
        """Runs an indicator over the chart's newest bars and answers its plots,
        or the error that stops it (`getIndicatorOutput`)."""
        response = self._client._request(
            "GET",
            f"{_indicator_path(layout_id, chart_id, indicator_id)}/output",
            params={"bars": bars},
        )
        return parse_model(IndicatorOutput, response)


class AsyncIndicators:
    """The indicators on a chart (scopes `layouts:read`, `layouts:write`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(self, layout_id: str | UUID, chart_id: str) -> builtins.list[ChartIndicator]:
        """The indicators on a chart (`listChartIndicators`)."""
        response = await self._client._request(
            "GET", f"{_chart_path(layout_id, chart_id)}/indicators"
        )
        return parse_model(ChartIndicatorList, response).data

    async def add(
        self,
        layout_id: str | UUID,
        chart_id: str,
        *,
        script_id: str | UUID,
        inputs: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> ChartIndicator:
        """Puts an indicator script on a chart (`addIndicator`); open apps show
        it at once. With `if_match` only while the layout is unchanged."""
        response = await self._client._request(
            "POST",
            f"{_chart_path(layout_id, chart_id)}/indicators",
            json=indicator_body(script_id, inputs),
            idempotency_key=idempotency_key,
            if_match=resolve_if_match(if_match),
        )
        return parse_model(ChartIndicator, response)

    async def remove(
        self,
        layout_id: str | UUID,
        chart_id: str,
        indicator_id: str,
        *,
        if_match: str | Layout | Chart | None = None,
    ) -> None:
        """Takes an indicator off a chart (`removeIndicator`)."""
        await self._client._request(
            "DELETE",
            _indicator_path(layout_id, chart_id, indicator_id),
            if_match=resolve_if_match(if_match),
        )

    async def output(
        self, layout_id: str | UUID, chart_id: str, indicator_id: str, *, bars: int | None = None
    ) -> IndicatorOutput:
        """Runs an indicator over the chart's newest bars and answers its plots,
        or the error that stops it (`getIndicatorOutput`)."""
        response = await self._client._request(
            "GET",
            f"{_indicator_path(layout_id, chart_id, indicator_id)}/output",
            params={"bars": bars},
        )
        return parse_model(IndicatorOutput, response)


class Charts:
    """The charts of a layout."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client
        self.indicators = Indicators(client)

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
        scaling: Mapping[str, ChartScalingDict] | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> Chart:
        """Sets a chart's market, timeframe or scaling; nothing else in the layout
        changes (`updateChart`). `scaling` holds the price scale of each timeframe
        to change (`{"15m": {"mode": "locked", "ratio": 4.25}}`). With `if_match` (an
        ETag, or a layout or chart read before) the change applies only while the
        layout is unchanged."""
        response = self._client._request(
            "PATCH",
            _chart_path(layout_id, chart_id),
            json=_chart_update(market, timeframe, scaling),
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
        self.indicators = AsyncIndicators(client)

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
        scaling: Mapping[str, ChartScalingDict] | None = None,
        if_match: str | Layout | Chart | None = None,
    ) -> Chart:
        """Sets a chart's market, timeframe or scaling; nothing else in the layout
        changes (`updateChart`). `scaling` holds the price scale of each timeframe
        to change (`{"15m": {"mode": "locked", "ratio": 4.25}}`). With `if_match` (an
        ETag, or a layout or chart read before) the change applies only while the
        layout is unchanged."""
        response = await self._client._request(
            "PATCH",
            _chart_path(layout_id, chart_id),
            json=_chart_update(market, timeframe, scaling),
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
