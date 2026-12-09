"""Is it slippery in Oulu now or within the next hours?

The rules are deliberately few and readable. Road stations sit on main roads, which are
salted and ploughed first, so any doubt leans towards a warning: pavements and cycle
paths are worse than the road next to them.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import IntEnum, StrEnum

from app.road.provider import RoadCondition, RoadForecast, RoadObservation, StationWarning, Surface


class Level(IntEnum):
    NORMAL = 0
    CAUTION = 1
    SLIPPERY = 2


class Reason(StrEnum):
    ICE = "ice"
    SNOW = "snow"
    SLUSH = "slush"
    FROST = "frost"
    VERY_LOW_FRICTION = "very_low_friction"
    LOW_FRICTION = "low_friction"
    WET_NEAR_FREEZING = "wet_near_freezing"
    FROST_FORMING = "frost_forming"
    STATION_WARNING = "station_warning"
    FORECAST_POOR = "forecast_poor"
    FORECAST_VERY_POOR = "forecast_very_poor"
    FORECAST_SLIPPERY = "forecast_slippery"


@dataclass(frozen=True, slots=True)
class Finding:
    reason: Reason
    level: Level
    at: datetime | None
    """When a forecast expects it; None for what the station measures now."""


@dataclass(frozen=True, slots=True)
class Assessment:
    level: Level
    findings: list[Finding]
    observation_current: bool


# An observation older than this no longer says anything about now.
STALE_AFTER = timedelta(hours=1)
# How far ahead forecasts raise today's level.
LOOKAHEAD = timedelta(hours=6)

SLIPPERY_FRICTION = Decimal("0.4")
CAUTION_FRICTION = Decimal("0.6")
NEAR_FREEZING = (Decimal("-3"), Decimal("1"))

_SURFACE_FINDINGS = {
    Surface.ICE: (Reason.ICE, Level.SLIPPERY),
    Surface.SNOW: (Reason.SNOW, Level.CAUTION),
    Surface.SLUSH: (Reason.SLUSH, Level.CAUTION),
    Surface.FROST: (Reason.FROST, Level.CAUTION),
}
_UNSALTED_WET = {Surface.MOIST, Surface.WET}


def observation_findings(observation: RoadObservation) -> list[Finding]:
    found: list[tuple[Reason, Level]] = []

    if observation.surface in _SURFACE_FINDINGS:
        found.append(_SURFACE_FINDINGS[observation.surface])

    friction = observation.friction
    if friction is not None and friction < SLIPPERY_FRICTION:
        found.append((Reason.VERY_LOW_FRICTION, Level.SLIPPERY))
    elif friction is not None and friction < CAUTION_FRICTION:
        found.append((Reason.LOW_FRICTION, Level.CAUTION))

    road = observation.road_c
    low, high = NEAR_FREEZING
    if road is not None and low <= road <= high and observation.surface in _UNSALTED_WET:
        found.append((Reason.WET_NEAR_FREEZING, Level.CAUTION))

    margin = observation.frost_margin_c
    if road is not None and road <= 0 and margin is not None and margin < 0:
        found.append((Reason.FROST_FORMING, Level.CAUTION))

    if observation.warning == StationWarning.ALARM:
        found.append((Reason.STATION_WARNING, Level.SLIPPERY))
    elif observation.warning in {StationWarning.CAUTION, StationWarning.FROST}:
        found.append((Reason.STATION_WARNING, Level.CAUTION))

    return [Finding(reason, level, None) for reason, level in found]


def forecast_level(forecast: RoadForecast) -> Level:
    if forecast.condition == RoadCondition.EXTREMELY_POOR:
        return Level.SLIPPERY
    if forecast.condition == RoadCondition.POOR or forecast.slippery:
        return Level.CAUTION
    return Level.NORMAL


def forecast_findings(forecasts: Sequence[RoadForecast], now: datetime) -> list[Finding]:
    """The first time each kind of trouble is expected within the lookahead."""
    findings: dict[Reason, Finding] = {}
    for forecast in sorted(forecasts, key=lambda f: f.time):
        if not now <= forecast.time <= now + LOOKAHEAD:
            continue
        if forecast.condition == RoadCondition.EXTREMELY_POOR:
            reason, level = Reason.FORECAST_VERY_POOR, Level.SLIPPERY
        elif forecast.condition == RoadCondition.POOR:
            reason, level = Reason.FORECAST_POOR, Level.CAUTION
        elif forecast.slippery:
            reason, level = Reason.FORECAST_SLIPPERY, Level.CAUTION
        else:
            continue
        findings.setdefault(reason, Finding(reason, level, forecast.time))
    return list(findings.values())


def assess(
    observation: RoadObservation | None, forecasts: Sequence[RoadForecast], now: datetime
) -> Assessment:
    current = observation is not None and now - observation.measured_at <= STALE_AFTER
    findings = observation_findings(observation) if current and observation else []
    findings += forecast_findings(forecasts, now)
    level = max((f.level for f in findings), default=Level.NORMAL)
    return Assessment(level=level, findings=findings, observation_current=current)
