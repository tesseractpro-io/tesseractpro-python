"""Print the last 100 one-hour candles of a market.

TESSERACTPRO_API_KEY=tpro_… python examples/candles.py btcusdt
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

from tesseractpro import TesseractPro


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("market", nargs="?", default="btcusdt")
    parser.add_argument("--timeframe", default="1h")
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()

    with TesseractPro() as client:
        # The first page holds the newest bars, oldest first.
        page = client.markets.candles(args.market, timeframe=args.timeframe, limit=args.count)
        for candle in page.data:
            opened = datetime.fromtimestamp(candle.time / 1000, tz=timezone.utc)
            state = "" if candle.closed else "  (forming)"
            print(
                f"{opened:%Y-%m-%d %H:%M}  O {candle.open}  H {candle.high}  "
                f"L {candle.low}  C {candle.close}  V {candle.volume}{state}"
            )


if __name__ == "__main__":
    main()
