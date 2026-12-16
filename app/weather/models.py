from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class WeatherForecast(Base):
    """The latest forecast for one hour at one place. Times are stored in UTC."""

    __tablename__ = "weather_forecasts"

    place: Mapped[str] = mapped_column(String(64), primary_key=True)
    valid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    wind_speed_ms: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    precipitation_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    feels_like_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    precipitation_type: Mapped[str | None] = mapped_column(String(8))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WeatherDaily(Base):
    """One day's observed statistics at an FMI station (`station` is the FMISID)."""

    __tablename__ = "weather_daily"

    station: Mapped[int] = mapped_column(Integer, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    mean_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    min_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    max_c: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    precipitation_mm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    snow_depth_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ClimateNormal(Base):
    """1991–2020 mean temperature for one calendar month at an FMI station."""

    __tablename__ = "climate_normals"

    station: Mapped[int] = mapped_column(Integer, primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    mean_c: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
