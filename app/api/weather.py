from datetime import date, datetime, timedelta

from fastapi import APIRouter, HTTPException, status

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import (
    ClothingOut,
    ForecastHourOut,
    HistoryDayOut,
    WeatherForecastOut,
    WeatherHistoryOut,
)
from app.weather.anomaly import month_to_date
from app.weather.climate import NORMAL_PERIOD
from app.weather.clothing import DAY_END, DAY_START, recommend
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
                feels_like_c=h.feels_like_c,
                precipitation_type=h.precipitation_type,
            )
            for h in hours
        ],
    )


@router.get("/clothing", response_model=ClothingOut)
def clothing(
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    day: date | None = None,
) -> ClothingOut:
    """What to wear on `day`, from the forecast for its daytime hours that are still ahead.
    Without `day`: today, or tomorrow once today's daytime is over."""
    local = now.astimezone(tz)
    if day is None:
        day = local.date() + timedelta(days=1 if local.time() >= DAY_END else 0)
    start = datetime.combine(day, DAY_START, tzinfo=tz)
    # The running hour is still ahead of whoever is getting dressed.
    start = max(start, local.replace(minute=0, second=0, microsecond=0))
    end = datetime.combine(day, DAY_END, tzinfo=tz)
    advice = recommend(get_forecast(session, settings.weather_place, start, end))
    if advice is None:
        return ClothingOut(
            date=day, outfit=None, extras=[], feels_like_min_c=None, feels_like_max_c=None
        )
    return ClothingOut(
        date=day,
        outfit=advice.outfit,
        extras=advice.extras,
        feels_like_min_c=advice.feels_like_min_c,
        feels_like_max_c=advice.feels_like_max_c,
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
