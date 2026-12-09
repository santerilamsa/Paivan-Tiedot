from datetime import timedelta

from fastapi import APIRouter, HTTPException, status

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import ForecastHourOut, HistoryDayOut, WeatherForecastOut, WeatherHistoryOut
from app.weather.anomaly import month_to_date
from app.weather.climate import NORMAL_PERIOD
from app.weather.repository import get_daily, get_forecast, get_normals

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


@router.get("/history", response_model=WeatherHistoryOut)
def history(
    session: SessionDep, settings: SettingsDep, tz: TimezoneDep, now: NowDep
) -> WeatherHistoryOut:
    """Daily mean temperatures of this month so far, each against its 1991–2020 normal."""
    normals = get_normals(session, settings.climate_station)
    if len(normals) != 12:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Climate normals not loaded yet")

    today = now.astimezone(tz).date()
    observations = get_daily(session, settings.climate_station, today.replace(day=1), today)
    result = month_to_date(observations, normals, today)
    return WeatherHistoryOut(
        station=settings.climate_station_name,
        normal_period=NORMAL_PERIOD,
        month=result.month_start,
        days_in_month=result.days_in_month,
        mean_c=result.mean_c,
        normal_c=result.normal_c,
        anomaly_c=result.anomaly_c,
        days=[
            HistoryDayOut(date=d.day, mean_c=d.mean_c, normal_c=d.normal_c, anomaly_c=d.anomaly_c)
            for d in result.days
        ],
    )
