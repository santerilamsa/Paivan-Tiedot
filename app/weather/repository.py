from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.weather.models import WeatherForecast
from app.weather.provider import ForecastPoint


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
        )
        for row in session.scalars(stmt.order_by(WeatherForecast.valid_at))
    ]
