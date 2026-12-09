"""How far a month so far has been from the 1991–2020 normal.

FMI publishes one normal per calendar month. Comparing a partial month with the whole
month's normal is biased: early December is naturally milder than late December. So each
month's normal is placed at the middle of the month and the normal for a single day is
read off a straight line between the neighbouring months' midpoints.
"""

import calendar
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from app.weather.climate import DailyObservation

TENTH = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class DayAnomaly:
    day: date
    mean_c: Decimal
    normal_c: Decimal
    anomaly_c: Decimal


@dataclass(frozen=True, slots=True)
class MonthToDate:
    """`mean_c`, `normal_c` and `anomaly_c` are None when no day has been observed yet."""

    month_start: date
    days_in_month: int
    days: list[DayAnomaly]
    mean_c: Decimal | None
    normal_c: Decimal | None
    anomaly_c: Decimal | None


def _midpoint(year: int, month: int) -> Fraction:
    """Middle of a month as a (possibly half) day ordinal."""
    days = calendar.monthrange(year, month)[1]
    return Fraction(date(year, month, 1).toordinal()) + Fraction(days - 1, 2)


def _shift(year: int, month: int, by: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + by
    return index // 12, index % 12 + 1


def daily_normal(normals: Mapping[int, Decimal], day: date) -> Decimal:
    """The normal mean temperature for one day, to a tenth of a degree."""
    here = _midpoint(day.year, day.month)
    other = _shift(day.year, day.month, -1 if day.toordinal() < here else 1)
    there = _midpoint(*other)

    share = (Fraction(day.toordinal()) - here) / (there - here)
    value = Fraction(normals[day.month]) + share * (
        Fraction(normals[other[1]]) - Fraction(normals[day.month])
    )
    return _tenth(value)


def month_to_date(
    observations: Iterable[DailyObservation],
    normals: Mapping[int, Decimal],
    today: date,
) -> MonthToDate:
    """Observed days of `today`'s month before `today`, each against its own normal.
    Days without a mean temperature are skipped."""
    month_start = today.replace(day=1)
    by_day = {
        o.day: o.mean_c
        for o in observations
        if o.mean_c is not None and month_start <= o.day < today
    }

    days = []
    for day, mean in sorted(by_day.items()):
        normal = daily_normal(normals, day)
        days.append(DayAnomaly(day=day, mean_c=mean, normal_c=normal, anomaly_c=mean - normal))

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    if not days:
        return MonthToDate(month_start, days_in_month, [], None, None, None)

    count = len(days)
    mean = _tenth(Fraction(sum(d.mean_c for d in days)) / count)
    normal = _tenth(Fraction(sum(d.normal_c for d in days)) / count)
    # From the rounded figures, so the three shown numbers always add up.
    return MonthToDate(month_start, days_in_month, days, mean, normal, mean - normal)


def _tenth(value: Fraction) -> Decimal:
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return exact.quantize(TENTH, rounding=ROUND_HALF_UP)
