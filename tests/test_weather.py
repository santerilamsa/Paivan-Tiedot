from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.weather.ingest import ingest_forecast
from app.weather.provider import ForecastPoint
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


def test_other_places_are_not_returned(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    ingest_forecast(session_factory, FakeProvider(forecast(["20"])), "Helsinki")

    assert client.get("/weather/forecast").json()["hours"] == []
