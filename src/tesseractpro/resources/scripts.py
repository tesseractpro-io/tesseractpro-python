from __future__ import annotations

from typing import TYPE_CHECKING

from .._core import parse_model
from .._generated.models import ScriptCheck

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncScripts", "Scripts"]


class Scripts:
    """TScript scripts. Scope `scripts:read`."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def check(self, source: str) -> ScriptCheck:
        """Checks a script as the app's script editor does, without running or
        saving it: every error, warning and note with its line and column
        (`checkScript`)."""
        response = self._client._request("POST", "/scripts/check", json={"source": source})
        return parse_model(ScriptCheck, response)


class AsyncScripts:
    """TScript scripts. Scope `scripts:read`."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def check(self, source: str) -> ScriptCheck:
        """Checks a script as the app's script editor does, without running or
        saving it: every error, warning and note with its line and column
        (`checkScript`)."""
        response = await self._client._request("POST", "/scripts/check", json={"source": source})
        return parse_model(ScriptCheck, response)
