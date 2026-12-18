"""Follow drawing changes, including the ones made in the Tesseract Pro app.

    TESSERACTPRO_API_KEY=tpro_… python examples/watch_drawings.py

The key needs the scope drawings:read. Stop with Ctrl-C.
"""

from __future__ import annotations

import argparse

from tesseractpro import Resync, TesseractPro
from tesseractpro.types import DrawingDeletedEnvelope, DrawingEnvelope, DrawingsClearedEnvelope


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, help="stop after this many events")
    args = parser.parse_args()

    with TesseractPro() as client, client.realtime() as realtime:
        seen = 0
        for event in realtime.drawings():
            if isinstance(event, Resync):
                # Events were missed while disconnected: re-read what you show
                # over REST (client.drawings.list(...)).
                print("missed events; re-read drawings over REST")
                continue
            if isinstance(event, DrawingEnvelope):
                drawing = event.data.drawing
                points = ", ".join(f"({p.time:.0f}, {p.price})" for p in drawing.points)
                print(
                    f"{event.type} {drawing.id} on {drawing.market} {drawing.timeframe} "
                    f"by {event.data.origin.source}: {points}"
                )
            elif isinstance(event, DrawingDeletedEnvelope):
                print(f"drawing.deleted {event.data.drawing_id} by {event.data.origin.source}")
            elif isinstance(event, DrawingsClearedEnvelope):
                data = event.data
                print(f"drawings.cleared {data.deleted_count} on {data.market} {data.timeframe}")
            seen += 1
            if args.count is not None and seen >= args.count:
                break


if __name__ == "__main__":
    main()
