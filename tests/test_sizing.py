from __future__ import annotations

import pytest

from tesseractpro import (
    estimated_liquidation_price,
    quantity_from_amount,
    required_margin,
    round_to_tick,
)


@pytest.mark.parametrize(
    ("amount", "price", "lot_size", "quantity"),
    [
        (1000, 101873.5, 0.00001, 0.00981),
        # 0.3 / 0.1 is 2.9999999999999996 in floats; it is 3 lots.
        (0.3, 1, 0.1, 0.3),
        (100, 3, 0.001, 33.333),
        (5000, 1.0842, 1000, 4000),
        # Less than one lot buys nothing.
        (1, 101873.5, 0.001, 0.0),
    ],
)
def test_quantity_from_amount_is_on_the_lot(
    amount: float, price: float, lot_size: float, quantity: float
) -> None:
    assert quantity_from_amount(amount, price, lot_size) == quantity


def test_quantity_from_amount_never_exceeds_the_amount() -> None:
    quantity = quantity_from_amount(999.99, 3.33, 0.01)
    assert quantity * 3.33 <= 999.99
    assert (quantity + 0.01) * 3.33 > 999.99


@pytest.mark.parametrize(
    ("amount", "price", "lot_size"),
    [(0, 10, 0.01), (100, 0, 0.01), (100, 10, 0), (-1, 10, 0.01), (100, float("nan"), 0.01)],
)
def test_quantity_from_amount_refuses_bad_input(
    amount: float, price: float, lot_size: float
) -> None:
    with pytest.raises(ValueError, match="must be a positive number"):
        quantity_from_amount(amount, price, lot_size)


def test_required_margin() -> None:
    assert required_margin(0.1, 101250, leverage=10) == 1012.5
    assert required_margin(0.05, 101000) == 5050


def test_estimated_liquidation_price_matches_the_contract_example() -> None:
    # The contract's example position: long 0.1 at 101250, 10x, liquidated at 96187.5.
    assert estimated_liquidation_price("long", 101250, 10) == 96187.5
    assert estimated_liquidation_price("short", 100000, 20) == 102500
    assert estimated_liquidation_price("long", 100000, 1) == 50000


@pytest.mark.parametrize(
    ("price", "precision", "rounded"),
    [
        (99836.03, 2, 99836.03),
        # Rounds as written, not as the float's binary approximation.
        (98817.295, 2, 98817.3),
        (1.084249, 4, 1.0842),
        (101873.5, 0, 101874),
    ],
)
def test_round_to_tick(price: float, precision: int, rounded: float) -> None:
    assert round_to_tick(price, precision) == rounded
