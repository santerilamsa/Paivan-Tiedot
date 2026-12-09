from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Protocol

import httpx


@dataclass(frozen=True, slots=True)
class PricePoint:
    """A spot price for one period. `start` is timezone-aware UTC, prices are EUR/kWh."""

    start: datetime
    duration_minutes: int
    price_no_tax: Decimal
    price_with_tax: Decimal


class PriceFetchError(Exception):
    pass


class PriceProvider(Protocol):
    def fetch(self, area: str) -> list[PricePoint]: ...


class SpotHintaProvider:
    """Today's and tomorrow's prices from api.spot-hinta.fi in 15-minute resolution."""

    RESOLUTION_MINUTES = 15

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def fetch(self, area: str) -> list[PricePoint]:
        try:
            response = self._client.get(
                "/TodayAndDayForward",
                params={"region": area, "priceResolution": self.RESOLUTION_MINUTES},
            )
            response.raise_for_status()
            rows = response.json(parse_float=Decimal)
        except (httpx.HTTPError, ValueError) as exc:
            raise PriceFetchError(f"spot-hinta.fi request failed: {exc}") from exc

        if not isinstance(rows, list):
            raise PriceFetchError("spot-hinta.fi returned an unexpected payload")
        return [self._parse_row(row) for row in rows]

    def _parse_row(self, row: dict[str, Any]) -> PricePoint:
        try:
            start = datetime.fromisoformat(row["DateTime"])
            price_no_tax = Decimal(str(row["PriceNoTax"]))
            price_with_tax = Decimal(str(row["PriceWithTax"]))
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise PriceFetchError(f"invalid price row: {row!r}") from exc

        if start.tzinfo is None:
            raise PriceFetchError(f"price timestamp has no UTC offset: {row['DateTime']!r}")

        return PricePoint(
            start=start.astimezone(UTC),
            duration_minutes=self.RESOLUTION_MINUTES,
            price_no_tax=price_no_tax,
            price_with_tax=price_with_tax,
        )


def make_spot_hinta_client(base_url: str) -> httpx.Client:
    return httpx.Client(
        base_url=base_url,
        timeout=httpx.Timeout(10.0),
        headers={"Accept": "application/json", "User-Agent": "hetki/0.1"},
    )
