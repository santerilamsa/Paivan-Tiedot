"""Is a trip at a given time a good idea? A few readable rules over the weather and the road."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.road.slipperiness import Level
from app.weather.provider import ForecastPoint


class Mode(StrEnum):
    CYCLING = "cycling"
    DRIVING = "driving"
    WALKING = "walking"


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


@dataclass(frozen=True, slots=True)
class Limits:
    """(caution, bad) limits. Rain is millimetres in the hour of the trip."""

    cold_c: tuple[Decimal, Decimal]
    wind_ms: tuple[Decimal, Decimal]
    rain_mm: tuple[Decimal, Decimal]


def _limits(cold: tuple[str, str], wind: tuple[str, str], rain: tuple[str, str]) -> Limits:
    return Limits(*((Decimal(a), Decimal(b)) for a, b in (cold, wind, rain)))


# A car shelters from most weather: only hard frost, storm wind and rain or snow thick
# enough to cut visibility matter. Someone on foot copes with more than a cyclist.
LIMITS = {
    Mode.CYCLING: _limits(cold=("-10", "-20"), wind=("6", "10"), rain=("0.3", "2")),
    Mode.DRIVING: _limits(cold=("-20", "-30"), wind=("14", "20"), rain=("2", "5")),
    Mode.WALKING: _limits(cold=("-15", "-25"), wind=("8", "14"), rain=("0.5", "3")),
}


def advise(mode: Mode, weather: ForecastPoint, road: Level | None) -> Advice:
    limits = LIMITS[mode]
    reasons: list[Reason] = []

    def add(concern: Concern, level: Level) -> None:
        if level > Level.NORMAL:
            reasons.append(Reason(concern, level))

    if road is not None:
        add(Concern.SLIPPERY, road)
    if weather.temperature_c is not None:
        caution, bad = limits.cold_c
        add(Concern.COLD, _grade(-weather.temperature_c, (-caution, -bad)))
    if weather.wind_speed_ms is not None:
        add(Concern.WIND, _grade(weather.wind_speed_ms, limits.wind_ms))
    if weather.precipitation_mm is not None:
        add(Concern.RAIN, _grade(weather.precipitation_mm, limits.rain_mm))

    reasons.sort(key=lambda r: r.level, reverse=True)
    return Advice(level=max((r.level for r in reasons), default=Level.NORMAL), reasons=reasons)


def _grade(value: Decimal, limits: tuple[Decimal, Decimal]) -> Level:
    caution, bad = limits
    if value >= bad:
        return Level.SLIPPERY
    return Level.CAUTION if value >= caution else Level.NORMAL
