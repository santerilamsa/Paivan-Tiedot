from fastapi import APIRouter, HTTPException, status

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import (
    RoadConditionsOut,
    RoadFindingOut,
    RoadForecastOut,
    RoadObservationOut,
)
from app.road.repository import get_road_forecast, latest_observation
from app.road.slipperiness import assess, forecast_level

router = APIRouter(prefix="/road", tags=["road"])


@router.get("/conditions", response_model=RoadConditionsOut)
def conditions(
    session: SessionDep, settings: SettingsDep, tz: TimezoneDep, now: NowDep
) -> RoadConditionsOut:
    """Slipperiness now and over the next hours, from one road weather station and the
    road condition forecast for the section it sits on."""
    observation = latest_observation(session, settings.road_station)
    forecasts = get_road_forecast(session, settings.road_section, now)
    if observation is None and not forecasts:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Road weather not loaded yet")

    result = assess(observation, forecasts, now)
    return RoadConditionsOut(
        station=settings.road_station_name,
        section=settings.road_section_name,
        level=result.level,
        findings=[
            RoadFindingOut(
                reason=f.reason, level=f.level, at=None if f.at is None else f.at.astimezone(tz)
            )
            for f in result.findings
        ],
        observation=None
        if observation is None
        else RoadObservationOut(
            measured_at=observation.measured_at.astimezone(tz),
            air_c=observation.air_c,
            road_c=observation.road_c,
            friction=observation.friction,
            surface=observation.surface,
            current=result.observation_current,
        ),
        forecast=[
            RoadForecastOut(
                time=f.time.astimezone(tz),
                level=forecast_level(f),
                road_c=f.road_c,
                air_c=f.air_c,
                road_surface=f.road_surface,
            )
            for f in forecasts
        ],
    )
