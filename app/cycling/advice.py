"""Is it worth cycling at a given time? A few readable rules over the weather and the road."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.road.slipperiness import Level
from app.weather.provider import ForecastPoint


class Concern(StrEnum):
    SLIPPERY = "slippery"
    COLD = "cold"
    WIND = "wind"
    RAIN = "rain"


@dataclass(frozen=True, slots=True)
class Reason:
    concern: Concern
    level: Level


@dataclass(frozen=True, slots=True)
class Advice:
    level: Level
    reasons: list[Reason]
    """Worst first."""


# (caution, bad) limits. Rain is millimetres in the hour of the trip.
COLD_C = (Decimal("-10"), Decimal("-20"))
WIND_MS = (Decimal("6"), Decimal("10"))
RAIN_MM = (Decimal("0.3"), Decimal("2"))


def advise(weather: ForecastPoint, road: Level | None) -> Advice:
    reasons: list[Reason] = []

    def add(concern: Concern, level: Level) -> None:
        if level > Level.NORMAL:
            reasons.append(Reason(concern, level))

    if road is not None:
        add(Concern.SLIPPERY, road)
    if weather.temperature_c is not None:
        add(Concern.COLD, _grade(-weather.temperature_c, (-COLD_C[0], -COLD_C[1])))
    if weather.wind_speed_ms is not None:
        add(Concern.WIND, _grade(weather.wind_speed_ms, WIND_MS))
    if weather.precipitation_mm is not None:
        add(Concern.RAIN, _grade(weather.precipitation_mm, RAIN_MM))

    reasons.sort(key=lambda r: r.level, reverse=True)
    return Advice(level=max((r.level for r in reasons), default=Level.NORMAL), reasons=reasons)


def _grade(value: Decimal, limits: tuple[Decimal, Decimal]) -> Level:
    caution, bad = limits
    if value >= bad:
        return Level.SLIPPERY
    return Level.CAUTION if value >= caution else Level.NORMAL
