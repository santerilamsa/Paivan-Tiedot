from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.prices.ingest import ingest_prices
from app.prices.models import PriceSlot
from app.prices.provider import PricePoint

START = datetime(2026, 12, 8, 22, 0, tzinfo=UTC)


def make_points(count: int, price: str = "0.05000") -> list[PricePoint]:
    return [
        PricePoint(
            start=START + timedelta(minutes=15 * i),
            duration_minutes=15,
            price_no_tax=Decimal(price),
            price_with_tax=Decimal(price) * Decimal("1.255"),
        )
        for i in range(count)
    ]


class FakeProvider:
    def __init__(self, points: list[PricePoint]) -> None:
        self.points = points

    def fetch(self, area: str) -> list[PricePoint]:
        return self.points


def stored(session_factory: sessionmaker[Session]) -> list[PriceSlot]:
    with session_factory() as session:
        return list(session.scalars(select(PriceSlot).order_by(PriceSlot.start_ts)))


def test_ingest_stores_all_slots(session_factory: sessionmaker[Session]) -> None:
    saved = ingest_prices(session_factory, FakeProvider(make_points(96)), "FI")

    rows = stored(session_factory)
    assert saved == 96
    assert len(rows) == 96
    assert rows[0].start_ts == START
    assert rows[0].area == "FI"
    assert rows[0].price_no_tax == Decimal("0.05000")


def test_ingest_is_idempotent_and_updates_prices(session_factory: sessionmaker[Session]) -> None:
    ingest_prices(session_factory, FakeProvider(make_points(4, "0.05000")), "FI")
    ingest_prices(session_factory, FakeProvider(make_points(8, "0.07000")), "FI")

    rows = stored(session_factory)
    assert len(rows) == 8
    assert {row.price_no_tax for row in rows} == {Decimal("0.07000")}


def test_ingest_with_no_prices_is_a_no_op(session_factory: sessionmaker[Session]) -> None:
    assert ingest_prices(session_factory, FakeProvider([]), "FI") == 0
    assert stored(session_factory) == []
