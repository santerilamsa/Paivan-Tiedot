from collections.abc import Sequence

from sqlalchemy import func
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
