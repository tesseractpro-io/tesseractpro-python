from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any
from uuid import UUID

from .._core import parse_model, path_param
from .._generated.models import ChartIndicator, View, ViewList
from .layouts import indicator_body

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncViews", "Views"]


def _view_range(span: str | None, start: int | None, end: int | None) -> dict[str, str | int]:
    body: dict[str, str | int] = {}
    if span is not None:
        body["span"] = span
    if start is not None:
        body["start"] = start
    if end is not None:
        body["end"] = end
    if not body:
        raise ValueError("give span, start, end, or start and end")
    return body


class Views:
    """The charts open in the app, one view per browser tab, window or phone
    (scopes `layouts:read`, `layouts:write`). `"current"` names the view the
    user interacted with last."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(self) -> ViewList:
        """Every open view, the current one first (`listViews`)."""
        return parse_model(ViewList, self._client._request("GET", "/views"))

    def get(self, view_id: str) -> View:
        """One view, or the current one with `"current"` (`getView`)."""
        return parse_model(View, self._client._request("GET", f"/views/{path_param(view_id)}"))

    def set_range(
        self,
        view_id: str,
        *,
        span: str | None = None,
        start: int | None = None,
        end: int | None = None,
    ) -> View:
        """Zooms and scrolls the view's chart, live in that tab only
        (`setChartView`): `span="2W"` shows the last two weeks. Returns the view
        as the tab reports it afterwards, or as it was when the tab did not
        confirm in time."""
        response = self._client._request(
            "PUT", f"/views/{path_param(view_id)}/range", json=_view_range(span, start, end)
        )
        return parse_model(View, response)

    def add_indicator(
        self,
        view_id: str,
        *,
        script_id: str | UUID,
        inputs: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> ChartIndicator:
        """Puts an indicator script on the view's chart (`addViewIndicator`);
        open apps show it at once."""
        response = self._client._request(
            "POST",
            f"/views/{path_param(view_id)}/indicators",
            json=indicator_body(script_id, inputs),
            idempotency_key=idempotency_key,
        )
        return parse_model(ChartIndicator, response)


class AsyncViews:
    """The charts open in the app, one view per browser tab, window or phone
    (scopes `layouts:read`, `layouts:write`). `"current"` names the view the
    user interacted with last."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(self) -> ViewList:
        """Every open view, the current one first (`listViews`)."""
        return parse_model(ViewList, await self._client._request("GET", "/views"))

    async def get(self, view_id: str) -> View:
        """One view, or the current one with `"current"` (`getView`)."""
        response = await self._client._request("GET", f"/views/{path_param(view_id)}")
        return parse_model(View, response)

    async def set_range(
        self,
        view_id: str,
        *,
        span: str | None = None,
        start: int | None = None,
        end: int | None = None,
    ) -> View:
        """Zooms and scrolls the view's chart, live in that tab only
        (`setChartView`): `span="2W"` shows the last two weeks. Returns the view
        as the tab reports it afterwards, or as it was when the tab did not
        confirm in time."""
        response = await self._client._request(
            "PUT", f"/views/{path_param(view_id)}/range", json=_view_range(span, start, end)
        )
        return parse_model(View, response)

    async def add_indicator(
        self,
        view_id: str,
        *,
        script_id: str | UUID,
        inputs: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> ChartIndicator:
        """Puts an indicator script on the view's chart (`addViewIndicator`);
        open apps show it at once."""
        response = await self._client._request(
            "POST",
            f"/views/{path_param(view_id)}/indicators",
            json=indicator_body(script_id, inputs),
            idempotency_key=idempotency_key,
        )
        return parse_model(ChartIndicator, response)
