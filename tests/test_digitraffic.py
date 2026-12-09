from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.road.provider import (
    DigitrafficProvider,
    RoadCondition,
    RoadFetchError,
    StationWarning,
    Surface,
    parse_forecast,
    parse_observation,
)


def sensor(sensor_id: int, value: float, minute: int = 16) -> dict:
    return {
        "id": sensor_id,
        "value": value,
        "measuredTime": f"2026-12-09T19:{minute:02d}:39Z",
    }


STATION = {
    "id": 12069,
    "sensorValues": [
        sensor(1, -5.4),
        sensor(3, -4.5),
        sensor(27, 2.0),
        sensor(29, 0.0),
        sensor(127, 0.6),
        sensor(176, 0.82, minute=17),
        sensor(21, 98.0),
    ],
}

FORECAST = {
    "id": "00004_401_000_0",
    "forecasts": [
        {
            "time": "2026-12-09T18:54:00Z",
            "type": "OBSERVATION",
            "overallRoadCondition": "NORMAL_CONDITION",
            "roadTemperature": -6.0,
        },
        {
            "time": "2026-12-09T22:00:00Z",
            "type": "FORECAST",
            "overallRoadCondition": "POOR_CONDITION",
            "roadTemperature": -1.0,
            "temperature": 0.5,
            "forecastConditionReason": {"roadCondition": "FROST", "winterSlipperiness": True},
        },
        {
            "time": "2026-12-09T20:00:00Z",
            "type": "FORECAST",
            "overallRoadCondition": "NORMAL_CONDITION",
            "roadTemperature": -5.0,
            "temperature": -5.0,
        },
        {
            "time": "2026-12-10T06:00:00Z",
            "type": "FORECAST",
            "overallRoadCondition": "SOMETHING_NEW",
            "roadTemperature": None,
            "forecastConditionReason": {"frictionCondition": "VERY_SLIPPERY"},
        },
    ],
}


def test_reads_station_sensors() -> None:
    observation = parse_observation(STATION)

    assert observation is not None
    assert observation.measured_at == datetime(2026, 12, 9, 19, 17, 39, tzinfo=UTC)
    assert observation.air_c == Decimal("-5.4")
    assert observation.road_c == Decimal("-4.5")
    assert observation.frost_margin_c == Decimal("0.6")
    assert observation.friction == Decimal("0.82")
    assert observation.surface == Surface.MOIST
    assert observation.warning == StationWarning.OK


def test_station_without_friction_sensor() -> None:
    body = {"sensorValues": [s for s in STATION["sensorValues"] if s["id"] != 176]}

    observation = parse_observation(body)

    assert observation is not None
    assert observation.friction is None


def test_station_with_none_of_the_sensors() -> None:
    assert parse_observation({"sensorValues": [sensor(21, 98.0)]}) is None


def test_unknown_surface_code_is_left_out() -> None:
    body = {"sensorValues": [sensor(27, 42.0)]}

    observation = parse_observation(body)

    assert observation is not None
    assert observation.surface is None


def test_forecast_skips_the_observation_row_and_sorts() -> None:
    forecasts = parse_forecast(FORECAST)

    assert [f.time.hour for f in forecasts] == [20, 22, 6]
    poor = forecasts[1]
    assert poor.condition == RoadCondition.POOR
    assert poor.road_surface == "FROST"
    assert poor.slippery
    assert poor.road_c == Decimal("-1.0")
    assert not forecasts[0].slippery


def test_unknown_condition_and_friction_flag() -> None:
    last = parse_forecast(FORECAST)[-1]

    assert last.condition == RoadCondition.UNKNOWN
    assert last.slippery
    assert last.road_c is None


def test_malformed_body_is_an_error() -> None:
    with pytest.raises(RoadFetchError):
        parse_observation({"unexpected": []})
    with pytest.raises(RoadFetchError):
        parse_forecast({"forecasts": [{"type": "FORECAST"}]})


def test_requests_station_and_section_with_client_name() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = STATION if "stations" in request.url.path else FORECAST
        return httpx.Response(200, json=body)

    client = httpx.Client(
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
        headers={"Digitraffic-User": "test"},
    )
    provider = DigitrafficProvider(client)

    provider.fetch_observation(12069)
    provider.fetch_forecast("00004_401_000_0")

    assert [r.url.path for r in seen] == [
        "/api/weather/v1/stations/12069/data",
        "/api/weather/v1/forecast-sections-simple/00004_401_000_0/forecasts",
    ]


def test_http_error_is_a_fetch_error() -> None:
    client = httpx.Client(
        base_url="https://example.test",
        transport=httpx.MockTransport(lambda request: httpx.Response(503)),
    )

    with pytest.raises(RoadFetchError, match="Digitraffic request failed"):
        DigitrafficProvider(client).fetch_observation(12069)
