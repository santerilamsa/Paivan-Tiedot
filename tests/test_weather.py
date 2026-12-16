from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.weather.climate import DailyObservation
from app.weather.ingest import ingest_climate, ingest_forecast
from app.weather.provider import ForecastPoint, PrecipitationType
from tests.conftest import CLOCK_START

HOUR = timedelta(hours=1)


def forecast(temperatures: list[str | None], start: datetime = CLOCK_START) -> list[ForecastPoint]:
    return [
        ForecastPoint(
            time=start + HOUR * i,
            temperature_c=None if t is None else Decimal(t),
            wind_speed_ms=Decimal("3.5"),
            precipitation_mm=Decimal("0"),
        )
        for i, t in enumerate(temperatures)
    ]


class FakeProvider:
    def __init__(self, points: list[ForecastPoint]) -> None:
        self.points = points
        self.places: list[str] = []

    def fetch(self, place: str) -> list[ForecastPoint]:
        self.places.append(place)
        return self.points


def test_newer_forecast_replaces_older(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    ingest_forecast(session_factory, FakeProvider(forecast(["-4", "-5"])), "Oulu")
    ingest_forecast(session_factory, FakeProvider(forecast(["-10", "-11", "-12"])), "Oulu")

    hours = client.get("/weather/forecast").json()["hours"]

    assert [h["temperature_c"] for h in hours] == [-10.0, -11.0, -12.0]


def test_forecast_starts_from_the_running_hour(
    client: TestClient, session_factory: sessionmaker[Session], now: list[datetime]
) -> None:
    ingest_forecast(session_factory, FakeProvider(forecast(["-1", "-2", "-3", "-4"])), "Oulu")
    now[0] = CLOCK_START + HOUR * 2 + timedelta(minutes=20)

    body = client.get("/weather/forecast").json()

    assert body["place"] == "Oulu"
    assert body["hours"][0]["time"] == "2026-12-09T02:00:00+02:00"
    assert [h["temperature_c"] for h in body["hours"]] == [-3.0, -4.0]
    assert body["hours"][0]["wind_speed_ms"] == 3.5


def test_missing_values_stay_null(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    ingest_forecast(session_factory, FakeProvider(forecast([None])), "Oulu")

    assert client.get("/weather/forecast").json()["hours"][0]["temperature_c"] is None


def test_precipitation_type_and_feels_like_are_stored(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    point = ForecastPoint(
        time=CLOCK_START,
        temperature_c=Decimal("-1"),
        wind_speed_ms=None,
        precipitation_mm=Decimal("0.4"),
        feels_like_c=Decimal("-6.55"),
        precipitation_type=PrecipitationType.SNOW,
    )
    ingest_forecast(session_factory, FakeProvider([point]), "Oulu")

    hour = client.get("/weather/forecast").json()["hours"][0]

    assert (hour["feels_like_c"], hour["precipitation_type"]) == (-6.55, "snow")


def test_other_places_are_not_returned(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    ingest_forecast(session_factory, FakeProvider(forecast(["20"])), "Helsinki")

    assert client.get("/weather/forecast").json()["hours"] == []


class FakeClimate:
    def __init__(self, days: list[DailyObservation], normals: dict[int, Decimal]) -> None:
        self.days = days
        self.normals = normals
        self.ranges: list[tuple[date, date]] = []

    def fetch_daily(self, station: int, start: date, end: date) -> list[DailyObservation]:
        self.ranges.append((start, end))
        return self.days

    def fetch_normals(self, station: int) -> dict[int, Decimal]:
        return self.normals


FLAT_NORMALS = {month: Decimal("-5.0") for month in range(1, 13)}


def day(d: date, mean: str | None) -> DailyObservation:
    return DailyObservation(
        day=d,
        mean_c=None if mean is None else Decimal(mean),
        min_c=None,
        max_c=None,
        precipitation_mm=None,
        snow_depth_cm=None,
    )


def test_history_compares_month_so_far_with_normal(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    # The clock says 2026-12-09 in Helsinki: the 1st to the 8th are observed.
    days = [day(date(2026, 11, 30), "-20"), day(date(2026, 12, 1), "-1.0")]
    days += [day(date(2026, 12, 2), "-3.0"), day(date(2026, 12, 3), None)]
    climate = FakeClimate(days, FLAT_NORMALS)

    ingest_climate(session_factory, climate, 101786, date(2026, 12, 9))
    body = client.get("/weather/history").json()

    assert climate.ranges == [(date(2026, 10, 30), date(2026, 12, 8))]
    assert body["station"] == "Oulun lentoasema"
    assert body["normal_period"] == "1991–2020"
    assert body["month"] == "2026-12-01"
    assert body["days_in_month"] == 31
    assert (body["mean_c"], body["normal_c"], body["anomaly_c"]) == (-2.0, -5.0, 3.0)
    assert body["days"] == [
        {"date": "2026-12-01", "mean_c": -1.0, "normal_c": -5.0, "anomaly_c": 4.0},
        {"date": "2026-12-02", "mean_c": -3.0, "normal_c": -5.0, "anomaly_c": 2.0},
    ]


def test_revised_day_replaces_the_old_value(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    today = date(2026, 12, 9)
    ingest_climate(
        session_factory, FakeClimate([day(date(2026, 12, 1), "-1")], FLAT_NORMALS), 101786, today
    )
    ingest_climate(
        session_factory, FakeClimate([day(date(2026, 12, 1), "-2")], FLAT_NORMALS), 101786, today
    )

    assert client.get("/weather/history").json()["mean_c"] == -2.0


def test_history_before_first_observation_has_no_averages(
    client: TestClient, session_factory: sessionmaker[Session], now: list[datetime]
) -> None:
    ingest_climate(session_factory, FakeClimate([], FLAT_NORMALS), 101786, date(2027, 1, 1))
    now[0] = datetime(2026, 12, 31, 23, 30, tzinfo=UTC)  # 1 January in Helsinki

    body = client.get("/weather/history").json()

    assert body["month"] == "2027-01-01"
    assert body["days"] == []
    assert body["mean_c"] is None
    assert body["anomaly_c"] is None


def test_history_without_normals_is_unavailable(client: TestClient) -> None:
    assert client.get("/weather/history").status_code == 503
