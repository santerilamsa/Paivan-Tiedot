from collections.abc import Sequence
from decimal import Decimal
from enum import StrEnum
from statistics import quantiles

# Below this spread (EUR/kWh) a day is flat and no slot stands out.
MIN_SPREAD = Decimal("0.01")


class PriceLevel(StrEnum):
    CHEAP = "cheap"
    NORMAL = "normal"
    EXPENSIVE = "expensive"


def price_levels(prices: Sequence[Decimal]) -> list[PriceLevel]:
    """Classify each price against the others: the cheapest third, the middle, the dearest third.

    Levels are relative because a "cheap" price in December is expensive in June. A flat
    day, where all prices are within MIN_SPREAD, is all NORMAL.
    """
    if not prices:
        return []
    if max(prices) - min(prices) < MIN_SPREAD:
        return [PriceLevel.NORMAL] * len(prices)
    if len(prices) < 3:
        low, high = min(prices), max(prices)
    else:
        low, high = quantiles(prices, n=3, method="inclusive")
    return [_level(p, low, high) for p in prices]


def _level(price: Decimal, low: Decimal, high: Decimal) -> PriceLevel:
    if price <= low:
        return PriceLevel.CHEAP
    if price >= high:
        return PriceLevel.EXPENSIVE
    return PriceLevel.NORMAL
