from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

import httpx

from app.weather.fmi import parse_simple, request_simple

FORECAST_QUERY = "fmi::forecast::edited::weather::scandinavia::point::simple"

_PARAMETERS = ("Temperature", "WindSpeedMS", "Precipitation1h")


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    """Weather forecast for one hour. `time` is UTC; a value FMI does not give is None."""

    time: datetime
    temperature_c: Decimal | None
    wind_speed_ms: Decimal | None
    precipitation_mm: Decimal | None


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
        )
        for time, fields in parse_simple(document, set(_PARAMETERS)).items()
    ]
