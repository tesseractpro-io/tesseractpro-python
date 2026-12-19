"""Place a paper buy limit order 2% below the market, move it to 3% below, then
cancel it. The open app shows each step at once.

    TESSERACTPRO_API_KEY=tpro_… python examples/orders.py btcusdt [--account <id>] [--amount 1000]

`--amount` is the order's size in the quote currency; the quantity is rounded
down to the market's lot size. Without `--account` the newest paper trading
account is used. Paper trading only: play money at live prices, nothing
reaches a broker. The key needs the scopes market:read and trading:write.
"""

from __future__ import annotations

import argparse

from tesseractpro import OrderRejectedError, TesseractPro, quantity_from_amount, round_to_tick


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("market", nargs="?", default="btcusdt")
    parser.add_argument("--account", help="paper trading account id (default: the newest)")
    parser.add_argument("--amount", type=float, default=1000, help="order size in dollars")
    args = parser.parse_args()

    with TesseractPro() as client:
        accounts = client.trading.accounts.list()
        account_id = args.account or (accounts[0].id if accounts else None)
        if account_id is None:
            raise SystemExit(
                "no paper trading account: create one in the app or with "
                "client.trading.accounts.create"
            )

        market = client.markets.get(args.market)
        if market.lot_size is None or market.min_quantity is None:
            raise SystemExit(f"{market.id} cannot be traded")
        price = client.markets.quotes(market.id)[0].price
        if price is None:
            raise SystemExit(f"{market.id} has no price")
        quantity = quantity_from_amount(args.amount, price, market.lot_size)
        if quantity < market.min_quantity:
            raise SystemExit(
                f"{args.amount} buys {quantity}, less than the minimum of {market.min_quantity}"
            )

        try:
            (order,) = client.trading.orders.place(
                account_id,
                market=market.id,
                side="buy",
                type="limit",
                quantity=quantity,
                price=round_to_tick(price * 0.98, market.precision),
            )
            print(
                f"placed {order.side} {order.type} {order.quantity} {order.market} at {order.price}"
            )

            moved = client.trading.orders.modify(
                account_id, order.id, price=round_to_tick(price * 0.97, market.precision)
            )
            print(f"moved to {moved.price}")

            for cancelled in client.trading.orders.cancel(account_id, order.id):
                print(f"{cancelled.status} {cancelled.id}")
        except OrderRejectedError as error:
            # The reason says why: insufficient-margin, limit-would-fill, …
            raise SystemExit(f"rejected: {error.reason}") from error


if __name__ == "__main__":
    main()
