from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

from app.prices.levels import PriceLevel

# Prices are exact Decimals internally but plain JSON numbers on the wire.
Price = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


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
