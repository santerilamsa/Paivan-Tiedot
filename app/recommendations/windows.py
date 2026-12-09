from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.prices.provider import PricePoint

PRICE_PRECISION = Decimal("0.00001")
PERCENT_PRECISION = Decimal("0.1")
EURO_PRECISION = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PriceWindow:
    """The cheapest run of consecutive slots. Times are UTC, prices EUR/kWh incl. VAT."""

    start: datetime
    end: datetime
    average_price: Decimal
    reference_average: Decimal

    @property
    def savings_percent(self) -> Decimal | None:
        """How much cheaper the window is than the average of all considered slots."""
        if self.reference_average <= 0:
            return None
        saving = (self.reference_average - self.average_price) / self.reference_average * 100
        return saving.quantize(PERCENT_PRECISION)


def cheapest_window(
    slots: Sequence[PricePoint],
    duration: timedelta,
    earliest: datetime | None = None,
    latest: datetime | None = None,
) -> PriceWindow | None:
    """Find the cheapest consecutive block of slots lasting exactly `duration`.

    Only slots that start at or after `earliest` and end at or before `latest` are
    considered. A window never spans a gap in the data. Ties go to the earliest window.
    Returns None when no long enough run of consecutive slots exists.
    """
    candidates = sorted((s for s in slots if _within(s, earliest, latest)), key=lambda s: s.start)
    slot_length = _common_slot_length(candidates)
    if slot_length is None:
        _validate_duration(duration, timedelta(minutes=15))
        return None
    size = _validate_duration(duration, slot_length)

    best_total: Decimal | None = None
    best_start_index = 0
    offset = 0
    for run in _consecutive_runs(candidates, slot_length):
        run_offset, offset = offset, offset + len(run)
        if len(run) < size:
            continue
        total = sum((s.price_with_tax for s in run[:size]), Decimal(0))
        for i in range(len(run) - size + 1):
            if i > 0:
                total += run[i + size - 1].price_with_tax - run[i - 1].price_with_tax
            if best_total is None or total < best_total:
                best_total = total
                best_start_index = run_offset + i

    if best_total is None:
        return None

    window = candidates[best_start_index : best_start_index + size]
    reference = sum((s.price_with_tax for s in candidates), Decimal(0)) / len(candidates)
    return PriceWindow(
        start=window[0].start,
        end=window[-1].start + slot_length,
        average_price=(best_total / size).quantize(PRICE_PRECISION),
        reference_average=reference.quantize(PRICE_PRECISION),
    )


def _within(slot: PricePoint, earliest: datetime | None, latest: datetime | None) -> bool:
    end = slot.start + timedelta(minutes=slot.duration_minutes)
    return (earliest is None or slot.start >= earliest) and (latest is None or end <= latest)


def _common_slot_length(slots: Sequence[PricePoint]) -> timedelta | None:
    lengths = {s.duration_minutes for s in slots}
    if not lengths:
        return None
    if len(lengths) > 1:
        raise ValueError(f"slots have mixed lengths: {sorted(lengths)} minutes")
    return timedelta(minutes=lengths.pop())


def _validate_duration(duration: timedelta, slot_length: timedelta) -> int:
    if duration <= timedelta(0) or duration % slot_length:
        raise ValueError(f"duration {duration} is not a positive multiple of {slot_length}")
    return duration // slot_length


def _consecutive_runs(
    slots: Sequence[PricePoint], slot_length: timedelta
) -> list[list[PricePoint]]:
    runs: list[list[PricePoint]] = []
    for slot in slots:
        if runs and slot.start == runs[-1][-1].start + slot_length:
            runs[-1].append(slot)
        else:
            runs.append([slot])
    return runs


def start_now_price(
    slots: Sequence[PricePoint], at: datetime, duration: timedelta
) -> Decimal | None:
    """Average price when starting in the slot that contains `at` and running for `duration`.

    This is the baseline for "how much do I save by waiting". Returns None when the
    data does not cover the whole run without gaps.
    """
    ordered = sorted(slots, key=lambda s: s.start)
    slot_length = _common_slot_length(ordered)
    if slot_length is None:
        return None
    size = _validate_duration(duration, slot_length)

    first = next((i for i, s in enumerate(ordered) if s.start <= at < s.start + slot_length), None)
    if first is None:
        return None
    run = ordered[first : first + size]
    if len(run) < size or run[-1].start != run[0].start + slot_length * (size - 1):
        return None
    total = sum((s.price_with_tax for s in run), Decimal(0))
    return (total / size).quantize(PRICE_PRECISION)


def run_cost(average_price: Decimal, power_kw: Decimal, duration: timedelta) -> Decimal:
    """Cost in euros of drawing `power_kw` for `duration` at `average_price` EUR/kWh."""
    hours = Decimal(duration // timedelta(seconds=1)) / 3600
    return (average_price * power_kw * hours).quantize(EURO_PRECISION, rounding=ROUND_HALF_UP)
