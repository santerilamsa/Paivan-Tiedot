"""What to wear outdoors: the coldest moment picks the outfit, wind and rain add to it."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import time
from decimal import Decimal
from enum import StrEnum

from app.weather.provider import ForecastPoint, PrecipitationType

# The hours people are out and about; a cold night says nothing about the day's clothes.
DAY_START = time(7)
DAY_END = time(21)


class Outfit(StrEnum):
    """From the warmest weather to the coldest."""

    SUMMER = "summer"
    LIGHT = "light"
    MIDSEASON = "midseason"
    WINTER = "winter"
    WARM_WINTER = "warm_winter"
    ARCTIC = "arctic"


class Extra(StrEnum):
    WINDPROOF = "windproof"
    RAINWEAR = "rainwear"
    WATERPROOF_SHOES = "waterproof_shoes"
    GRIP = "grip"
    """Shoes that hold on ice."""


# The lowest feels-like temperature, °C, at which each outfit is still enough.
_OUTFITS = (
    (Decimal(18), Outfit.SUMMER),
    (Decimal(12), Outfit.LIGHT),
    (Decimal(3), Outfit.MIDSEASON),
    (Decimal(-7), Outfit.WINTER),
    (Decimal(-18), Outfit.WARM_WINTER),
)

# Wind matters from here on, when it is also cool enough to be felt.
_WINDY_MS = Decimal(7)
_WIND_FELT_BELOW_C = Decimal(12)
# Totals over the day in millimetres of water; less than this is hardly noticed.
_RAINWEAR_MM = Decimal("0.5")
_WET_GROUND_MM = Decimal("0.3")
_FREEZING_MM = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class Clothing:
    outfit: Outfit
    extras: list[Extra]
    feels_like_min_c: Decimal
    feels_like_max_c: Decimal


def recommend(hours: Sequence[ForecastPoint]) -> Clothing | None:
    """None without a single temperature."""
    felt = []
    for hour in hours:
        value = hour.temperature_c if hour.feels_like_c is None else hour.feels_like_c
        if value is not None:
            felt.append(value)
    if not felt:
        return None

    coldest = min(felt)
    outfit = next((outfit for limit, outfit in _OUTFITS if coldest >= limit), Outfit.ARCTIC)

    fallen = {kind: Decimal(0) for kind in PrecipitationType}
    for hour in hours:
        if hour.precipitation_mm and hour.precipitation_type:
            fallen[hour.precipitation_type] += hour.precipitation_mm
    liquid = fallen[PrecipitationType.RAIN] + fallen[PrecipitationType.FREEZING]
    sleet = fallen[PrecipitationType.SLEET]
    wind = max((h.wind_speed_ms for h in hours if h.wind_speed_ms is not None), default=0)

    extras = []
    if wind >= _WINDY_MS and coldest < _WIND_FELT_BELOW_C:
        extras.append(Extra.WINDPROOF)
    if liquid + sleet >= _RAINWEAR_MM:
        extras.append(Extra.RAINWEAR)
    if liquid + sleet >= _WET_GROUND_MM:
        extras.append(Extra.WATERPROOF_SHOES)
    if fallen[PrecipitationType.FREEZING] >= _FREEZING_MM:
        extras.append(Extra.GRIP)
    return Clothing(outfit, extras, coldest, max(felt))
