from datetime import timedelta

from fastapi import APIRouter

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import ForecastHourOut, WeatherForecastOut
from app.weather.repository import get_forecast

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get("/forecast", response_model=WeatherForecastOut)
def forecast(
    session: SessionDep, settings: SettingsDep, tz: TimezoneDep, now: NowDep
) -> WeatherForecastOut:
    """The hourly forecast from the running hour onwards, usually about three days."""
    hours = get_forecast(session, settings.weather_place, now - timedelta(hours=1))
    return WeatherForecastOut(
        place=settings.weather_place,
        hours=[
            ForecastHourOut(
                time=h.time.astimezone(tz),
                temperature_c=h.temperature_c,
                wind_speed_ms=h.wind_speed_ms,
                precipitation_mm=h.precipitation_mm,
            )
            for h in hours
        ],
    )
