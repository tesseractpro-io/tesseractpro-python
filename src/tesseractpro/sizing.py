"""Order sizing as the Trading panel does it.

Orders must be on the market's grid (`lot_size`, the tick `10^-precision`); the
API refuses off-grid values and never rounds them, so these helpers round before
an order is placed. They compute in decimal arithmetic, so float errors such as
`0.3 / 0.1 == 2.9999999999999996` never put a value off the grid.

    from tesseractpro import quantity_from_amount, round_to_tick

    market = client.markets.get("btcusdt")
    price = client.markets.quotes("btcusdt")[0].price
    quantity = quantity_from_amount(1000, price, market.lot_size)   # $1000 worth
    stop = round_to_tick(price * 0.98, market.precision)
"""

from __future__ import annotations

from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal
from typing import Literal

__all__ = [
    "estimated_liquidation_price",
    "quantity_from_amount",
    "required_margin",
    "round_to_tick",
]

Number = float | int | Decimal


def _positive(name: str, value: Number) -> Decimal:
    # str() keeps the shortest repr of a float (0.1, not 0.1000000000000000055…).
    decimal = value if isinstance(value, Decimal) else Decimal(str(value))
    if not decimal.is_finite() or decimal <= 0:
        raise ValueError(f"{name} must be a positive number, got {value}")
    return decimal


def quantity_from_amount(amount: Number, price: Number, lot_size: Number) -> float:
    """The quantity an amount of quote currency buys at `price`, rounded down to the
    market's `lot_size`: `floor(amount / price / lot_size) * lot_size`.

    0 when the amount buys less than one lot; compare the result with the
    market's `min_quantity` before placing.

        quantity_from_amount(1000, 101873.5, 0.00001)   # 0.00981
    """
    amount_d = _positive("amount", amount)
    price_d = _positive("price", price)
    lot = _positive("lot_size", lot_size)
    lots = (amount_d / price_d / lot).to_integral_value(rounding=ROUND_FLOOR)
    return float(lots * lot)


def round_to_tick(price: Number, precision: int) -> float:
    """A price on the market's tick (`10^-precision`, `Market.precision`), rounded to
    the nearest tick; a price halfway between two ticks rounds up."""
    price_d = _positive("price", price)
    if precision < 0:
        raise ValueError(f"precision must be a whole number of decimals, got {precision}")
    return float(price_d.quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP))


def required_margin(quantity: Number, price: Number, leverage: Number = 1) -> float:
    """The margin an order reserves from `available`: `quantity * price / leverage`."""
    return float(
        _positive("quantity", quantity)
        * _positive("price", price)
        / _positive("leverage", leverage)
    )


def estimated_liquidation_price(
    side: Literal["long", "short"], entry_price: Number, leverage: Number
) -> float:
    """The estimated liquidation price of a new position, where its effective margin
    falls to half its initial margin: a long at `entry * (1 - 0.5 / leverage)`, a
    short at `entry * (1 + 0.5 / leverage)`. An open position reports its own in
    `Position.liquidation_price`."""
    entry = _positive("entry_price", entry_price)
    offset = Decimal("0.5") / _positive("leverage", leverage)
    if side == "long":
        return float(entry * (1 - offset))
    if side == "short":
        return float(entry * (1 + offset))
    raise ValueError(f"side must be 'long' or 'short', got {side!r}")
