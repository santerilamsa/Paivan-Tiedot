from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import NowDep, SessionDep, SettingsDep, TimezoneDep
from app.api.schemas import Recommendation, WindowOut
from app.config import Settings
from app.prices.repository import get_price_points
from app.recommendations.activities import Activity
from app.recommendations.windows import (
    PERCENT_PRECISION,
    PriceWindow,
    cheapest_window,
    run_cost,
    start_now_price,
)

_MINUTE = timedelta(minutes=1)
# Covers the slot that is running right now, which the start-now baseline needs.
_LOOKBEHIND = timedelta(hours=1)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])

PowerKw = Annotated[
    Decimal | None,
    Query(gt=0, le=50, description="Average power draw in kW, for euro estimates."),
]

WindowEnd = Annotated[
    datetime | None,
    Query(description="The run must finish by this time. Without an offset, local time."),
]


@router.get("", response_model=list[Recommendation])
def all_recommendations(
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    window_end: WindowEnd = None,
) -> list[Recommendation]:
    """The cheapest upcoming window for every preset activity."""
    return [
        _recommend(
            session, settings, tz, now, activity.duration, window_end, activity.power_kw, activity
        )
        for activity in Activity
    ]


@router.get("/window", response_model=Recommendation)
def custom_window(
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    duration_minutes: Annotated[int, Query(gt=0, le=24 * 60, multiple_of=15)],
    window_end: WindowEnd = None,
    power_kw: PowerKw = None,
) -> Recommendation:
    """The cheapest upcoming window for a free duration (a multiple of 15 minutes)."""
    duration = timedelta(minutes=duration_minutes)
    return _recommend(session, settings, tz, now, duration, window_end, power_kw)


@router.get("/{activity}", response_model=Recommendation)
def activity_window(
    activity: Activity,
    session: SessionDep,
    settings: SettingsDep,
    tz: TimezoneDep,
    now: NowDep,
    window_end: WindowEnd = None,
    power_kw: PowerKw = None,
) -> Recommendation:
    """The cheapest upcoming window for one preset activity. `power_kw` overrides its default."""
    power = power_kw or activity.power_kw
    return _recommend(session, settings, tz, now, activity.duration, window_end, power, activity)


def _recommend(
    session: Session,
    settings: Settings,
    tz: ZoneInfo,
    now: datetime,
    duration: timedelta,
    window_end: datetime | None,
    power_kw: Decimal | None,
    activity: Activity | None = None,
) -> Recommendation:
    if window_end is not None:
        if window_end.tzinfo is None:
            window_end = window_end.replace(tzinfo=tz)
        if window_end <= now:
            raise HTTPException(status_code=422, detail="window_end must be in the future")

    points = get_price_points(session, settings.price_area, now - _LOOKBEHIND, window_end)
    window = cheapest_window(points, duration, earliest=now, latest=window_end)
    baseline = start_now_price(points, now, duration)
    return Recommendation(
        activity=activity,
        duration_minutes=duration // _MINUTE,
        window_end=window_end.astimezone(tz) if window_end else None,
        power_kw=power_kw,
        window=None if window is None else _window_out(window, baseline, power_kw, duration, tz),
    )


def _window_out(
    window: PriceWindow,
    baseline: Decimal | None,
    power_kw: Decimal | None,
    duration: timedelta,
    tz: ZoneInfo,
) -> WindowOut:
    cost = run_cost(window.average_price, power_kw, duration) if power_kw else None
    now_cost = run_cost(baseline, power_kw, duration) if power_kw and baseline is not None else None
    return WindowOut(
        start=window.start.astimezone(tz),
        end=window.end.astimezone(tz),
        average_price=window.average_price,
        reference_average=window.reference_average,
        savings_percent=window.savings_percent,
        start_now_average=baseline,
        savings_vs_now_percent=_saving(baseline, window.average_price),
        estimated_cost_eur=cost,
        start_now_cost_eur=now_cost,
        savings_vs_now_eur=None if cost is None or now_cost is None else now_cost - cost,
    )


def _saving(baseline: Decimal | None, price: Decimal) -> Decimal | None:
    if baseline is None or baseline <= 0:
        return None
    return ((baseline - price) / baseline * 100).quantize(PERCENT_PRECISION)
