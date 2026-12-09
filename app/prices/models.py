from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class PriceSlot(Base):
    """One spot price period. Times are stored in UTC; prices in EUR/kWh."""

    __tablename__ = "price_slots"

    area: Mapped[str] = mapped_column(String(8), primary_key=True)
    start_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    duration_minutes: Mapped[int] = mapped_column(SmallInteger)
    price_no_tax: Mapped[Decimal] = mapped_column(Numeric(10, 5))
    price_with_tax: Mapped[Decimal] = mapped_column(Numeric(10, 5))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
