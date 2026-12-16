from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

import httpx

from app.weather.fmi import parse_simple, request_simple

FORECAST_QUERY = "fmi::forecast::edited::weather::scandinavia::point::simple"

_PARAMETERS = (
    "Temperature",
    "FeelsLike",
    "WindSpeedMS",
    "Precipitation1h",
    "PrecipitationForm",
    "PotentialPrecipitationForm",
)


class PrecipitationType(StrEnum):
    RAIN = "rain"
    SLEET = "sleet"
    SNOW = "snow"
    FREEZING = "freezing"
    """Rain or drizzle that freezes where it lands."""


# FMI's codes: drizzle, rain, sleet, snow, freezing drizzle, freezing rain.
_TYPES = {
    0: PrecipitationType.RAIN,
    1: PrecipitationType.RAIN,
    2: PrecipitationType.SLEET,
    3: PrecipitationType.SNOW,
    4: PrecipitationType.FREEZING,
    5: PrecipitationType.FREEZING,
}


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    """Weather forecast for one hour. `time` is UTC; a value FMI does not give is None."""

    time: datetime
    temperature_c: Decimal | None
    wind_speed_ms: Decimal | None
    precipitation_mm: Decimal | None
    feels_like_c: Decimal | None = None
    precipitation_type: PrecipitationType | None = None
    """What any precipitation in this hour would be; also set for dry hours."""


class ForecastProvider(Protocol):
    def fetch(self, place: str) -> list[ForecastPoint]: ...


class FmiForecastProvider:
    """Hourly point forecast from the Finnish Meteorological Institute's open data WFS."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch(self, place: str) -> list[ForecastPoint]:
        document = request_simple(
            self._client,
            FORECAST_QUERY,
            {"place": place, "parameters": ",".join(_PARAMETERS), "timestep": 60},
        )
        return parse_forecast(document)


def parse_forecast(document: bytes) -> list[ForecastPoint]:
    """One point per forecast hour, oldest first."""
    return [
        ForecastPoint(
            time=time,
            temperature_c=fields.get("Temperature"),
            wind_speed_ms=fields.get("WindSpeedMS"),
            precipitation_mm=fields.get("Precipitation1h"),
            feels_like_c=fields.get("FeelsLike"),
            precipitation_type=_type(fields),
        )
        for time, fields in parse_simple(document, set(_PARAMETERS)).items()
    ]


def _type(fields: dict[str, Decimal | None]) -> PrecipitationType | None:
    # FMI leaves the actual form empty for dry and nearly dry hours; the potential form is not.
    code = fields.get("PrecipitationForm")
    if code is None:
        code = fields.get("PotentialPrecipitationForm")
    return None if code is None else _TYPES.get(int(code))
