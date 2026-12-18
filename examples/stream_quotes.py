"""Stream the quotes of three markets with the async client.

    TESSERACTPRO_API_KEY=tpro_… python examples/stream_quotes.py btcusdt ethusdt eurusd

The key needs the scope market:read. Stop with Ctrl-C.
"""

from __future__ import annotations

import argparse
import asyncio

from tesseractpro import AsyncRealtime, AsyncTesseractPro, Resync


async def follow(realtime: AsyncRealtime, market: str, count: int | None) -> None:
    seen = 0
    async for event in realtime.quotes(market):
        if isinstance(event, Resync):
            # Market channels keep no history: after a reconnect, read what
            # matters over REST (client.markets.quotes(...)).
            continue
        quote = event.data
        print(f"{quote.market:>10}  {quote.price}  {quote.change_24h_percent}%")
        seen += 1
        if count is not None and seen >= count:
            return


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markets", nargs="*", default=["btcusdt", "ethusdt", "eurusd"])
    parser.add_argument("--count", type=int, help="stop after this many quotes per market")
    args = parser.parse_args()

    async with AsyncTesseractPro() as client:
        # The latest quotes over REST, then live updates.
        for quote in await client.markets.quotes(args.markets):
            print(f"{quote.market:>10}  {quote.price}  {quote.change_24h_percent}%  (REST)")
        async with client.realtime() as realtime:
            await asyncio.gather(*(follow(realtime, m, args.count) for m in args.markets))


if __name__ == "__main__":
    asyncio.run(main())
