from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String, func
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
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
