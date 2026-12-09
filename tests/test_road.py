from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.road.ingest import ingest_road_weather
from app.road.provider import RoadCondition, RoadForecast, RoadObservation, StationWarning, Surface
from tests.conftest import CLOCK_START

STATION = 12069
SECTION = "00004_401_000_0"

READING = RoadObservation(
    measured_at=CLOCK_START - timedelta(minutes=4),
    air_c=Decimal("-5.4"),
    road_c=Decimal("-0.5"),
    frost_margin_c=Decimal("0.6"),
    friction=Decimal("0.82"),
    surface=Surface.WET,
    warning=StationWarning.OK,
)


def ahead(hours: int, condition: RoadCondition = RoadCondition.NORMAL) -> RoadForecast:
    return RoadForecast(
        time=CLOCK_START + timedelta(hours=hours),
        condition=condition,
        road_c=Decimal("-2"),
        air_c=Decimal("-3"),
        road_surface="DRY",
        slippery=False,
    )


class FakeRoad:
    def __init__(self, observation: RoadObservation | None, forecasts: list[RoadForecast]):
        self.observation = observation
        self.forecasts = forecasts

    def fetch_observation(self, station: int) -> RoadObservation | None:
        return self.observation

    def fetch_forecast(self, section: str) -> list[RoadForecast]:
        return self.forecasts


def ingest(factory: sessionmaker[Session], observation, forecasts) -> None:
    ingest_road_weather(factory, FakeRoad(observation, forecasts), STATION, SECTION)


def test_conditions_combine_station_and_forecast(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    ingest(session_factory, READING, [ahead(2), ahead(4, RoadCondition.POOR), ahead(12)])

    body = client.get("/road/conditions").json()

    assert body["station"] == "Tie 4, Lintula"
    assert body["section"] == "Vt 4 Oulu–Haukipudas"
    assert body["level"] == "caution"
    assert body["findings"] == [
        {"reason": "wet_near_freezing", "level": "caution", "at": None},
        {"reason": "forecast_poor", "level": "caution", "at": "2026-12-09T04:00:00+02:00"},
    ]
    assert body["observation"] == {
        "measured_at": "2026-12-08T23:56:00+02:00",
        "air_c": -5.4,
        "road_c": -0.5,
        "friction": 0.82,
        "surface": "wet",
        "current": True,
    }
    assert [(f["time"][11:16], f["level"]) for f in body["forecast"]] == [
        ("02:00", "normal"),
        ("04:00", "caution"),
        ("12:00", "normal"),
    ]


def test_latest_reading_wins_and_repeats_are_harmless(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    older = replace(READING, measured_at=READING.measured_at - timedelta(minutes=10))
    ingest(session_factory, older, [])
    ingest(session_factory, replace(READING, surface=Surface.DRY), [])
    ingest(session_factory, replace(READING, surface=Surface.DRY), [])

    body = client.get("/road/conditions").json()

    assert body["observation"]["surface"] == "dry"
    assert body["level"] == "normal"


def test_past_forecasts_are_dropped(
    client: TestClient, session_factory: sessionmaker[Session], now: list[datetime]
) -> None:
    ingest(session_factory, READING, [ahead(2), ahead(4)])
    now[0] = CLOCK_START + timedelta(hours=3)

    body = client.get("/road/conditions").json()

    assert [f["time"][11:16] for f in body["forecast"]] == ["04:00"]
    assert body["observation"]["current"] is False


def test_nothing_loaded_is_unavailable(client: TestClient) -> None:
    assert client.get("/road/conditions").status_code == 503
