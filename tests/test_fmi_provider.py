from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.weather.fmi import FmiFetchError
from app.weather.provider import FmiForecastProvider, PrecipitationType, parse_forecast


def element(time: str, name: str, value: str) -> str:
    return f"""
  <wfs:member>
    <BsWfs:BsWfsElement gml:id="x">
      <BsWfs:Location>
        <gml:Point srsDimension="2"><gml:pos>65.01236 25.46816 </gml:pos></gml:Point>
      </BsWfs:Location>
      <BsWfs:Time>{time}</BsWfs:Time>
      <BsWfs:ParameterName>{name}</BsWfs:ParameterName>
      <BsWfs:ParameterValue>{value}</BsWfs:ParameterValue>
    </BsWfs:BsWfsElement>
  </wfs:member>"""


def collection(*members: str) -> bytes:
    """Same shape as a real opendata.fmi.fi "simple" point forecast."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<wfs:FeatureCollection timeStamp="2026-12-09T17:46:33Z" numberReturned="{len(members)}"
    xmlns:wfs="http://www.opengis.net/wfs/2.0"
    xmlns:gml="http://www.opengis.net/gml/3.2"
    xmlns:BsWfs="http://xml.fmi.fi/schema/wfs/2.0">{"".join(members)}
</wfs:FeatureCollection>""".encode()


SAMPLE = collection(
    element("2026-12-09T18:00:00Z", "Temperature", "-4.38"),
    element("2026-12-09T18:00:00Z", "WindSpeedMS", "3.7"),
    element("2026-12-09T18:00:00Z", "Precipitation1h", "0.0"),
    element("2026-12-09T19:00:00Z", "Temperature", "-5.1"),
    element("2026-12-09T19:00:00Z", "WindSpeedMS", "NaN"),
    element("2026-12-09T19:00:00Z", "Precipitation1h", "0.2"),
)


def test_groups_parameters_into_hours() -> None:
    hours = parse_forecast(SAMPLE)

    assert [h.time for h in hours] == [
        datetime(2026, 12, 9, 18, tzinfo=UTC),
        datetime(2026, 12, 9, 19, tzinfo=UTC),
    ]
    assert hours[0].temperature_c == Decimal("-4.38")
    assert hours[0].wind_speed_ms == Decimal("3.7")
    assert hours[1].precipitation_mm == Decimal("0.2")


def test_nan_becomes_missing_value() -> None:
    assert parse_forecast(SAMPLE)[1].wind_speed_ms is None


@pytest.mark.parametrize(
    ("form", "potential", "expected"),
    [
        ("1.0", "3.0", PrecipitationType.RAIN),
        ("2.0", "2.0", PrecipitationType.SLEET),
        ("3.0", "3.0", PrecipitationType.SNOW),
        ("5.0", "5.0", PrecipitationType.FREEZING),
        ("NaN", "3.0", PrecipitationType.SNOW),
        ("NaN", "NaN", None),
        ("6.0", "6.0", None),
    ],
)
def test_reads_what_is_falling(
    form: str, potential: str, expected: PrecipitationType | None
) -> None:
    hour = "2026-12-09T18:00:00Z"
    document = collection(
        element(hour, "PrecipitationForm", form),
        element(hour, "PotentialPrecipitationForm", potential),
        element(hour, "FeelsLike", "-9.2"),
    )

    (point,) = parse_forecast(document)

    assert point.precipitation_type == expected
    assert point.feels_like_c == Decimal("-9.2")


def test_hours_are_sorted_even_if_fmi_is_not() -> None:
    hours = parse_forecast(
        collection(
            element("2026-12-09T19:00:00Z", "Temperature", "-5"),
            element("2026-12-09T18:00:00Z", "Temperature", "-4"),
        )
    )

    assert [h.temperature_c for h in hours] == [Decimal("-4"), Decimal("-5")]


def test_rejected_query_is_an_error() -> None:
    report = b"""<?xml version="1.0"?>
<ExceptionReport xmlns="http://www.opengis.net/ows/1.1">
  <Exception exceptionCode="InvalidParameterValue"/>
</ExceptionReport>"""

    with pytest.raises(FmiFetchError, match="rejected"):
        parse_forecast(report)


def test_invalid_xml_is_an_error() -> None:
    with pytest.raises(FmiFetchError, match="invalid XML"):
        parse_forecast(b"<not closed")


def test_entity_expansion_is_refused() -> None:
    bomb = b"""<?xml version="1.0"?>
<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>
<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0">&lol2;</wfs:FeatureCollection>"""

    with pytest.raises(FmiFetchError):
        parse_forecast(bomb)


def provider_returning(handler) -> FmiForecastProvider:
    client = httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(handler))
    return FmiForecastProvider(client)


def test_requests_hourly_point_forecast_for_place() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=SAMPLE)

    hours = provider_returning(handler).fetch("Oulu")

    assert len(hours) == 2
    params = seen[0].url.params
    assert seen[0].url.path == "/wfs"
    assert params["storedquery_id"] == "fmi::forecast::edited::weather::scandinavia::point::simple"
    assert params["place"] == "Oulu"
    assert params["parameters"] == (
        "Temperature,FeelsLike,WindSpeedMS,Precipitation1h,"
        "PrecipitationForm,PotentialPrecipitationForm"
    )
    assert params["timestep"] == "60"


def test_http_error_is_a_fetch_error() -> None:
    provider = provider_returning(lambda request: httpx.Response(503))

    with pytest.raises(FmiFetchError, match="FMI request failed"):
        provider.fetch("Oulu")
