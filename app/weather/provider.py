import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Protocol

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

FORECAST_QUERY = "fmi::forecast::edited::weather::scandinavia::point::simple"

# FMI parameter name -> ForecastPoint field
_PARAMETERS = {
    "Temperature": "temperature_c",
    "WindSpeedMS": "wind_speed_ms",
    "Precipitation1h": "precipitation_mm",
}

_NS = {"wfs": "http://www.opengis.net/wfs/2.0", "BsWfs": "http://xml.fmi.fi/schema/wfs/2.0"}


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    """Weather forecast for one hour. `time` is UTC; a value FMI does not give is None."""

    time: datetime
    temperature_c: Decimal | None
    wind_speed_ms: Decimal | None
    precipitation_mm: Decimal | None


class ForecastFetchError(Exception):
    pass


class ForecastProvider(Protocol):
    def fetch(self, place: str) -> list[ForecastPoint]: ...


class FmiForecastProvider:
    """Hourly point forecast from the Finnish Meteorological Institute's open data WFS."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch(self, place: str) -> list[ForecastPoint]:
        try:
            response = self._client.get(
                "/wfs",
                params={
                    "service": "WFS",
                    "version": "2.0.0",
                    "request": "getFeature",
                    "storedquery_id": FORECAST_QUERY,
                    "place": place,
                    "parameters": ",".join(_PARAMETERS),
                    "timestep": 60,
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ForecastFetchError(f"FMI request failed: {exc}") from exc
        return parse_forecast(response.content)


def parse_forecast(document: bytes) -> list[ForecastPoint]:
    """Turn FMI's "simple" feature collection, one element per time and parameter, into
    one point per hour."""
    try:
        root = ElementTree.fromstring(document)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise ForecastFetchError(f"FMI returned invalid XML: {exc}") from exc

    if root.tag.endswith("ExceptionReport"):
        raise ForecastFetchError("FMI rejected the query")

    values: dict[datetime, dict[str, Decimal | None]] = defaultdict(dict)
    for element in root.iterfind("wfs:member/BsWfs:BsWfsElement", _NS):
        time_text = element.findtext("BsWfs:Time", namespaces=_NS)
        name = element.findtext("BsWfs:ParameterName", namespaces=_NS)
        value_text = element.findtext("BsWfs:ParameterValue", namespaces=_NS)
        if time_text is None or name not in _PARAMETERS:
            continue
        try:
            time = datetime.fromisoformat(time_text).astimezone(UTC)
        except ValueError as exc:
            raise ForecastFetchError(f"invalid forecast time: {time_text!r}") from exc
        values[time][_PARAMETERS[name]] = _decimal(value_text)

    return [
        ForecastPoint(
            time=time,
            temperature_c=fields.get("temperature_c"),
            wind_speed_ms=fields.get("wind_speed_ms"),
            precipitation_mm=fields.get("precipitation_mm"),
        )
        for time, fields in sorted(values.items())
    ]


def _decimal(text: str | None) -> Decimal | None:
    """FMI marks missing values as NaN."""
    if text is None:
        return None
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        return None
    return None if value.is_nan() or math.isinf(value) else value


def make_fmi_client(base_url: str) -> httpx.Client:
    return httpx.Client(
        base_url=base_url,
        timeout=httpx.Timeout(20.0),
        headers={"User-Agent": "hetki/0.1"},
    )
