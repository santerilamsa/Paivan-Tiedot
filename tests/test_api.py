from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.prices.provider import PricePoint
from app.prices.repository import upsert_price_slots

DAY_START = datetime(2026, 12, 8, 22, 0, tzinfo=UTC)  # 2026-12-09 00:00 in Helsinki
SLOT = timedelta(minutes=15)


def store(session_factory: sessionmaker[Session], prices: list[str], start: datetime) -> None:
    points = [
        PricePoint(
            start=start + SLOT * i,
            duration_minutes=15,
            price_no_tax=Decimal(price),
            price_with_tax=Decimal(price),
        )
        for i, price in enumerate(prices)
    ]
    with session_factory.begin() as session:
        upsert_price_slots(session, "FI", points)


def test_prices_returns_local_day(client: TestClient, session_factory) -> None:
    # One slot before the local day, a full day of 96 slots, one slot after.
    store(session_factory, ["0.5"] + ["0.1"] * 96 + ["0.5"], DAY_START - SLOT)

    body = client.get("/prices", params={"date": "2026-12-09"}).json()

    assert body["date"] == "2026-12-09"
    assert body["unit"] == "EUR/kWh"
    assert len(body["slots"]) == 96
    assert body["slots"][0]["start"] == "2026-12-09T00:00:00+02:00"
    assert body["slots"][-1]["end"] == "2026-12-10T00:00:00+02:00"
    assert body["slots"][0]["price_with_tax"] == 0.1
    assert {slot["level"] for slot in body["slots"]} == {"normal"}  # a flat day


