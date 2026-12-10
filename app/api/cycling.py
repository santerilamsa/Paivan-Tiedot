from datetime import datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query
from sqlalchemy.orm import Session

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import CyclingOut, CyclingReasonOut, CyclingTripOut
from app.config import Settings
from app.cycling.advice import advise
from app.road.repository import get_road_forecast, latest_observation
from app.road.slipperiness import STALE_AFTER, Level, forecast_level, observation_findings
from app.weather.repository import get_forecast

router = APIRouter(prefix="/cycling", tags=["cycling"])

# A trip this close is also judged by what the road station measures now.
_SOON = timedelta(hours=1)
# Road forecasts are a few hours apart; one further than this says nothing about the trip.
_ROAD_REACH = timedelta(hours=2)


@router.get("", response_model=CyclingOut)
def cycling(
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    morning: Annotated[time, Query(description="Local time of the way there.")] = time(8),
    evening: Annotated[time, Query(description="Local time of the way back.")] = time(16),
) -> CyclingOut:
    """Whether to cycle at the next occurrence of each of the two times."""
    return CyclingOut(
        trips=[
            _trip(session, settings, tz, now, name, _next(clock, now, tz))
            for name, clock in (("morning", morning), ("evening", evening))
        ]
    )


def _next(clock: time, now: datetime, tz: ZoneInfo) -> datetime:
    today = now.astimezone(tz).date()
    at = datetime.combine(today, clock.replace(tzinfo=None), tzinfo=tz)
    if at < now:
        at = datetime.combine(today + timedelta(days=1), clock.replace(tzinfo=None), tzinfo=tz)
    return at


def _trip(
    session: Session,
    settings: Settings,
    tz: ZoneInfo,
    now: datetime,
    name: str,
    at: datetime,
) -> CyclingTripOut:
    hour = timedelta(hours=1)
    hours = get_forecast(
        session, settings.weather_place, at - hour + timedelta(seconds=1), at + timedelta(seconds=1)
    )
    if not hours:
        return CyclingTripOut(name=name, at=at, level=None, reasons=[], road_known=False)

    weather = hours[-1]
    road = _road_level(session, settings, now, at)
    advice = advise(weather, road)
    return CyclingTripOut(
        name=name,
        at=at,
        level=advice.level,
        reasons=[CyclingReasonOut(concern=r.concern, level=r.level) for r in advice.reasons],
        road_known=road is not None,
        temperature_c=weather.temperature_c,
        wind_speed_ms=weather.wind_speed_ms,
        precipitation_mm=weather.precipitation_mm,
    )


def _road_level(session: Session, settings: Settings, now: datetime, at: datetime) -> Level | None:
    levels: list[Level] = []
    forecasts = get_road_forecast(session, settings.road_section, at - _ROAD_REACH)
    nearest = min(forecasts, key=lambda f: abs(f.time - at), default=None)
    if nearest is not None and abs(nearest.time - at) <= _ROAD_REACH:
        levels.append(forecast_level(nearest))

    if at - now <= _SOON:
        observation = latest_observation(session, settings.road_station)
        if observation is not None and now - observation.measured_at <= STALE_AFTER:
            found = observation_findings(observation)
            levels.append(max((f.level for f in found), default=Level.NORMAL))

    return max(levels, default=None)
