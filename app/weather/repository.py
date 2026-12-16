from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.weather.climate import DailyObservation
from app.weather.models import ClimateNormal, WeatherDaily, WeatherForecast
from app.weather.provider import ForecastPoint, PrecipitationType


def upsert_forecast(session: Session, place: str, points: Sequence[ForecastPoint]) -> int:
    """Insert or replace forecast hours. A newer forecast overwrites an older one."""
    if not points:
        return 0

    stmt = insert(WeatherForecast).values(
        [
            {
                "place": place,
                "valid_at": point.time,
                "temperature_c": point.temperature_c,
                "wind_speed_ms": point.wind_speed_ms,
                "precipitation_mm": point.precipitation_mm,
                "feels_like_c": point.feels_like_c,
                "precipitation_type": point.precipitation_type,
            }
            for point in points
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[WeatherForecast.place, WeatherForecast.valid_at],
        set_={
            "temperature_c": stmt.excluded.temperature_c,
            "wind_speed_ms": stmt.excluded.wind_speed_ms,
            "precipitation_mm": stmt.excluded.precipitation_mm,
            "feels_like_c": stmt.excluded.feels_like_c,
            "precipitation_type": stmt.excluded.precipitation_type,
            "fetched_at": func.now(),
        },
    )
    session.execute(stmt)
    return len(points)


def get_forecast(
    session: Session, place: str, start: datetime, end: datetime | None = None
) -> list[ForecastPoint]:
    """Forecast hours for `place` in [start, end), oldest first. `end=None` means no limit."""
    stmt = select(WeatherForecast).where(
        WeatherForecast.place == place, WeatherForecast.valid_at >= start
    )
    if end is not None:
        stmt = stmt.where(WeatherForecast.valid_at < end)
    return [
        ForecastPoint(
            time=row.valid_at,
            temperature_c=row.temperature_c,
            wind_speed_ms=row.wind_speed_ms,
            precipitation_mm=row.precipitation_mm,
            feels_like_c=row.feels_like_c,
            precipitation_type=None
            if row.precipitation_type is None
            else PrecipitationType(row.precipitation_type),
        )
        for row in session.scalars(stmt.order_by(WeatherForecast.valid_at))
    ]


def upsert_daily(session: Session, station: int, days: Sequence[DailyObservation]) -> int:
    """Insert or replace daily observations; FMI may revise a recent day."""
    if not days:
        return 0

    stmt = insert(WeatherDaily).values(
        [
            {
                "station": station,
                "day": d.day,
                "mean_c": d.mean_c,
                "min_c": d.min_c,
                "max_c": d.max_c,
                "precipitation_mm": d.precipitation_mm,
                "snow_depth_cm": d.snow_depth_cm,
            }
            for d in days
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[WeatherDaily.station, WeatherDaily.day],
        set_={
            "mean_c": stmt.excluded.mean_c,
            "min_c": stmt.excluded.min_c,
            "max_c": stmt.excluded.max_c,
            "precipitation_mm": stmt.excluded.precipitation_mm,
            "snow_depth_cm": stmt.excluded.snow_depth_cm,
            "fetched_at": func.now(),
        },
    )
    session.execute(stmt)
    return len(days)


def get_daily(session: Session, station: int, start: date, end: date) -> list[DailyObservation]:
    """Observations for days in [start, end), oldest first."""
    stmt = (
        select(WeatherDaily)
        .where(WeatherDaily.station == station, WeatherDaily.day >= start, WeatherDaily.day < end)
        .order_by(WeatherDaily.day)
    )
    return [
        DailyObservation(
            day=row.day,
            mean_c=row.mean_c,
            min_c=row.min_c,
            max_c=row.max_c,
            precipitation_mm=row.precipitation_mm,
            snow_depth_cm=row.snow_depth_cm,
        )
        for row in session.scalars(stmt)
    ]


def upsert_normals(session: Session, station: int, normals: Mapping[int, Decimal]) -> None:
    stmt = insert(ClimateNormal).values(
        [{"station": station, "month": month, "mean_c": mean} for month, mean in normals.items()]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[ClimateNormal.station, ClimateNormal.month],
        set_={"mean_c": stmt.excluded.mean_c, "fetched_at": func.now()},
    )
    session.execute(stmt)


def get_normals(session: Session, station: int) -> dict[int, Decimal]:
    stmt = select(ClimateNormal).where(ClimateNormal.station == station)
    return {row.month: row.mean_c for row in session.scalars(stmt)}
