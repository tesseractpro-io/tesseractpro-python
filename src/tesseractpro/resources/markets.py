from __future__ import annotations

import builtins
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING

from .._core import epoch_ms, parse_model, path_param
from .._generated.models import (
    Candle,
    CandlePage,
    Market,
    MarketPage,
    Quote,
    QuoteList,
    Trade,
    TradePage,
)
from .._pagination import AsyncPage, SyncPage
from ..timeframe import Timeframe
from ..timeframe import timeframe as _timeframe

if TYPE_CHECKING:
    from .._async_client import AsyncTesseractPro
    from .._client import TesseractPro

__all__ = ["AsyncMarkets", "Markets"]


def _quotes_param(markets: str | Sequence[str]) -> str:
    items = [markets] if isinstance(markets, str) else list(markets)
    if not items:
        raise ValueError("markets must name at least one market")
    return ",".join(items)


def _candle_params(
    timeframe: str | Timeframe,
    start: int | datetime | None,
    end: int | datetime | None,
    limit: int | None,
    cursor: str | None,
) -> dict[str, str | int | None]:
    return {
        "timeframe": _timeframe(timeframe),
        "start": epoch_ms(start),
        "end": epoch_ms(end),
        "limit": limit,
        "cursor": cursor,
    }


def _trade_params(
    start: int | datetime | None,
    end: int | datetime | None,
    limit: int | None,
    cursor: str | None,
) -> dict[str, str | int | None]:
    return {"start": epoch_ms(start), "end": epoch_ms(end), "limit": limit, "cursor": cursor}


class Markets:
    """Markets, quotes, candles and trades (scope `market:read`)."""

    def __init__(self, client: TesseractPro) -> None:
        self._client = client

    def list(
        self,
        *,
        asset_type: str | None = None,
        q: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Market]:
        """Active markets, ordered by identifier (`listMarkets`)."""
        response = self._client._request(
            "GET",
            "/markets",
            params={"asset_type": asset_type, "q": q, "limit": limit, "cursor": cursor},
        )
        page = parse_model(MarketPage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                asset_type=asset_type, q=q, limit=limit, cursor=next_cursor
            ),
        )

    def get(self, market: str) -> Market:
        """One active market (`getMarket`)."""
        return parse_model(Market, self._client._request("GET", f"/markets/{path_param(market)}"))

    def quotes(self, markets: str | Sequence[str]) -> builtins.list[Quote]:
        """Latest price and 24-hour change of up to 50 markets, in request order
        (`listQuotes`)."""
        response = self._client._request(
            "GET", "/quotes", params={"markets": _quotes_param(markets)}
        )
        return parse_model(QuoteList, response).data

    def candles(
        self,
        market: str,
        *,
        timeframe: str | Timeframe,
        start: int | datetime | None = None,
        end: int | datetime | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Candle]:
        """Candles that open in `[start, end)` (`listCandles`).

        Each page is oldest first; pages walk back in time, so the first page
        holds the newest `limit` bars before `end`. Times are epoch
        milliseconds or aware datetimes.
        """
        response = self._client._request(
            "GET",
            f"/markets/{path_param(market)}/candles",
            params=_candle_params(timeframe, start, end, limit, cursor),
        )
        page = parse_model(CandlePage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.candles(
                market, timeframe=timeframe, start=start, end=end, limit=limit, cursor=next_cursor
            ),
        )

    def trades(
        self,
        market: str,
        *,
        start: int | datetime | None = None,
        end: int | datetime | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> SyncPage[Trade]:
        """Recorded trades executed in `[start, end)`, oldest first, in a window of
        at most 24 hours (`listTrades`)."""
        response = self._client._request(
            "GET",
            f"/markets/{path_param(market)}/trades",
            params=_trade_params(start, end, limit, cursor),
        )
        page = parse_model(TradePage, response)
        return SyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.trades(
                market, start=start, end=end, limit=limit, cursor=next_cursor
            ),
        )


class AsyncMarkets:
    """Markets, quotes, candles and trades (scope `market:read`)."""

    def __init__(self, client: AsyncTesseractPro) -> None:
        self._client = client

    async def list(
        self,
        *,
        asset_type: str | None = None,
        q: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Market]:
        """Active markets, ordered by identifier (`listMarkets`)."""
        response = await self._client._request(
            "GET",
            "/markets",
            params={"asset_type": asset_type, "q": q, "limit": limit, "cursor": cursor},
        )
        page = parse_model(MarketPage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.list(
                asset_type=asset_type, q=q, limit=limit, cursor=next_cursor
            ),
        )

    async def get(self, market: str) -> Market:
        """One active market (`getMarket`)."""
        response = await self._client._request("GET", f"/markets/{path_param(market)}")
        return parse_model(Market, response)

    async def quotes(self, markets: str | Sequence[str]) -> builtins.list[Quote]:
        """Latest price and 24-hour change of up to 50 markets, in request order
        (`listQuotes`)."""
        response = await self._client._request(
            "GET", "/quotes", params={"markets": _quotes_param(markets)}
        )
        return parse_model(QuoteList, response).data

    async def candles(
        self,
        market: str,
        *,
        timeframe: str | Timeframe,
        start: int | datetime | None = None,
        end: int | datetime | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Candle]:
        """Candles that open in `[start, end)` (`listCandles`).

        Each page is oldest first; pages walk back in time, so the first page
        holds the newest `limit` bars before `end`. Times are epoch
        milliseconds or aware datetimes.
        """
        response = await self._client._request(
            "GET",
            f"/markets/{path_param(market)}/candles",
            params=_candle_params(timeframe, start, end, limit, cursor),
        )
        page = parse_model(CandlePage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.candles(
                market, timeframe=timeframe, start=start, end=end, limit=limit, cursor=next_cursor
            ),
        )

    async def trades(
        self,
        market: str,
        *,
        start: int | datetime | None = None,
        end: int | datetime | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> AsyncPage[Trade]:
        """Recorded trades executed in `[start, end)`, oldest first, in a window of
        at most 24 hours (`listTrades`)."""
        response = await self._client._request(
            "GET",
            f"/markets/{path_param(market)}/trades",
            params=_trade_params(start, end, limit, cursor),
        )
        page = parse_model(TradePage, response)
        return AsyncPage(
            page.data,
            page.next_cursor,
            lambda next_cursor: self.trades(
                market, start=start, end=end, limit=limit, cursor=next_cursor
            ),
        )
