from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from .._core import parse_model, path_param, resolve_if_match
from .._generated.models import Script, ScriptCheck, ScriptPage, ScriptSummary
from .._pagination import AsyncPage, SyncPage

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncScripts", "Scripts"]


def _create_body(name: str, source: str, description: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"name": name, "source": source}
    if description is not None:
        body["description"] = description
    return body


def _update_body(name: str | None, description: str | None, source: str | None) -> dict[str, Any]:
    body = {
        k: v
        for k, v in (("name", name), ("description", description), ("source", source))
        if v is not None
    }
    if not body:
        raise ValueError("give at least one of name, description, source")
    return body


class Scripts:
    """Your TScript scripts (scopes `scripts:read`, `scripts:write`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> SyncPage[ScriptSummary]:
        """Your scripts, the most recently changed first (`listScripts`)."""
        response = self._client._request(
            "GET", "/scripts", params={"limit": limit, "cursor": cursor}
        )
        page = parse_model(ScriptPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(limit=limit, cursor=next_cursor),
        )

    def get(self, script_id: str | UUID) -> Script:
        """One of your scripts with its source and inputs (`getScript`)."""
        return parse_model(
            Script, self._client._request("GET", f"/scripts/{path_param(script_id)}")
        )

    def create(
        self,
        *,
        name: str,
        source: str,
        description: str | None = None,
        idempotency_key: str | None = None,
    ) -> Script:
        """Saves a new script as the script editor does (`createScript`)."""
        response = self._client._request(
            "POST",
            "/scripts",
            json=_create_body(name, source, description),
            idempotency_key=idempotency_key,
        )
        return parse_model(Script, response)

    def update(
        self,
        script_id: str | UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        source: str | None = None,
        if_match: str | Script | None = None,
    ) -> Script:
        """Changes the name, description or source of one of your scripts
        (`updateScript`). With `if_match` (an ETag or a script read before) the
        change applies only while the script is unchanged."""
        response = self._client._request(
            "PATCH",
            f"/scripts/{path_param(script_id)}",
            json=_update_body(name, description, source),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Script, response)

    def check(self, source: str) -> ScriptCheck:
        """Checks a script as the app's script editor does, without running or
        saving it: every error, warning and note with its line and column
        (`checkScript`)."""
        response = self._client._request("POST", "/scripts/check", json={"source": source})
        return parse_model(ScriptCheck, response)


class AsyncScripts:
    """Your TScript scripts (scopes `scripts:read`, `scripts:write`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self, *, limit: int | None = None, cursor: str | None = None
    ) -> AsyncPage[ScriptSummary]:
        """Your scripts, the most recently changed first (`listScripts`)."""
        response = await self._client._request(
            "GET", "/scripts", params={"limit": limit, "cursor": cursor}
        )
        page = parse_model(ScriptPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(limit=limit, cursor=next_cursor),
        )

    async def get(self, script_id: str | UUID) -> Script:
        """One of your scripts with its source and inputs (`getScript`)."""
        response = await self._client._request("GET", f"/scripts/{path_param(script_id)}")
        return parse_model(Script, response)

    async def create(
        self,
        *,
        name: str,
        source: str,
        description: str | None = None,
        idempotency_key: str | None = None,
    ) -> Script:
        """Saves a new script as the script editor does (`createScript`)."""
        response = await self._client._request(
            "POST",
            "/scripts",
            json=_create_body(name, source, description),
            idempotency_key=idempotency_key,
        )
        return parse_model(Script, response)

    async def update(
        self,
        script_id: str | UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        source: str | None = None,
        if_match: str | Script | None = None,
    ) -> Script:
        """Changes the name, description or source of one of your scripts
        (`updateScript`). With `if_match` (an ETag or a script read before) the
        change applies only while the script is unchanged."""
        response = await self._client._request(
            "PATCH",
            f"/scripts/{path_param(script_id)}",
            json=_update_body(name, description, source),
            if_match=resolve_if_match(if_match),
        )
        return parse_model(Script, response)

    async def check(self, source: str) -> ScriptCheck:
        """Checks a script as the app's script editor does, without running or
        saving it: every error, warning and note with its line and column
        (`checkScript`)."""
        response = await self._client._request("POST", "/scripts/check", json={"source": source})
        return parse_model(ScriptCheck, response)
