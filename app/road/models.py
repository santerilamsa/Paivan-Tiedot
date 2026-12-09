from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RoadObservationRow(Base):
    """One reading of a Digitraffic road weather station. Kept as history."""

    __tablename__ = "road_observations"

    station: Mapped[int] = mapped_column(Integer, primary_key=True)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    air_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    road_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    frost_margin_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    friction: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    surface: Mapped[str | None] = mapped_column(String(16))
    warning: Mapped[str | None] = mapped_column(String(16))


class RoadForecastRow(Base):
    """The latest road condition forecast for one time on one road section."""

    __tablename__ = "road_forecasts"

    section: Mapped[str] = mapped_column(String(32), primary_key=True)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    condition: Mapped[str] = mapped_column(String(40))
    road_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    air_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    road_surface: Mapped[str | None] = mapped_column(String(16))
    slippery: Mapped[bool] = mapped_column(Boolean)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
