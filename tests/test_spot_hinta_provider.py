import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.prices.provider import PriceFetchError, SpotHintaProvider

# Same shape as a real api.spot-hinta.fi response (prices in EUR/kWh).
SAMPLE = """[
  {
    "Rank": 19,
    "DateTime": "2026-12-09T00:00:00+02:00",
    "PriceNoTax": 0.05243,
    "PriceWithTax": 0.06580
  },
  {
    "Rank": 20,
    "DateTime": "2026-12-09T00:15:00+02:00",
    "PriceNoTax": -0.00100,
    "PriceWithTax": -0.00100
  }
]"""


def provider_returning(handler) -> SpotHintaProvider:
    client = httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(handler))
    return SpotHintaProvider(client)


def test_requests_15_minute_prices_for_area() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text=SAMPLE)

    provider_returning(handler).fetch("FI")

    assert seen[0].url.path == "/TodayAndDayForward"
    assert seen[0].url.params["region"] == "FI"
    assert seen[0].url.params["priceResolution"] == "15"


def test_parses_rows_into_utc_and_exact_decimals() -> None:
    points = provider_returning(lambda _: httpx.Response(200, text=SAMPLE)).fetch("FI")

    assert len(points) == 2
    first = points[0]
    assert first.start == datetime(2026, 12, 8, 22, 0, tzinfo=UTC)
    assert first.duration_minutes == 15
    assert first.price_no_tax == Decimal("0.05243")
    assert first.price_with_tax == Decimal("0.06580")
    assert points[1].price_with_tax == Decimal("-0.00100")


def test_summer_time_offset_is_converted_to_utc() -> None:
    body = json.dumps(
        [{"DateTime": "2026-07-01T12:00:00+03:00", "PriceNoTax": 0.01, "PriceWithTax": 0.0125}]
    )
    points = provider_returning(lambda _: httpx.Response(200, text=body)).fetch("FI")

    assert points[0].start == datetime(2026, 7, 1, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500),
        httpx.Response(429),
        httpx.Response(200, text="not json"),
        httpx.Response(200, text='{"error": "nope"}'),
        httpx.Response(
            200, text='[{"DateTime": "2026-12-09T00:00:00", "PriceNoTax": 1, "PriceWithTax": 1}]'
        ),
        httpx.Response(200, text='[{"DateTime": "2026-12-09T00:00:00+02:00"}]'),
    ],
    ids=[
        "server-error",
        "rate-limited",
        "invalid-json",
        "not-a-list",
        "naive-time",
        "missing-price",
    ],
)
def test_bad_responses_raise_price_fetch_error(response: httpx.Response) -> None:
    with pytest.raises(PriceFetchError):
        provider_returning(lambda _: response).fetch("FI")


def test_network_error_raises_price_fetch_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    with pytest.raises(PriceFetchError):
        provider_returning(handler).fetch("FI")
