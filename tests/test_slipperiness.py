from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.road.provider import RoadCondition, RoadForecast, RoadObservation, StationWarning, Surface
from app.road.slipperiness import Level, Reason, assess

NOW = datetime(2026, 12, 9, 6, 0, tzinfo=UTC)

DRY = RoadObservation(
    measured_at=NOW - timedelta(minutes=5),
    air_c=Decimal("-5.4"),
    road_c=Decimal("-4.5"),
    frost_margin_c=Decimal("0.6"),
    friction=Decimal("0.82"),
    surface=Surface.DRY,
    warning=StationWarning.OK,
)


def forecast(hours: int, condition: RoadCondition, slippery: bool = False) -> RoadForecast:
    return RoadForecast(
        time=NOW + timedelta(hours=hours),
        condition=condition,
        road_c=Decimal("-3"),
        air_c=Decimal("-4"),
        road_surface=None,
        slippery=slippery,
    )


def reasons(observation: RoadObservation | None, forecasts=()) -> list[Reason]:
    return [f.reason for f in assess(observation, list(forecasts), NOW).findings]


def test_dry_cold_road_is_normal() -> None:
    result = assess(DRY, [forecast(2, RoadCondition.NORMAL)], NOW)

    assert result.level == Level.NORMAL
    assert result.findings == []
    assert result.observation_current


def test_ice_on_the_road_is_slippery() -> None:
    result = assess(replace(DRY, surface=Surface.ICE), [], NOW)

    assert result.level == Level.SLIPPERY
    assert reasons(replace(DRY, surface=Surface.ICE)) == [Reason.ICE]


def test_snow_slush_and_frost_call_for_caution() -> None:
    for surface, reason in [
        (Surface.SNOW, Reason.SNOW),
        (Surface.SLUSH, Reason.SLUSH),
        (Surface.FROST, Reason.FROST),
    ]:
        observation = replace(DRY, surface=surface)
        assert assess(observation, [], NOW).level == Level.CAUTION
        assert reasons(observation) == [reason]


def test_friction_thresholds() -> None:
    assert reasons(replace(DRY, friction=Decimal("0.6"))) == []
    assert reasons(replace(DRY, friction=Decimal("0.59"))) == [Reason.LOW_FRICTION]
    assert reasons(replace(DRY, friction=Decimal("0.39"))) == [Reason.VERY_LOW_FRICTION]
    assert assess(replace(DRY, friction=Decimal("0.3")), [], NOW).level == Level.SLIPPERY


def test_wet_road_near_freezing_is_a_risk_unless_salted() -> None:
    wet = replace(DRY, surface=Surface.WET, road_c=Decimal("-0.5"))

    assert reasons(wet) == [Reason.WET_NEAR_FREEZING]
    assert reasons(replace(wet, surface=Surface.WET_SALTED)) == []
    assert reasons(replace(wet, road_c=Decimal("2.0"))) == []
    assert reasons(replace(wet, road_c=Decimal("-8.0"))) == []


def test_frost_forms_when_road_is_below_frost_point() -> None:
    assert reasons(replace(DRY, frost_margin_c=Decimal("-0.3"))) == [Reason.FROST_FORMING]
    assert reasons(replace(DRY, frost_margin_c=Decimal("-0.3"), road_c=Decimal("1.5"))) == []


def test_station_warning_counts() -> None:
    assert reasons(replace(DRY, warning=StationWarning.CAUTION)) == [Reason.STATION_WARNING]
    assert assess(replace(DRY, warning=StationWarning.ALARM), [], NOW).level == Level.SLIPPERY
    assert reasons(replace(DRY, warning=StationWarning.RAIN)) == []


def test_missing_sensors_are_not_a_risk() -> None:
    blind = replace(DRY, road_c=None, friction=None, frost_margin_c=None, surface=None)

    assert assess(blind, [], NOW).level == Level.NORMAL


def test_stale_observation_is_ignored() -> None:
    old_ice = replace(DRY, surface=Surface.ICE, measured_at=NOW - timedelta(hours=2))
    result = assess(old_ice, [], NOW)

    assert result.level == Level.NORMAL
    assert not result.observation_current


def test_poor_forecast_within_six_hours_raises_the_level() -> None:
    result = assess(DRY, [forecast(4, RoadCondition.POOR), forecast(6, RoadCondition.POOR)], NOW)

    assert result.level == Level.CAUTION
    assert [(f.reason, f.at) for f in result.findings] == [
        (Reason.FORECAST_POOR, NOW + timedelta(hours=4))
    ]


def test_forecasts_beyond_six_hours_do_not_count_yet() -> None:
    assert assess(DRY, [forecast(12, RoadCondition.EXTREMELY_POOR)], NOW).level == Level.NORMAL


def test_very_poor_and_slippery_forecasts() -> None:
    result = assess(
        None,
        [
            forecast(2, RoadCondition.NORMAL, slippery=True),
            forecast(4, RoadCondition.EXTREMELY_POOR),
        ],
        NOW,
    )

    assert result.level == Level.SLIPPERY
    assert [f.reason for f in result.findings] == [
        Reason.FORECAST_SLIPPERY,
        Reason.FORECAST_VERY_POOR,
    ]
