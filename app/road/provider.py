"""Road weather from Fintraffic's Digitraffic: one station's sensors and the road
condition forecast for one road section."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any, Protocol

import httpx


class Surface(StrEnum):
    """KELI_1: what the road surface sensor sees."""

    SENSOR_FAULT = "sensor_fault"
    DRY = "dry"
    MOIST = "moist"
    WET = "wet"
    WET_SALTED = "wet_salted"
    FROST = "frost"
    SNOW = "snow"
    ICE = "ice"
    MOIST_SALTED = "moist_salted"
    SLUSH = "slush"


class StationWarning(StrEnum):
    """VAROITUS_1: the station's own warning."""

    OK = "ok"
    CAUTION = "caution"
    ALARM = "alarm"
    FROST = "frost"
    RAIN = "rain"


class RoadCondition(StrEnum):
    """overallRoadCondition of a forecast."""

    NORMAL = "NORMAL_CONDITION"
    POOR = "POOR_CONDITION"
    EXTREMELY_POOR = "EXTREMELY_POOR_CONDITION"
    UNKNOWN = "CONDITION_COULD_NOT_BE_RESOLVED"


# Digitraffic sensor ids
AIR = 1
ROAD = 3
SURFACE = 27
WARNING = 29
FROST_MARGIN = 127  # road temperature minus frost point; below zero, frost can form
FRICTION = 176

_USED = (AIR, ROAD, SURFACE, WARNING, FROST_MARGIN, FRICTION)
_SURFACES = dict(enumerate(Surface))
_WARNINGS = dict(enumerate(StationWarning))


@dataclass(frozen=True, slots=True)
class RoadObservation:
    """The latest readings of one station. A sensor the station lacks is None."""

    measured_at: datetime
    air_c: Decimal | None
    road_c: Decimal | None
    frost_margin_c: Decimal | None
    friction: Decimal | None
    surface: Surface | None
    warning: StationWarning | None


@dataclass(frozen=True, slots=True)
class RoadForecast:
    time: datetime
    condition: RoadCondition
    road_c: Decimal | None
    air_c: Decimal | None
    road_surface: str | None
    """forecastConditionReason.roadCondition, e.g. "DRY", "FROST", "PARTLY_ICY"."""
    slippery: bool
    """Digitraffic flags winter slipperiness or a slippery friction forecast."""


class RoadFetchError(Exception):
    pass


class RoadWeatherProvider(Protocol):
    def fetch_observation(self, station: int) -> RoadObservation | None: ...

    def fetch_forecast(self, section: str) -> list[RoadForecast]: ...


class DigitrafficProvider:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch_observation(self, station: int) -> RoadObservation | None:
        return parse_observation(self._get(f"/api/weather/v1/stations/{station}/data"))

    def fetch_forecast(self, section: str) -> list[RoadForecast]:
        return parse_forecast(
            self._get(f"/api/weather/v1/forecast-sections-simple/{section}/forecasts")
        )

    def _get(self, path: str) -> Any:
        try:
            response = self._client.get(path)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RoadFetchError(f"Digitraffic request failed: {exc}") from exc


def parse_observation(body: Any) -> RoadObservation | None:
    """None when the station reports none of the sensors used here."""
    try:
        sensors = {s["id"]: s for s in body["sensorValues"]}
    except (KeyError, TypeError) as exc:
        raise RoadFetchError(f"unexpected station data: {exc}") from exc

    wanted = [
        sensors[i] for i in (AIR, ROAD, SURFACE, WARNING, FROST_MARGIN, FRICTION) if i in sensors
    ]
    if not wanted:
        return None

    def value(sensor_id: int) -> Decimal | None:
        sensor = sensors.get(sensor_id)
        return None if sensor is None else _decimal(sensor.get("value"))

    def code(sensor_id: int) -> int:
        number = value(sensor_id)
        return -1 if number is None else int(number)

    return RoadObservation(
        measured_at=max(_time(s["measuredTime"]) for s in wanted),
        air_c=value(AIR),
        road_c=value(ROAD),
        frost_margin_c=value(FROST_MARGIN),
        friction=value(FRICTION),
        surface=_SURFACES.get(code(SURFACE)),
        warning=_WARNINGS.get(code(WARNING)),
    )


def parse_forecast(body: Any) -> list[RoadForecast]:
    """Forecast hours only; the section's "0h" row is an observation and is skipped."""
    try:
        rows = body["forecasts"]
        forecasts = []
        for row in rows:
            if row.get("type") != "FORECAST":
                continue
            reason = row.get("forecastConditionReason") or {}
            forecasts.append(
                RoadForecast(
                    time=_time(row["time"]),
                    condition=_condition(row.get("overallRoadCondition")),
                    road_c=_decimal(row.get("roadTemperature")),
                    air_c=_decimal(row.get("temperature")),
                    road_surface=reason.get("roadCondition"),
                    slippery=bool(reason.get("winterSlipperiness"))
                    or reason.get("frictionCondition") in {"SLIPPERY", "VERY_SLIPPERY"},
                )
            )
    except (KeyError, TypeError) as exc:
        raise RoadFetchError(f"unexpected forecast data: {exc}") from exc
    return sorted(forecasts, key=lambda f: f.time)


def _condition(text: str | None) -> RoadCondition:
    try:
        return RoadCondition(text)
    except ValueError:
        return RoadCondition.UNKNOWN


def _time(text: str) -> datetime:
    try:
        return datetime.fromisoformat(text).astimezone(UTC)
    except (TypeError, ValueError) as exc:
        raise RoadFetchError(f"invalid time: {text!r}") from exc


def _decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def make_digitraffic_client(base_url: str) -> httpx.Client:
    # Digitraffic asks every client to name itself in this header.
    return httpx.Client(
        base_url=base_url,
        timeout=httpx.Timeout(20.0),
        headers={"Digitraffic-User": "hetki/0.1", "Accept-Encoding": "gzip"},
    )
