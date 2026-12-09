from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.road.models import RoadForecastRow, RoadObservationRow
from app.road.provider import RoadCondition, RoadForecast, RoadObservation, StationWarning, Surface


def save_observation(session: Session, station: int, observation: RoadObservation) -> None:
    """Store a reading once; fetching again before the station updates changes nothing."""
    stmt = insert(RoadObservationRow).values(
        station=station,
        measured_at=observation.measured_at,
        air_c=observation.air_c,
        road_c=observation.road_c,
        frost_margin_c=observation.frost_margin_c,
        friction=observation.friction,
        surface=observation.surface,
        warning=observation.warning,
    )
    session.execute(stmt.on_conflict_do_nothing())


def latest_observation(session: Session, station: int) -> RoadObservation | None:
    row = session.scalars(
        select(RoadObservationRow)
        .where(RoadObservationRow.station == station)
        .order_by(RoadObservationRow.measured_at.desc())
        .limit(1)
    ).first()
    if row is None:
        return None
    return RoadObservation(
        measured_at=row.measured_at,
        air_c=row.air_c,
        road_c=row.road_c,
        frost_margin_c=row.frost_margin_c,
        friction=row.friction,
        surface=None if row.surface is None else Surface(row.surface),
        warning=None if row.warning is None else StationWarning(row.warning),
    )


def upsert_road_forecast(session: Session, section: str, forecasts: Sequence[RoadForecast]) -> int:
    if not forecasts:
        return 0
    stmt = insert(RoadForecastRow).values(
        [
            {
                "section": section,
                "valid_at": f.time,
                "condition": f.condition,
                "road_c": f.road_c,
                "air_c": f.air_c,
                "road_surface": f.road_surface,
                "slippery": f.slippery,
            }
            for f in forecasts
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[RoadForecastRow.section, RoadForecastRow.valid_at],
        set_={
            "condition": stmt.excluded.condition,
            "road_c": stmt.excluded.road_c,
            "air_c": stmt.excluded.air_c,
            "road_surface": stmt.excluded.road_surface,
            "slippery": stmt.excluded.slippery,
            "fetched_at": func.now(),
        },
    )
    session.execute(stmt)
    return len(forecasts)


def get_road_forecast(session: Session, section: str, start: datetime) -> list[RoadForecast]:
    stmt = (
        select(RoadForecastRow)
        .where(RoadForecastRow.section == section, RoadForecastRow.valid_at >= start)
        .order_by(RoadForecastRow.valid_at)
    )
    return [
        RoadForecast(
            time=row.valid_at,
            condition=RoadCondition(row.condition),
            road_c=row.road_c,
            air_c=row.air_c,
            road_surface=row.road_surface,
            slippery=row.slippery,
        )
        for row in session.scalars(stmt)
    ]