def test_prices_have_levels_relative_to_the_day(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.02", "0.10", "0.30"], DAY_START)

    body = client.get("/prices", params={"date": "2026-12-09"}).json()

    assert [slot["level"] for slot in body["slots"]] == ["cheap", "normal", "expensive"]


def test_upcoming_prices_start_from_the_running_slot(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    # An expensive evening that is already over must not make the night look dear.
    store(session_factory, ["0.40", "0.30", "0.08", "0.05", "0.03", "0.04"], DAY_START)
    now[0] = DAY_START + SLOT * 2 + timedelta(minutes=5)

    body = client.get("/prices/upcoming").json()

    assert [slot["start"] for slot in body["slots"]][:2] == [
        "2026-12-09T00:30:00+02:00",
        "2026-12-09T00:45:00+02:00",
    ]
    assert len(body["slots"]) == 4
    assert body["slots"][0]["level"] == "expensive"
    assert body["slots"][2]["level"] == "cheap"


def test_upcoming_prices_empty_without_data(client: TestClient) -> None:
    assert client.get("/prices/upcoming").json()["slots"] == []


def test_prices_defaults_to_today_in_local_time(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    store(session_factory, ["0.1"] * 4, DAY_START)
    now[0] = DAY_START + timedelta(minutes=30)  # 00:30 Helsinki, still 8 Dec in UTC

    body = client.get("/prices").json()

    assert body["date"] == "2026-12-09"
    assert len(body["slots"]) == 4


def test_prices_for_unpublished_day_is_empty(client: TestClient) -> None:
    response = client.get("/prices", params={"date": "2026-12-10"})

    assert response.status_code == 200
    assert response.json()["slots"] == []


def test_recommendation_finds_cheapest_upcoming_window(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    # Cheapest hour overall is the first one, but it is already in the past.
    store(session_factory, ["0"] * 4 + ["9"] * 4 + ["2"] * 4 + ["5"] * 4, DAY_START)
    now[0] = DAY_START + SLOT * 4

    body = client.get("/recommendations/laundry").json()

    assert body["activity"] == "laundry"
    assert body["duration_minutes"] == 60
    assert body["window"]["start"] == "2026-12-09T02:00:00+02:00"
    assert body["window"]["end"] == "2026-12-09T03:00:00+02:00"
    assert body["window"]["average_price"] == 2.0
    assert body["window"]["reference_average"] == 5.33333
    assert body["window"]["savings_percent"] == 62.5
    assert body["window"]["start_now_average"] == 9.0
    assert body["window"]["savings_vs_now_percent"] == 77.8
    # Laundry draws 1 kW for an hour.
    assert body["power_kw"] == 1.0
    assert body["window"]["estimated_cost_eur"] == 2.0
    assert body["window"]["start_now_cost_eur"] == 9.0
    assert body["window"]["savings_vs_now_eur"] == 7.0


def test_recommendation_without_enough_data_has_no_window(
    client: TestClient, session_factory
) -> None:
    store(session_factory, ["1"] * 8, DAY_START)

    body = client.get("/recommendations/ev-charging").json()

    assert body["duration_minutes"] == 240
    assert body["window"] is None


def test_all_recommendations_cover_every_activity(client: TestClient, session_factory) -> None:
    store(session_factory, ["1"] * 16, DAY_START)

    body = client.get("/recommendations").json()

    assert [r["activity"] for r in body] == [
        "laundry",
        "dishwasher",
        "oven",
        "sauna",
        "ev-charging",
    ]
    assert all(r["window"] is not None for r in body)


def test_dishwasher_and_oven_have_their_own_profiles(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.10"] * 8, DAY_START)

    dishwasher = client.get("/recommendations/dishwasher").json()
    oven = client.get("/recommendations/oven").json()

    assert (dishwasher["duration_minutes"], dishwasher["power_kw"]) == (120, 0.5)
    assert (oven["duration_minutes"], oven["power_kw"]) == (60, 1.5)
    assert oven["window"]["estimated_cost_eur"] == 0.15


def test_unknown_activity_is_rejected(client: TestClient) -> None:
    assert client.get("/recommendations/microwave").status_code == 422


def test_custom_duration_with_window_end(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    # Cheapest 45 min overall is at 03:00, but the run has to finish by 02:00.
    store(session_factory, ["5", "4", "3", "3", "3", "6", "6", "6", "1", "1", "1"], DAY_START)
    now[0] = DAY_START + timedelta(minutes=7)  # in the middle of the first slot

    body = client.get(
        "/recommendations/window",
        params={"duration_minutes": 45, "window_end": "2026-12-09T02:00:00"},
    ).json()

    assert body["activity"] is None
    assert body["duration_minutes"] == 45
    assert body["window_end"] == "2026-12-09T02:00:00+02:00"
    assert body["window"]["start"] == "2026-12-09T00:30:00+02:00"
    assert body["window"]["average_price"] == 3.0
    assert body["window"]["start_now_average"] == 4.0
    assert body["window"]["savings_vs_now_percent"] == 25.0
    assert body["power_kw"] is None
    assert body["window"]["estimated_cost_eur"] is None
    assert body["window"]["savings_vs_now_eur"] is None


def test_power_kw_gives_euro_estimates(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    store(session_factory, ["0.20", "0.10", "0.10"], DAY_START)

    body = client.get(
        "/recommendations/window", params={"duration_minutes": 30, "power_kw": "3"}
    ).json()

    # 3 kW for half an hour is 1.5 kWh.
    assert body["window"]["estimated_cost_eur"] == 0.15
    assert body["window"]["start_now_cost_eur"] == 0.23
    assert body["window"]["savings_vs_now_eur"] == 0.08


def test_power_kw_overrides_activity_default(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.10"] * 16, DAY_START)

    body = client.get("/recommendations/ev-charging", params={"power_kw": "3.7"}).json()

    assert body["power_kw"] == 3.7
    assert body["window"]["estimated_cost_eur"] == 1.48


def test_window_end_also_limits_activities(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    store(session_factory, ["1"] * 32, DAY_START)

    body = client.get(
        "/recommendations/ev-charging", params={"window_end": "2026-12-09T03:00:00+02:00"}
    ).json()

    assert body["window"] is None


def test_start_now_baseline_is_null_without_current_price(
    client: TestClient, session_factory, now: list[datetime]
) -> None:
    store(session_factory, ["1"] * 8, DAY_START + timedelta(hours=1))

    window = client.get("/recommendations/laundry").json()["window"]

    assert window["average_price"] == 1.0
    assert window["start_now_average"] is None
    assert window["savings_vs_now_percent"] is None


@pytest.mark.parametrize(
    "params",
    [
        {"duration_minutes": 50},
        {"duration_minutes": 0},
        {"duration_minutes": 60, "power_kw": "0"},
        {"duration_minutes": 60, "window_end": "2026-12-08T12:00:00+02:00"},
    ],
)
def test_invalid_window_parameters_are_rejected(client: TestClient, params: dict) -> None:
    assert client.get("/recommendations/window", params=params).status_code == 422


def test_preset_duration_can_be_changed(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.1"] * 16, DAY_START)

    body = client.get("/recommendations/laundry", params={"duration_minutes": 90}).json()

    assert body["duration_minutes"] == 90
    assert body["window"]["end"] == "2026-12-09T01:30:00+02:00"
    assert body["window"]["estimated_cost_eur"] == 0.15


def test_chosen_start_is_priced_against_the_cheapest(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.30"] * 4 + ["0.10"] * 4, DAY_START)

    body = client.get("/recommendations/laundry", params={"start_at": "2026-12-09T00:00:00"}).json()

    assert body["chosen"] == {
        "start": "2026-12-09T00:00:00+02:00",
        "end": "2026-12-09T01:00:00+02:00",
        "average_price": 0.3,
        "estimated_cost_eur": 0.3,
        "extra_vs_cheapest_eur": 0.2,
    }


def test_chosen_start_beyond_the_prices_is_empty(client: TestClient, session_factory) -> None:
    store(session_factory, ["0.1"] * 4, DAY_START)

    body = client.get("/recommendations/laundry", params={"start_at": "2026-12-09T00:30:00"}).json()

    assert body["chosen"] is None


def test_chosen_start_in_the_past_is_rejected(client: TestClient) -> None:
    params = {"start_at": "2026-12-08T22:00:00"}

    assert client.get("/recommendations/laundry", params=params).status_code == 422
