from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from typing import Generic, TypeVar

T = TypeVar("T")

__all__ = ["AsyncPage", "SyncPage"]


class SyncPage(Generic[T]):
    """One page of a list, and an iterator over every item of the list.

    `page.data` holds this page's items. Iterating the page yields them and
    then fetches the following pages (`next_cursor`) until the last one.
    """

    def __init__(
        self,
        data: list[T],
        next_cursor: str | None,
        fetch: Callable[[str], SyncPage[T]],
    ) -> None:
        self.data = data
        self.next_cursor = next_cursor
        self._fetch = fetch

    def has_next_page(self) -> bool:
        return self.next_cursor is not None

    def next_page(self) -> SyncPage[T]:
        """Fetches the following page; raises `StopIteration` on the last page."""
        if self.next_cursor is None:
            raise StopIteration("this is the last page")
        return self._fetch(self.next_cursor)

    def iter_pages(self) -> Iterator[SyncPage[T]]:
        """This page and every following page."""
        page = self
        while True:
            yield page
            if page.next_cursor is None:
                return
            page = page._fetch(page.next_cursor)

    def __iter__(self) -> Iterator[T]:
        for page in self.iter_pages():
            yield from page.data

    def __repr__(self) -> str:
        return f"SyncPage(items={len(self.data)}, next_cursor={self.next_cursor!r})"


class AsyncPage(Generic[T]):
    """One page of a list, and an async iterator over every item of the list.

    `page.data` holds this page's items. `async for` over the page yields them
    and then fetches the following pages (`next_cursor`) until the last one.
    """

    def __init__(
        self,
        data: list[T],
        next_cursor: str | None,
        fetch: Callable[[str], Awaitable[AsyncPage[T]]],
    ) -> None:
        self.data = data
        self.next_cursor = next_cursor
        self._fetch = fetch

    def has_next_page(self) -> bool:
        return self.next_cursor is not None

    async def next_page(self) -> AsyncPage[T]:
        """Fetches the following page; raises `StopAsyncIteration` on the last page."""
        if self.next_cursor is None:
            raise StopAsyncIteration("this is the last page")
        return await self._fetch(self.next_cursor)

    async def iter_pages(self) -> AsyncIterator[AsyncPage[T]]:
        """This page and every following page."""
        page = self
        while True:
            yield page
            if page.next_cursor is None:
                return
            page = await page._fetch(page.next_cursor)

    async def __aiter__(self) -> AsyncIterator[T]:
        async for page in self.iter_pages():
            for item in page.data:
                yield item

    def __repr__(self) -> str:
        return f"AsyncPage(items={len(self.data)}, next_cursor={self.next_cursor!r})"
