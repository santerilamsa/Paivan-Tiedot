from datetime import date, datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import DayPrices, PriceSlotOut
from app.prices.levels import price_levels
from app.prices.repository import get_price_points

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("", response_model=DayPrices)
def day_prices(
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    day: Annotated[date | None, Query(alias="date")] = None,
) -> DayPrices:
    """Spot prices for one local calendar day (default: today). Empty if not published yet.

    Each slot's `level` compares it with the rest of the same day.
    """
    day = day or now.astimezone(tz).date()
    # Local midnights, so DST days get their 92 or 100 slots.
    start = datetime.combine(day, time(), tzinfo=tz)
    end = datetime.combine(day + timedelta(days=1), time(), tzinfo=tz)
    points = get_price_points(session, settings.price_area, start, end)
    levels = price_levels([p.price_with_tax for p in points])
    return DayPrices(
        area=settings.price_area,
        date=day,
        slots=[
            PriceSlotOut(
                start=p.start.astimezone(tz),
                end=(p.start + timedelta(minutes=p.duration_minutes)).astimezone(tz),
                price_with_tax=p.price_with_tax,
                price_no_tax=p.price_no_tax,
                level=level,
            )
            for p, level in zip(points, levels, strict=True)
        ],
    )
