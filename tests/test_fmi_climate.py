from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.weather.climate import FmiClimateProvider, parse_daily, parse_normals
from app.weather.fmi import FmiFetchError
from tests.test_fmi_provider import collection, element

DAILY = collection(
    element("2026-12-01T00:00:00Z", "tday", "0.8"),
    element("2026-12-01T00:00:00Z", "tmin", "0.3"),
    element("2026-12-01T00:00:00Z", "tmax", "1.5"),
    element("2026-12-01T00:00:00Z", "rrday", "2.6"),
    element("2026-12-01T00:00:00Z", "snow", "7.0"),
    element("2026-12-01T00:00:00Z", "TG_PT12H_min", "NaN"),
    element("2026-12-02T00:00:00Z", "tday", "NaN"),
    element("2026-12-02T00:00:00Z", "rrday", "-1.0"),
    element("2026-12-02T00:00:00Z", "snow", "-1.0"),
)


def normals(months: range = range(1, 13)) -> bytes:
    return collection(*(element(f"1991-{m:02d}-01T00:00:00Z", "TAP1M", f"-{m}.5") for m in months))


def test_daily_values_by_date() -> None:
    days = parse_daily(DAILY)

    assert [d.day for d in days] == [date(2026, 12, 1), date(2026, 12, 2)]
    first = days[0]
    assert (first.mean_c, first.min_c, first.max_c) == (
        Decimal("0.8"),
        Decimal("0.3"),
        Decimal("1.5"),
    )
    assert first.precipitation_mm == Decimal("2.6")
    assert first.snow_depth_cm == Decimal("7.0")


def test_minus_one_means_none_at_all() -> None:
    second = parse_daily(DAILY)[1]

    assert second.mean_c is None
    assert second.precipitation_mm == Decimal("0")
    assert second.snow_depth_cm == Decimal("0")


def test_normals_by_calendar_month() -> None:
    result = parse_normals(normals())

    assert sorted(result) == list(range(1, 13))
    assert result[12] == Decimal("-12.5")


def test_incomplete_normals_are_an_error() -> None:
    with pytest.raises(FmiFetchError, match="expected 1–12"):
        parse_normals(normals(range(1, 12)))


def test_requests_station_data() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        query = request.url.params["storedquery_id"]
        return httpx.Response(200, content=DAILY if "daily" in query else normals())

    client = httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(handler))
    provider = FmiClimateProvider(client)

    provider.fetch_daily(101786, date(2026, 11, 1), date(2026, 12, 8))
    provider.fetch_normals(101786)

    daily, normal = (r.url.params for r in seen)
    assert daily["storedquery_id"] == "fmi::observations::weather::daily::simple"
    assert daily["fmisid"] == "101786"
    assert daily["parameters"] == "tday,tmin,tmax,rrday,snow"
    assert daily["starttime"] == "2026-11-01T00:00:00Z"
    assert daily["endtime"] == "2026-12-08T00:00:00Z"
    assert normal["storedquery_id"] == "fmi::observations::weather::monthly::30year::simple"
    assert normal["parameters"] == "TAP1M"
