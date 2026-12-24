from __future__ import annotations

import pytest

from tesseractpro import (
    estimated_liquidation_price,
    quantity_from_amount,
    required_margin,
    round_to_tick,
)
from tesseractpro.types import Market

from . import spec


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
    assert round_to_tick(price, _market(precision, None)) == rounded


@pytest.mark.parametrize(
    ("price", "precision", "tick_size", "rounded"),
    [
        (6843.37, 2, 0.25, 6843.25),
        (6843.38, 2, 0.25, 6843.5),
        # Halfway between two steps rounds up.
        (6843.375, 2, 0.25, 6843.5),
        (6843.5, 2, 0.25, 6843.5),
        (4512.34, 2, 0.1, 4512.3),
        # No float residue: 45124 * 0.1 is 4512.400000000001 in floats.
        (4512.35, 2, 0.1, 4512.4),
        (0.30000004, 8, 1e-7, 0.3),
        (1234, 0, 5, 1235),
    ],
)
def test_round_to_tick_of_a_market_with_its_own_price_step(
    price: float, precision: int, tick_size: float, rounded: float
) -> None:
    assert round_to_tick(price, _market(precision, tick_size)) == rounded


def test_round_to_tick_refuses_a_price_step_that_is_not_positive() -> None:
    with pytest.raises(ValueError, match="tick_size must be a positive number"):
        round_to_tick(1, _market(2, 0))


def _market(precision: int, tick_size: float | None) -> Market:
    payload = spec.fixtures("Market")[0]
    return Market.model_validate({**payload, "precision": precision, "tick_size": tick_size})
