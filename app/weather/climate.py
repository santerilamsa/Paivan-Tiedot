"""Daily observations and 1991–2020 monthly normals from an FMI weather station."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

import httpx

from app.weather.fmi import FmiFetchError, parse_simple, request_simple

DAILY_QUERY = "fmi::observations::weather::daily::simple"
NORMALS_QUERY = "fmi::observations::weather::monthly::30year::simple"
NORMAL_PERIOD = "1991–2020"

_DAILY_PARAMETERS = ("tday", "tmin", "tmax", "rrday", "snow")
_NORMAL_PARAMETER = "TAP1M"


@dataclass(frozen=True, slots=True)
class DailyObservation:
    """One day's statistics at a station. A value the station did not record is None."""

    day: date
    mean_c: Decimal | None
    min_c: Decimal | None
    max_c: Decimal | None
    precipitation_mm: Decimal | None
    snow_depth_cm: Decimal | None


class ClimateProvider(Protocol):
    def fetch_daily(self, station: int, start: date, end: date) -> list[DailyObservation]: ...

    def fetch_normals(self, station: int) -> dict[int, Decimal]: ...


class FmiClimateProvider:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch_daily(self, station: int, start: date, end: date) -> list[DailyObservation]:
        """Days from `start` to `end`, both included. FMI allows about a year per request."""
        document = request_simple(
            self._client,
            DAILY_QUERY,
            {
                "fmisid": station,
                "parameters": ",".join(_DAILY_PARAMETERS),
                "starttime": f"{start.isoformat()}T00:00:00Z",
                "endtime": f"{end.isoformat()}T00:00:00Z",
            },
        )
        return parse_daily(document)

    def fetch_normals(self, station: int) -> dict[int, Decimal]:
        document = request_simple(
            self._client, NORMALS_QUERY, {"fmisid": station, "parameters": _NORMAL_PARAMETER}
        )
        return parse_normals(document)


def parse_daily(document: bytes) -> list[DailyObservation]:
    """FMI stamps each day at 00:00 UTC of that date."""
    return [
        DailyObservation(
            day=time.date(),
            mean_c=fields.get("tday"),
            min_c=fields.get("tmin"),
            max_c=fields.get("tmax"),
            precipitation_mm=_amount(fields.get("rrday")),
            snow_depth_cm=_amount(fields.get("snow")),
        )
        for time, fields in parse_simple(document, set(_DAILY_PARAMETERS)).items()
    ]


def parse_normals(document: bytes) -> dict[int, Decimal]:
    """Mean temperature per calendar month. FMI dates the normals in the period's first
    year, so only the month counts. All twelve months must be present."""
    normals = {
        time.month: value
        for time, fields in parse_simple(document, {_NORMAL_PARAMETER}).items()
        if (value := fields.get(_NORMAL_PARAMETER)) is not None
    }
    if sorted(normals) != list(range(1, 13)):
        raise FmiFetchError(f"FMI returned normals for months {sorted(normals)}, expected 1–12")
    return normals


def _amount(value: Decimal | None) -> Decimal | None:
    """FMI reports -1 for "none at all" (no rain, no snow on the ground)."""
    if value is None:
        return None
    return max(value, Decimal(0))
