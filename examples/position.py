"""Open a paper long position with a market order, protect it with a stop loss 2%
below and a take profit 4% above its entry, then close it.

    TESSERACTPRO_API_KEY=tpro_… python examples/position.py btcusdt [--account <id>] [--amount 1000]

Without `--account` the newest paper trading account is used. Market orders need
an open market. Paper trading only: play money at live prices, nothing reaches
a broker. The key needs the scopes market:read and trading:write.
"""

from __future__ import annotations

import argparse
import time

from tesseractpro import NotFoundError, TesseractPro, quantity_from_amount, round_to_tick
from tesseractpro.types import Fill, Position


def wait_for_position(client: TesseractPro, account_id: str, market: str) -> Position:
    """A market order fills at the next live price, usually within a second."""
    for _ in range(20):
        try:
            return client.trading.positions.get(account_id, market)
        except NotFoundError:
            time.sleep(0.5)
    raise SystemExit("the market order did not fill within 10 seconds")


def wait_for_fill(client: TesseractPro, account_id: str, order_id: str) -> Fill:
    for _ in range(20):
        for fill in client.trading.fills.list(account_id, limit=5).data:
            if str(fill.order_id) == order_id:
                return fill
        time.sleep(0.5)
    raise SystemExit("the closing order did not fill within 10 seconds")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("market", nargs="?", default="btcusdt")
    parser.add_argument("--account", help="paper trading account id (default: the newest)")
    parser.add_argument("--amount", type=float, default=1000, help="position size in dollars")
    parser.add_argument("--leverage", type=int, default=1, help="1, 2, 3, 5, 10, 20, 50, 75, 100")
    args = parser.parse_args()

    with TesseractPro() as client:
        accounts = client.trading.accounts.list()
        account_id = args.account or (str(accounts[0].id) if accounts else None)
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

        (order,) = client.trading.orders.place(
            account_id,
            market=market.id,
            side="buy",
            type="market",
            quantity=quantity,
            leverage=args.leverage,
        )
        print(f"placed market buy {order.quantity} {market.id}")
        position = wait_for_position(client, account_id, market.id)
        print(f"{position.side} {position.quantity} {market.id} at {position.entry_price}")

        # Both prices must be on the market's tick.
        position = client.trading.positions.update(
            account_id,
            market.id,
            stop_loss_price=round_to_tick(position.entry_price * 0.98, market.precision),
            take_profit_price=round_to_tick(position.entry_price * 1.04, market.precision),
        )
        stop_loss, take_profit = position.stop_loss, position.take_profit
        if stop_loss is None or take_profit is None:
            raise SystemExit("the stop loss or take profit was not set")
        print(f"stop loss {stop_loss.price}, take profit {take_profit.price}")

        closing = client.trading.positions.close(account_id, market.id)
        print(f"closing with {closing.side} {closing.type} {closing.quantity}")
        fill = wait_for_fill(client, account_id, str(closing.id))
        print(f"closed at {fill.price}, realized {fill.realized_pnl}")


if __name__ == "__main__":
    main()
