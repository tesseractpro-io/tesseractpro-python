"""Draw a trend line (the built-in Ray tool) on a layout's chart, from the low of
the oldest to the low of the newest of the last 50 candles. Open apps showing
the chart draw it at once.

    TESSERACTPRO_API_KEY=tpro_… python examples/draw.py [--layout <id>] [--chart <id>]

The key needs the scopes layouts:read, market:read and drawings:write.
"""

from __future__ import annotations

import argparse

from tesseractpro import TesseractPro


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", help="layout id (default: the most recently changed)")
    parser.add_argument("--chart", help="chart id within the layout (default: the first)")
    parser.add_argument("--market", help="market, for a chart that follows the app's market")
    parser.add_argument("--tool", default="Ray", help="name of a two-point drawing tool")
    args = parser.parse_args()

    with TesseractPro() as client:
        layout_id = args.layout or client.layouts.list(limit=1).data[0].id
        layout = client.layouts.get(layout_id)
        chart = next(c for c in layout.charts if args.chart in (None, c.id))
        market = chart.market or args.market
        if market is None or chart.timeframe is None:
            parser.error(f"chart {chart.id} has no market or timeframe of its own; pass --market")

        tool = next(
            t for t in client.drawing_tools.list() if t.name == args.tool and t.point_count == 2
        )
        candles = client.markets.candles(market, timeframe=chart.timeframe, limit=50).data
        first, last = candles[0], candles[-1]

        drawing = client.drawings.create(
            layout.id,
            market=market,
            timeframe=chart.timeframe,
            tool_id=tool.id,
            points=[
                {"time": first.time, "price": first.low},
                {"time": last.time, "price": last.low},
            ],
        )
        print(f"drew {tool.name} {drawing.id} on {market} {chart.timeframe} (etag {drawing.etag})")


if __name__ == "__main__":
    main()
