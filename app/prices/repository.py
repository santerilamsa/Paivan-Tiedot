from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.prices.models import PriceSlot
from app.prices.provider import PricePoint


def upsert_price_slots(session: Session, area: str, points: Sequence[PricePoint]) -> int:
    """Insert or update price slots. Safe to call repeatedly with the same data."""
    if not points:
        return 0

    stmt = insert(PriceSlot).values(
        [
            {
                "area": area,
                "start_ts": point.start,
                "duration_minutes": point.duration_minutes,
                "price_no_tax": point.price_no_tax,
                "price_with_tax": point.price_with_tax,
            }
            for point in points
        ]
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[PriceSlot.area, PriceSlot.start_ts],
        set_={
            "duration_minutes": stmt.excluded.duration_minutes,
            "price_no_tax": stmt.excluded.price_no_tax,
            "price_with_tax": stmt.excluded.price_with_tax,
            "fetched_at": func.now(),
        },
    )
    session.execute(stmt)
    return len(points)


def get_price_points(
    session: Session, area: str, start: datetime, end: datetime | None = None
) -> list[PricePoint]:
    """Slots for `area` that start in [start, end), oldest first. `end=None` means no limit."""
    stmt = select(PriceSlot).where(PriceSlot.area == area, PriceSlot.start_ts >= start)
    if end is not None:
        stmt = stmt.where(PriceSlot.start_ts < end)
    return [
        PricePoint(
            start=row.start_ts,
            duration_minutes=row.duration_minutes,
            price_no_tax=row.price_no_tax,
            price_with_tax=row.price_with_tax,
        )
        for row in session.scalars(stmt.order_by(PriceSlot.start_ts))
    ]
