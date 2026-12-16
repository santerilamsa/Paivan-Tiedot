from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.road.provider import RoadCondition
from app.road.slipperiness import Level
from app.travel.advice import Concern, Mode, advise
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


def point(temperature: str, wind: str = "0", rain: str = "0") -> ForecastPoint:
    return ForecastPoint(CLOCK_START, Decimal(temperature), Decimal(wind), Decimal(rain))


@pytest.mark.parametrize(
    ("mode", "weather_point", "expected"),
    [
        (Mode.CYCLING, point("-12"), Level.CAUTION),
        (Mode.WALKING, point("-12"), Level.NORMAL),
        (Mode.WALKING, point("-15"), Level.CAUTION),
        (Mode.DRIVING, point("-19"), Level.NORMAL),
        (Mode.DRIVING, point("-30"), Level.SLIPPERY),
        (Mode.DRIVING, point("0", wind="11"), Level.NORMAL),
        (Mode.DRIVING, point("0", rain="2"), Level.CAUTION),
        (Mode.WALKING, point("0", wind="14"), Level.SLIPPERY),
        (Mode.WALKING, point("0", rain="0.4"), Level.NORMAL),
    ],
)
def test_each_mode_has_its_own_limits(
    mode: Mode, weather_point: ForecastPoint, expected: Level
) -> None:
    assert advise(mode, weather_point, None).level == expected


@pytest.mark.parametrize("mode", list(Mode))
def test_a_slippery_road_concerns_every_mode(mode: Mode) -> None:
    advice = advise(mode, point("0"), Level.SLIPPERY)

    assert [r.concern for r in advice.reasons] == [Concern.SLIPPERY]


@pytest.mark.parametrize(("path", "level"), [("/driving", "normal"), ("/walking", "normal")])
def test_other_modes_have_their_own_routes(
    client: TestClient, session_factory, path: str, level: str
) -> None:
    weather(session_factory, 8, "-12", "2")

    morning, _ = client.get(path).json()["trips"]

    assert morning["level"] == level
