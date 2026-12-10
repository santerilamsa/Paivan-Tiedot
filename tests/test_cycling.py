from datetime import timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.road.provider import RoadCondition
from app.weather.provider import ForecastPoint
from app.weather.repository import upsert_forecast
from tests.conftest import CLOCK_START
from tests.test_road import ahead, ingest


def weather(factory: sessionmaker[Session], hour: int, temperature: str, wind: str) -> None:
    point = ForecastPoint(
        time=CLOCK_START + timedelta(hours=hour),
        temperature_c=Decimal(temperature),
        wind_speed_ms=Decimal(wind),
        precipitation_mm=Decimal("0"),
    )
    with factory.begin() as session:
        upsert_forecast(session, "Oulu", [point])


def test_judges_each_trip_by_weather_and_road(client: TestClient, session_factory) -> None:
    weather(session_factory, 8, "-12", "2")
    weather(session_factory, 16, "-3", "11")
    ingest(session_factory, None, [ahead(8, RoadCondition.EXTREMELY_POOR)])

    morning, evening = client.get("/cycling").json()["trips"]

    assert morning["at"] == "2026-12-09T08:00:00+02:00"
    assert morning["level"] == "slippery"
    assert morning["reasons"] == [
        {"concern": "slippery", "level": "slippery"},
        {"concern": "cold", "level": "caution"},
    ]
    assert evening["level"] == "slippery"
    assert evening["reasons"] == [{"concern": "wind", "level": "slippery"}]
    assert evening["road_known"] is False


def test_own_times_and_a_passed_time_means_tomorrow(
    client: TestClient, session_factory, now: list
) -> None:
    now[0] = CLOCK_START + timedelta(hours=10)
    weather(session_factory, 24 + 7, "0", "1")

    morning, evening = client.get("/cycling", params={"morning": "07:30"}).json()["trips"]

    assert morning["at"] == "2026-12-10T07:30:00+02:00"
    assert morning["level"] == "normal"
    assert evening["level"] is None
