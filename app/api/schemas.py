from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

from app.prices.levels import PriceLevel

# Exact Decimals internally, plain JSON numbers on the wire.
Price = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Measurement = Price


class PriceSlotOut(BaseModel):
    start: datetime
    end: datetime
    price_with_tax: Price
    price_no_tax: Price
    level: PriceLevel


class DayPrices(BaseModel):
    area: str
    date: date
    unit: str = "EUR/kWh"
    slots: list[PriceSlotOut]


class UpcomingPrices(BaseModel):
    area: str
    unit: str = "EUR/kWh"
    slots: list[PriceSlotOut]


class WindowOut(BaseModel):
    start: datetime
    end: datetime
    average_price: Price
    reference_average: Price
    savings_percent: Price | None
    start_now_average: Price | None
    savings_vs_now_percent: Price | None
    # Euro figures need a power draw; null for a custom duration without power_kw.
    estimated_cost_eur: Price | None
    start_now_cost_eur: Price | None
    savings_vs_now_eur: Price | None


class Recommendation(BaseModel):
    activity: str | None
    duration_minutes: int
    window_end: datetime | None
    power_kw: Price | None
    unit: str = "EUR/kWh"
    window: WindowOut | None


class ForecastHourOut(BaseModel):
    time: datetime
    temperature_c: Measurement | None
    wind_speed_ms: Measurement | None
    precipitation_mm: Measurement | None


class HistoryDayOut(BaseModel):
    date: date
    mean_c: Measurement
    normal_c: Measurement
    anomaly_c: Measurement


class WeatherHistoryOut(BaseModel):
    """This month so far against the normal. The averages are null before the first
    observed day of the month."""

    station: str
    normal_period: str
    month: date
    days_in_month: int
    mean_c: Measurement | None
    normal_c: Measurement | None
    anomaly_c: Measurement | None
    days: list[HistoryDayOut]


class WeatherForecastOut(BaseModel):
    place: str
    hours: list[ForecastHourOut]
