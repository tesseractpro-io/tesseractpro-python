from __future__ import annotations

import builtins
from typing import TYPE_CHECKING

from .._core import parse_model, path_param
from .._generated.models import DocHit, DocHitList, DocPage

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncDocs", "Docs"]


def _search_params(
    query: str, book: str | None, language: str | None, limit: int | None
) -> dict[str, str | int | None]:
    return {"query": query, "book": book, "language": language, "limit": limit}


def _page_params(path: str | None, language: str | None) -> dict[str, str | int | None]:
    return {"path": path, "language": language}


class Docs:
    """The Tesseract Pro documentation: the user manual (`manual`), the TScript
    handbook (`tscript`) and the API documentation (`api`), in the user's
    language where a page is translated (any scope)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def search(
        self,
        query: str,
        *,
        book: str | None = None,
        language: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[DocHit]:
        """The pages that match `query`, the best first (`searchDocs`)."""
        response = self._client._request(
            "GET", "/docs/search", params=_search_params(query, book, language, limit)
        )
        return parse_model(DocHitList, response).data

    def get(self, book: str, *, path: str | None = None, language: str | None = None) -> DocPage:
        """A page of a book as Markdown; the book's start page without `path` (`getDoc`)."""
        response = self._client._request(
            "GET", f"/docs/{path_param(book)}/page", params=_page_params(path, language)
        )
        return parse_model(DocPage, response)


class AsyncDocs:
    """The Tesseract Pro documentation: the user manual (`manual`), the TScript
    handbook (`tscript`) and the API documentation (`api`), in the user's
    language where a page is translated (any scope)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def search(
        self,
        query: str,
        *,
        book: str | None = None,
        language: str | None = None,
        limit: int | None = None,
    ) -> builtins.list[DocHit]:
        """The pages that match `query`, the best first (`searchDocs`)."""
        response = await self._client._request(
            "GET", "/docs/search", params=_search_params(query, book, language, limit)
        )
        return parse_model(DocHitList, response).data

    async def get(
        self, book: str, *, path: str | None = None, language: str | None = None
    ) -> DocPage:
        """A page of a book as Markdown; the book's start page without `path` (`getDoc`)."""
        response = await self._client._request(
            "GET", f"/docs/{path_param(book)}/page", params=_page_params(path, language)
        )
        return parse_model(DocPage, response)
