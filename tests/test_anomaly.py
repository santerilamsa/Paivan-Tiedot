from datetime import date, timedelta
from decimal import Decimal

from app.weather.anomaly import daily_normal, month_to_date
from app.weather.climate import DailyObservation

# Oulu airport, 1991–2020
WINTER = {1: "-8.2", 2: "-8.4", 3: "-4.4", 10: "3.3", 11: "-1.6", 12: "-5.3"}
SUMMER = {4: "1.6", 5: "8.0", 6: "13.7", 7: "16.7", 8: "14.6", 9: "9.6"}
OULU = {month: Decimal(value) for month, value in (WINTER | SUMMER).items()}


def observed(day: date, mean: str | None) -> DailyObservation:
    return DailyObservation(
        day=day,
        mean_c=None if mean is None else Decimal(mean),
        min_c=None,
        max_c=None,
        precipitation_mm=None,
        snow_depth_cm=None,
    )


def test_middle_of_month_is_the_monthly_normal() -> None:
    assert daily_normal(OULU, date(2026, 12, 16)) == Decimal("-5.3")
    assert daily_normal(OULU, date(2026, 7, 16)) == Decimal("16.7")


def test_early_december_leans_towards_november() -> None:
    # 15 of the 30.5 days from mid-November to mid-December still to go
    assert daily_normal(OULU, date(2026, 12, 1)) == Decimal("-3.5")


def test_normal_runs_smoothly_over_new_year() -> None:
    assert daily_normal(OULU, date(2026, 12, 31)) == Decimal("-6.7")
    assert daily_normal(OULU, date(2027, 1, 1)) == Decimal("-6.8")


def test_december_normal_falls_day_by_day() -> None:
    december = [daily_normal(OULU, date(2026, 12, d)) for d in range(1, 32)]

    assert december == sorted(december, reverse=True)


def test_leap_day_has_a_normal() -> None:
    assert Decimal("-8.4") < daily_normal(OULU, date(2028, 2, 29)) < Decimal("-4.4")


def test_month_so_far_against_each_days_normal() -> None:
    today = date(2026, 12, 9)
    means = ["0.8", "1.8", "-0.6", "-1.5", "2.4", "1.9", "1.9", "-1.8"]
    observations = [observed(date(2026, 12, 1) + timedelta(days=i), m) for i, m in enumerate(means)]

    result = month_to_date(observations, OULU, today)

    assert result.month_start == date(2026, 12, 1)
    assert result.days_in_month == 31
    assert [d.day.day for d in result.days] == list(range(1, 9))
    assert result.days[0].normal_c == Decimal("-3.5")
    assert result.days[0].anomaly_c == Decimal("4.3")
    assert result.mean_c == Decimal("0.6")
    assert result.normal_c is not None and Decimal("-4.5") < result.normal_c < Decimal("-3.5")
    assert result.anomaly_c == result.mean_c - result.normal_c


def test_only_this_month_before_today_counts() -> None:
    today = date(2026, 12, 3)
    observations = [
        observed(date(2026, 11, 30), "-20"),
        observed(date(2026, 12, 1), "-4"),
        observed(date(2026, 12, 2), None),
        observed(date(2026, 12, 3), "-30"),
    ]

    result = month_to_date(observations, OULU, today)

    assert [d.day for d in result.days] == [date(2026, 12, 1)]
    assert result.mean_c == Decimal("-4.0")


def test_first_of_month_has_nothing_to_compare_yet() -> None:
    result = month_to_date([observed(date(2027, 1, 31), "1")], OULU, date(2027, 2, 1))

    assert result.days == []
    assert result.days_in_month == 28
    assert result.mean_c is None
    assert result.normal_c is None
    assert result.anomaly_c is None
