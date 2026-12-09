from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.prices.provider import PricePoint
from app.recommendations.activities import Activity
from app.recommendations.windows import cheapest_window, run_cost, start_now_price

HELSINKI = ZoneInfo("Europe/Helsinki")
START = datetime(2026, 12, 8, 22, 0, tzinfo=UTC)  # 00:00 in Helsinki
SLOT = timedelta(minutes=15)


def slots(prices: list[str], start: datetime = START) -> list[PricePoint]:
    return [
        PricePoint(
            start=start + SLOT * i,
            duration_minutes=15,
            price_no_tax=Decimal(price),
            price_with_tax=Decimal(price),
        )
        for i, price in enumerate(prices)
    ]


def test_finds_cheapest_consecutive_window() -> None:
    prices = ["10", "9", "1", "2", "3", "8", "0", "9"]

    window = cheapest_window(slots(prices), timedelta(minutes=45))

    assert window is not None
    assert window.start == START + SLOT * 2
    assert window.end == START + SLOT * 5
    assert window.average_price == Decimal("2")


def test_picks_contiguous_block_over_cheapest_single_slot() -> None:
    # A single 0 is the cheapest slot, but 1+1 beats 0+9 for a 30 minute window.
    window = cheapest_window(slots(["9", "0", "9", "1", "1"]), timedelta(minutes=30))

    assert window is not None
    assert window.start == START + SLOT * 3


def test_tie_prefers_earliest_window() -> None:
    window = cheapest_window(slots(["5", "1", "1", "5", "1", "1"]), timedelta(minutes=30))

    assert window is not None
    assert window.start == START + SLOT


def test_handles_negative_prices() -> None:
    window = cheapest_window(slots(["1", "-2", "-3", "1"]), timedelta(minutes=30))

    assert window is not None
    assert window.start == START + SLOT
    assert window.average_price == Decimal("-2.5")


def test_reports_comparison_to_average_of_considered_slots() -> None:
    window = cheapest_window(slots(["4", "4", "1", "1"]), timedelta(minutes=30))

    assert window is not None
    assert window.reference_average == Decimal("2.5")
    assert window.savings_percent == Decimal("60.0")


def test_savings_percent_is_none_when_average_is_not_positive() -> None:
    window = cheapest_window(slots(["-1", "-1", "1", "1"]), timedelta(minutes=30))

    assert window is not None
    assert window.reference_average == Decimal("0")
    assert window.savings_percent is None


def test_input_order_does_not_matter() -> None:
    ordered = slots(["5", "1", "1", "5"])

    window = cheapest_window(list(reversed(ordered)), timedelta(minutes=30))

    assert window is not None
    assert window.start == START + SLOT


def test_window_never_spans_a_gap_in_data() -> None:
    # Slot at index 2 is missing; the 1s on either side of it must not form a window.
    complete = slots(["9", "1", "0", "1", "9", "3", "3"])
    with_gap = [p for i, p in enumerate(complete) if i != 2]

    window = cheapest_window(with_gap, timedelta(minutes=30))

    assert window is not None
    assert window.start == START + SLOT * 5


def test_returns_none_when_not_enough_consecutive_slots() -> None:
    assert cheapest_window(slots(["1", "2"]), timedelta(hours=1)) is None
    assert cheapest_window([], timedelta(minutes=15)) is None


def test_respects_earliest_and_latest_bounds() -> None:
    prices = ["0", "0", "5", "4", "3", "0", "0"]
    earliest = START + SLOT * 2
    latest = START + SLOT * 5  # window must end by this time

    window = cheapest_window(slots(prices), timedelta(minutes=30), earliest=earliest, latest=latest)

    assert window is not None
    assert window.start == START + SLOT * 3
    assert window.end == latest


@pytest.mark.parametrize("minutes", [0, -15, 20])
def test_rejects_duration_that_is_not_whole_slots(minutes: int) -> None:
    with pytest.raises(ValueError):
        cheapest_window(slots(["1", "2"]), timedelta(minutes=minutes))


def test_rejects_mixed_slot_lengths() -> None:
    data = slots(["1", "2"]) + [
        PricePoint(START + SLOT * 2, 60, Decimal("1"), Decimal("1")),
    ]
    with pytest.raises(ValueError):
        cheapest_window(data, timedelta(minutes=30))


def local_day(year: int, month: int, day: int, price: str = "5") -> list[PricePoint]:
    """All 15-minute slots of one Helsinki calendar day, stepping in UTC."""
    begin = datetime(year, month, day, tzinfo=HELSINKI).astimezone(UTC)
    end = (datetime(year, month, day, tzinfo=HELSINKI) + timedelta(days=1)).astimezone(UTC)
    count = int((end - begin) / SLOT)
    return slots([price] * count, start=begin)


def test_autumn_dst_night_has_100_slots_and_window_crosses_repeated_hour() -> None:
    day = local_day(2026, 10, 25)
    assert len(day) == 100

    # Make 02:30-04:30 local (crossing the repeated 03:00-04:00 hour) the cheapest 2 h.
    cheap_from = datetime(2026, 10, 25, 2, 30, tzinfo=HELSINKI).astimezone(UTC)
    day = [
        PricePoint(p.start, 15, p.price_no_tax, Decimal("1"))
        if cheap_from <= p.start < cheap_from + timedelta(hours=2)
        else p
        for p in day
    ]

    window = cheapest_window(day, Activity.SAUNA.duration)

    assert window is not None
    assert window.start == cheap_from
    assert window.end - window.start == timedelta(hours=2)
    assert window.start.astimezone(HELSINKI).hour == 2
    assert window.end.astimezone(HELSINKI).hour == 3  # wall clock only moved one hour


def test_spring_dst_night_has_92_slots() -> None:
    day = local_day(2026, 3, 29)
    assert len(day) == 92

    window = cheapest_window(day, Activity.EV_CHARGING.duration)

    assert window is not None
    assert window.end - window.start == timedelta(hours=4)


def test_activity_default_durations() -> None:
    assert Activity.LAUNDRY.duration == timedelta(hours=1)
    assert Activity.SAUNA.duration == timedelta(hours=2)
    assert Activity.EV_CHARGING.duration == timedelta(hours=4)


def test_start_now_price_uses_the_running_slot() -> None:
    now = START + SLOT + timedelta(minutes=5)

    price = start_now_price(slots(["9", "2", "4", "8"]), now, timedelta(minutes=30))

    assert price == Decimal("3")


def test_start_now_price_needs_full_consecutive_run() -> None:
    data = slots(["1", "1"]) + slots(["1"], start=START + SLOT * 3)

    assert start_now_price(data, START, timedelta(minutes=45)) is None
    assert start_now_price(data, START - SLOT, timedelta(minutes=15)) is None


def test_run_cost_multiplies_price_power_and_time() -> None:
    # 0.12 EUR/kWh * 6 kW * 2 h = 1.44 EUR
    assert run_cost(Decimal("0.12"), Decimal("6"), timedelta(hours=2)) == Decimal("1.44")
    assert run_cost(Decimal("0.10"), Decimal("11"), timedelta(minutes=45)) == Decimal("0.83")
