from __future__ import annotations

import builtins
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, TypedDict
from uuid import UUID

from .._core import parse_model, path_param, resolve_if_match
from .._generated.models import (
    Drawing,
    DrawingPage,
    DrawingTool,
    DrawingToolList,
    Point,
)
from .._pagination import AsyncPage, SyncPage
from ..timeframe import Timeframe
from ..timeframe import timeframe as _timeframe

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncDrawingTools", "AsyncDrawings", "DrawingTools", "Drawings", "PointDict"]


class PointDict(TypedDict):
    """A drawing point: `time` in epoch ms (fractions fall between bars), `price`."""

    time: float
    price: float


PointLike = Point | PointDict


def _points(points: Sequence[PointLike]) -> builtins.list[dict[str, float]]:
    return [
        {"time": p.time, "price": p.price}
        if isinstance(p, Point)
        else {"time": p["time"], "price": p["price"]}
        for p in points
    ]


def _create_body(
    market: str,
    timeframe: str | Timeframe,
    tool_id: str,
    points: Sequence[PointLike],
    constants: Mapping[str, Any] | None,
    hidden: bool | None,
    global_: bool | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "market": market,
        "timeframe": _timeframe(timeframe),
        "tool_id": tool_id,
        "points": _points(points),
    }
    if constants is not None:
        body["constants"] = dict(constants)
    if hidden is not None:
        body["hidden"] = hidden
    if global_ is not None:
        body["global"] = global_
    return body


