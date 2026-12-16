import datetime as dt
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

from app.prices.levels import PriceLevel
from app.road.provider import Surface
from app.road.slipperiness import Level, Reason
from app.travel.advice import Concern
from app.weather.clothing import Extra, Outfit
from app.weather.provider import PrecipitationType

SLIPPERINESS_NAMES = {Level.NORMAL: "normal", Level.CAUTION: "caution", Level.SLIPPERY: "slippery"}
# The level as a word on the wire: "normal", "caution" or "slippery".
SlipperinessLevel = Annotated[
    Level, PlainSerializer(SLIPPERINESS_NAMES.__getitem__, return_type=str, when_used="json")
]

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


class ChosenRunOut(BaseModel):
    """Running at a start time the user picked."""

    start: datetime
    end: datetime
    average_price: Price
    estimated_cost_eur: Price | None
    # Compared with the cheapest window; negative when the pick falls outside its deadline
    # and is cheaper still.
    extra_vs_cheapest_eur: Price | None


class Recommendation(BaseModel):
    activity: str | None
    duration_minutes: int
    window_end: datetime | None
    power_kw: Price | None
    unit: str = "EUR/kWh"
    window: WindowOut | None
    # Null without start_at, or when the prices do not cover the whole run.
    chosen: ChosenRunOut | None = None


class ForecastHourOut(BaseModel):
    time: datetime
    temperature_c: Measurement | None
    wind_speed_ms: Measurement | None
    precipitation_mm: Measurement | None
    feels_like_c: Measurement | None
    precipitation_type: PrecipitationType | None


class ClothingOut(BaseModel):
    """What to wear outdoors during the daytime hours of `date`."""

    date: date
    # Null, with the other figures, when the forecast does not reach the day.
    outfit: Outfit | None
    extras: list[Extra]
    feels_like_min_c: Measurement | None
    feels_like_max_c: Measurement | None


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


class RoadObservationOut(BaseModel):
    measured_at: datetime
    air_c: Measurement | None
    road_c: Measurement | None
    friction: Measurement | None
    surface: Surface | None
    current: bool
    """False when the station has not reported for an hour; then it is not assessed."""


class RoadFindingOut(BaseModel):
    reason: Reason
    level: SlipperinessLevel
    at: datetime | None


class RoadForecastOut(BaseModel):
    time: datetime
    level: SlipperinessLevel
    road_c: Measurement | None
    air_c: Measurement | None
    road_surface: str | None


class RoadConditionsOut(BaseModel):
    station: str
    section: str
    level: SlipperinessLevel
    findings: list[RoadFindingOut]
    observation: RoadObservationOut | None
    forecast: list[RoadForecastOut]


class TripReasonOut(BaseModel):
    concern: Concern
    level: SlipperinessLevel


class TripOut(BaseModel):
    name: str
    at: datetime
    # Null when the weather forecast does not reach the trip.
    level: SlipperinessLevel | None
    reasons: list[TripReasonOut]
    # False when neither the road forecast nor the station covers the trip.
    road_known: bool
    temperature_c: Measurement | None = None
    wind_speed_ms: Measurement | None = None
    precipitation_mm: Measurement | None = None
    precipitation_type: PrecipitationType | None = None


class TripsOut(BaseModel):
    trips: list[TripOut]


class NewsItemOut(BaseModel):
    title: str
    source: str
    url: str
    date: dt.date
    # Hacker News points; zero for news that has not been discussed there.
    points: int


class NewsOut(BaseModel):
    days: int
    items: list[NewsItemOut]
    failed_sources: list[str]
