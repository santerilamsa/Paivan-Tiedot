from decimal import Decimal

from app.prices.levels import PriceLevel, price_levels

CHEAP, NORMAL, EXPENSIVE = PriceLevel.CHEAP, PriceLevel.NORMAL, PriceLevel.EXPENSIVE


def prices(*values: str) -> list[Decimal]:
    return [Decimal(v) for v in values]


def test_splits_the_day_into_thirds() -> None:
    levels = price_levels(prices("0.01", "0.02", "0.03", "0.04", "0.05", "0.06", "0.07"))

    assert levels == [CHEAP, CHEAP, CHEAP, NORMAL, EXPENSIVE, EXPENSIVE, EXPENSIVE]


def test_order_of_slots_does_not_matter() -> None:
    levels = price_levels(prices("0.30", "0.01", "0.15"))

    assert levels == [EXPENSIVE, CHEAP, NORMAL]


def test_flat_day_is_all_normal() -> None:
    assert price_levels(prices("0.050", "0.055", "0.059")) == [NORMAL] * 3


def test_negative_prices_are_cheap() -> None:
    levels = price_levels(prices("-0.02", "-0.01", "0.05", "0.10", "0.20", "0.30"))

    assert levels[:2] == [CHEAP, CHEAP]
    assert levels[-2:] == [EXPENSIVE, EXPENSIVE]


def test_two_prices_are_cheap_and_expensive() -> None:
    assert price_levels(prices("0.30", "0.01")) == [EXPENSIVE, CHEAP]


def test_empty_day() -> None:
    assert price_levels([]) == []