def _update_body(
    points: Sequence[PointLike] | None,
    constants: Mapping[str, Any] | None,
    hidden: bool | None,
    global_: bool | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if points is not None:
        body["points"] = _points(points)
    if constants is not None:
        body["constants"] = dict(constants)
    if hidden is not None:
        body["hidden"] = hidden
    if global_ is not None:
        body["global"] = global_
    if not body:
        raise ValueError("give at least one of points, constants, hidden, global_")
    return body


def _list_params(
    market: str, timeframe: str | Timeframe | None, limit: int | None, cursor: str | None
) -> dict[str, str | int | None]:
    return {
        "market": market,
        "timeframe": _timeframe(timeframe) if timeframe is not None else None,
        "limit": limit,
        "cursor": cursor,
    }


class DrawingTools:
    """The tools drawings are made with (scope `drawings:read`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(self) -> builtins.list[DrawingTool]:
        """The built-in tools and the caller's tscript drawing tools (`listDrawingTools`)."""
        return parse_model(DrawingToolList, self._client._request("GET", "/drawing-tools")).data


class Drawings:
    """Drawings on charts (scopes `drawings:read`, `drawings:write`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self,
        layout_id: str | UUID,
        *,
        market: str,
        timeframe: str | Timeframe | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Drawing]:
        """Drawings of a layout on one market, oldest first (`listDrawings`).

        With `timeframe`, only the drawings made on it plus the market's global
        drawings.
        """
        response = self._client._request(
            "GET",
            f"/layouts/{path_param(layout_id)}/drawings",
            params=_list_params(market, timeframe, limit, cursor),
        )
        page = parse_model(DrawingPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                layout_id, market=market, timeframe=timeframe, limit=limit, cursor=next_cursor
            ),
        )

    def create(
        self,
        layout_id: str | UUID,
        *,
        market: str,
        timeframe: str | Timeframe,
        tool_id: str,
        points: Sequence[PointLike],
        constants: Mapping[str, Any] | None = None,
        hidden: bool | None = None,
        global_: bool | None = None,
        idempotency_key: str | None = None,
    ) -> Drawing:
        """Draws on a layout's chart for `market` and `timeframe` (`createDrawing`).

        `points` and `constants` must match the tool (`drawing_tools.list()`).
        The request carries an `Idempotency-Key` (generated unless given), so a
        retry never draws twice.
        """
        response = self._client._request(
            "POST",
            f"/layouts/{path_param(layout_id)}/drawings",
            json=_create_body(market, timeframe, tool_id, points, constants, hidden, global_),
            idempotency_key=idempotency_key,
        )
        return parse_model(Drawing, response)

    def get(self, drawing_id: str | UUID) -> Drawing:
        """One drawing (`getDrawing`)."""
        response = self._client._request("GET", f"/drawings/{path_param(drawing_id)}")
        return parse_model(Drawing, response)

    def update(
        self,
        drawing_id: str | UUID,
        *,
        points: Sequence[PointLike] | None = None,
        constants: Mapping[str, Any] | None = None,
        hidden: bool | None = None,
        global_: bool | None = None,
        if_match: str | Drawing | None = None,
    ) -> Drawing:
        """Changes the fields given (`updateDrawing`): `points` replaces every
        point, `constants` sets the ones given and keeps the others. With
        `if_match` (an ETag or a drawing read before) the change applies only
        while the drawing is unchanged."""
        response = self._client._request(
            "PATCH",
            f"/drawings/{path_param(drawing_id)}",
            json=_update_body(points, constants, hidden, global_),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Drawing, response)

    def delete(self, drawing_id: str | UUID, *, if_match: str | Drawing | None = None) -> None:
        """Deletes a drawing (`deleteDrawing`)."""
        self._client._request(
            "DELETE", f"/drawings/{path_param(drawing_id)}", if_match=resolve_if_match(if_match)
        )


class AsyncDrawingTools:
    """The tools drawings are made with (scope `drawings:read`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(self) -> builtins.list[DrawingTool]:
        """The built-in tools and the caller's tscript drawing tools (`listDrawingTools`)."""
        response = await self._client._request("GET", "/drawing-tools")
        return parse_model(DrawingToolList, response).data


class AsyncDrawings:
    """Drawings on charts (scopes `drawings:read`, `drawings:write`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self,
        layout_id: str | UUID,
        *,
        market: str,
        timeframe: str | Timeframe | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Drawing]:
        """Drawings of a layout on one market, oldest first (`listDrawings`).

        With `timeframe`, only the drawings made on it plus the market's global
        drawings.
        """
        response = await self._client._request(
            "GET",
            f"/layouts/{path_param(layout_id)}/drawings",
            params=_list_params(market, timeframe, limit, cursor),
        )
        page = parse_model(DrawingPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                layout_id, market=market, timeframe=timeframe, limit=limit, cursor=next_cursor
            ),
        )

    async def create(
        self,
        layout_id: str | UUID,
        *,
        market: str,
        timeframe: str | Timeframe,
        tool_id: str,
        points: Sequence[PointLike],
        constants: Mapping[str, Any] | None = None,
        hidden: bool | None = None,
        global_: bool | None = None,
        idempotency_key: str | None = None,
    ) -> Drawing:
        """Draws on a layout's chart for `market` and `timeframe` (`createDrawing`).

        `points` and `constants` must match the tool (`drawing_tools.list()`).
        The request carries an `Idempotency-Key` (generated unless given), so a
        retry never draws twice.
        """
        response = await self._client._request(
            "POST",
            f"/layouts/{path_param(layout_id)}/drawings",
            json=_create_body(market, timeframe, tool_id, points, constants, hidden, global_),
            idempotency_key=idempotency_key,
        )
        return parse_model(Drawing, response)

    async def get(self, drawing_id: str | UUID) -> Drawing:
        """One drawing (`getDrawing`)."""
        response = await self._client._request("GET", f"/drawings/{path_param(drawing_id)}")
        return parse_model(Drawing, response)

    async def update(
        self,
        drawing_id: str | UUID,
        *,
        points: Sequence[PointLike] | None = None,
        constants: Mapping[str, Any] | None = None,
        hidden: bool | None = None,
        global_: bool | None = None,
        if_match: str | Drawing | None = None,
    ) -> Drawing:
        """Changes the fields given (`updateDrawing`): `points` replaces every
        point, `constants` sets the ones given and keeps the others. With
        `if_match` (an ETag or a drawing read before) the change applies only
        while the drawing is unchanged."""
        response = await self._client._request(
            "PATCH",
            f"/drawings/{path_param(drawing_id)}",
            json=_update_body(points, constants, hidden, global_),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Drawing, response)

    async def delete(
        self, drawing_id: str | UUID, *, if_match: str | Drawing | None = None
    ) -> None:
        """Deletes a drawing (`deleteDrawing`)."""
        await self._client._request(
            "DELETE", f"/drawings/{path_param(drawing_id)}", if_match=resolve_if_match(if_match)
        )
