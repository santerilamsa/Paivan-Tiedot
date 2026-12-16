from datetime import datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query
from sqlalchemy.orm import Session

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import TripOut, TripReasonOut, TripsOut
from app.config import Settings
from app.road.repository import get_road_forecast, latest_observation
from app.road.slipperiness import STALE_AFTER, Level, forecast_level, observation_findings
from app.travel.advice import Mode, advise
from app.weather.repository import get_forecast

router = APIRouter(tags=["travel"])

# A trip this close is also judged by what the road station measures now.
_SOON = timedelta(hours=1)
# Road forecasts are a few hours apart; one further than this says nothing about the trip.
_ROAD_REACH = timedelta(hours=2)


_Morning = Annotated[time, Query(description="Local time of the way there.")]
_Evening = Annotated[time, Query(description="Local time of the way back.")]


def _add_route(mode: Mode, verb: str) -> None:
    def trips(
        session: SessionDep,
        settings: SettingsDep,
        tz: TimezoneDep,
        now: NowDep,
        morning: _Morning = time(8),
        evening: _Evening = time(16),
    ) -> TripsOut:
        return TripsOut(
            trips=[
                _trip(session, settings, tz, now, mode, name, _next(clock, now, tz))
                for name, clock in (("morning", morning), ("evening", evening))
            ]
        )

    router.add_api_route(
        f"/{mode}",
        trips,
        name=mode,
        description=f"Whether to {verb} at the next occurrence of each of the two times.",
    )


_add_route(Mode.CYCLING, "cycle")
_add_route(Mode.DRIVING, "drive")
_add_route(Mode.WALKING, "walk")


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
    mode: Mode,
    name: str,
    at: datetime,
) -> TripOut:
    hour = timedelta(hours=1)
    hours = get_forecast(
        session, settings.weather_place, at - hour + timedelta(seconds=1), at + timedelta(seconds=1)
    )
    if not hours:
        return TripOut(name=name, at=at, level=None, reasons=[], road_known=False)

    weather = hours[-1]
    road = _road_level(session, settings, now, at)
    advice = advise(mode, weather, road)
    return TripOut(
        name=name,
        at=at,
        level=advice.level,
        reasons=[TripReasonOut(concern=r.concern, level=r.level) for r in advice.reasons],
        road_known=road is not None,
        temperature_c=weather.temperature_c,
        wind_speed_ms=weather.wind_speed_ms,
        precipitation_mm=weather.precipitation_mm,
        precipitation_type=weather.precipitation_type,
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
