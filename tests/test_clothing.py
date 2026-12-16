from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.weather.clothing import Extra, Outfit, recommend
from app.weather.ingest import ingest_forecast
from app.weather.provider import ForecastPoint, PrecipitationType
from tests.conftest import CLOCK_START
from tests.test_weather import FakeProvider

HOUR = timedelta(hours=1)


def hour(
    feels: str | None,
    wind: str = "2",
    rain: str = "0",
    kind: PrecipitationType | None = PrecipitationType.RAIN,
    at: datetime = CLOCK_START,
    temperature: str | None = None,
) -> ForecastPoint:
    return ForecastPoint(
        time=at,
        temperature_c=None if temperature is None else Decimal(temperature),
        wind_speed_ms=Decimal(wind),
        precipitation_mm=Decimal(rain),
        feels_like_c=None if feels is None else Decimal(feels),
        precipitation_type=kind,
    )


@pytest.mark.parametrize(
    ("feels", "outfit"),
    [
        ("18", Outfit.SUMMER),
        ("17.9", Outfit.LIGHT),
        ("11.9", Outfit.MIDSEASON),
        ("3", Outfit.MIDSEASON),
        ("2.9", Outfit.WINTER),
        ("-7.1", Outfit.WARM_WINTER),
        ("-18.1", Outfit.ARCTIC),
    ],
)
def test_feels_like_picks_the_outfit(feels: str, outfit: Outfit) -> None:
    assert recommend([hour(feels)]).outfit == outfit


def test_the_coldest_hour_decides() -> None:
    advice = recommend([hour("5"), hour("-4"), hour("1")])

    assert advice.outfit == Outfit.WINTER
    assert (advice.feels_like_min_c, advice.feels_like_max_c) == (Decimal("-4"), Decimal("5"))


def test_temperature_stands_in_for_a_missing_feels_like() -> None:
    assert recommend([hour(None, temperature="-10")]).outfit == Outfit.WARM_WINTER
    assert recommend([hour(None)]) is None
    assert recommend([]) is None


def test_wind_matters_only_when_it_is_cool() -> None:
    assert recommend([hour("5", wind="7")]).extras == [Extra.WINDPROOF]
    assert recommend([hour("5", wind="6.9")]).extras == []
    assert recommend([hour("20", wind="12")]).extras == []


@pytest.mark.parametrize(
    ("kind", "amount", "extras"),
    [
        (PrecipitationType.RAIN, "0.2", []),
        (PrecipitationType.RAIN, "0.3", [Extra.WATERPROOF_SHOES]),
        (PrecipitationType.SLEET, "0.5", [Extra.RAINWEAR, Extra.WATERPROOF_SHOES]),
        (PrecipitationType.SNOW, "5", []),
        (PrecipitationType.FREEZING, "0.1", [Extra.GRIP]),
    ],
)
def test_what_falls_decides_the_extras(
    kind: PrecipitationType, amount: str, extras: list[Extra]
) -> None:
    assert recommend([hour("0", rain=amount, kind=kind)]).extras == extras


def at_local(hour_of_day: int, day: int = 9) -> datetime:
    """An hour in December 2026, given in Helsinki time."""
    return datetime(2026, 12, day, hour_of_day, tzinfo=UTC) - HOUR * 2


def store(session_factory: sessionmaker[Session], *points: ForecastPoint) -> None:
    ingest_forecast(session_factory, FakeProvider(list(points)), "Oulu")


def test_advice_covers_the_daytime_only(
    client: TestClient, session_factory: sessionmaker[Session], now: list[datetime]
) -> None:
    store(
        session_factory,
        hour("-25", at=at_local(6)),
        hour("-4", at=at_local(7)),
        hour("1", at=at_local(20), rain="1", kind=PrecipitationType.SLEET),
        hour("-25", at=at_local(21)),
    )
    now[0] = at_local(5)

    body = client.get("/weather/clothing").json()

    assert body == {
        "date": "2026-12-09",
        "outfit": "winter",
        "extras": ["rainwear", "waterproof_shoes"],
        "feels_like_min_c": -4.0,
        "feels_like_max_c": 1.0,
    }


def test_advice_skips_past_hours_and_turns_to_tomorrow_in_the_evening(
    client: TestClient, session_factory: sessionmaker[Session], now: list[datetime]
) -> None:
    store(
        session_factory,
        hour("-25", at=at_local(8)),
        hour("5", at=at_local(12)),
        hour("-10", at=at_local(8, day=10)),
    )
    now[0] = at_local(12) + timedelta(minutes=30)
    assert client.get("/weather/clothing").json()["outfit"] == "midseason"

    now[0] = at_local(21)
    body = client.get("/weather/clothing").json()
    assert (body["date"], body["outfit"]) == ("2026-12-10", "warm_winter")


def test_day_beyond_the_forecast_has_no_advice(client: TestClient) -> None:
    body = client.get("/weather/clothing", params={"day": str(date(2026, 12, 20))}).json()

    assert body["outfit"] is None
    assert body["extras"] == []
