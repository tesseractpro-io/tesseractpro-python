"""Follow the fills of your paper trading accounts live, including orders
placed in the Tesseract Pro app.

    TESSERACTPRO_API_KEY=tpro_… python examples/watch_fills.py

The key needs the scope trading:read. Stop with Ctrl-C.
"""

from __future__ import annotations

import argparse

from tesseractpro import Resync, TesseractPro
from tesseractpro.types import Fill


def show(fill: Fill, note: str = "") -> None:
    pnl = f"  realized {fill.realized_pnl}" if fill.realized_pnl else ""
    what = f"{fill.market} {fill.side} {fill.quantity} at {fill.price}"
    print(f"{fill.created_at:%H:%M:%S} {what}{pnl}{note}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, help="stop after this many fills")
    args = parser.parse_args()

    with TesseractPro() as client, client.realtime() as realtime:
        seen = 0
        for event in realtime.fills():
            if isinstance(event, Resync):
                # The channel keeps no history: after subscribing, and after a
                # reconnect, earlier fills are only in the REST list. Read the latest.
                for account in client.trading.accounts.list():
                    for fill in client.trading.fills.list(account.id, limit=10).data:
                        show(fill, "  (re-read)")
                continue
            show(event.data.fill)
            seen += 1
            if args.count is not None and seen >= args.count:
                break


if __name__ == "__main__":
    main()
