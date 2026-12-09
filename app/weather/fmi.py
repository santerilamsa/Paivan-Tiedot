"""Shared plumbing for FMI's open data WFS "simple" stored queries."""

import math
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

import httpx
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

_NS = {"wfs": "http://www.opengis.net/wfs/2.0", "BsWfs": "http://xml.fmi.fi/schema/wfs/2.0"}


class FmiFetchError(Exception):
    pass


def request_simple(client: httpx.Client, query: str, params: dict[str, str | int]) -> bytes:
    """Run one stored query and return the raw XML."""
    try:
        response = client.get(
            "/wfs",
            params={
                "service": "WFS",
                "version": "2.0.0",
                "request": "getFeature",
                "storedquery_id": query,
                **params,
            },
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise FmiFetchError(f"FMI request failed: {exc}") from exc
    return response.content


def parse_simple(document: bytes, names: set[str]) -> dict[datetime, dict[str, Decimal | None]]:
    """Group a "simple" feature collection, one element per time and parameter, by time.
    Only parameters in `names` are kept; times are UTC."""
    try:
        root = ElementTree.fromstring(document)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise FmiFetchError(f"FMI returned invalid XML: {exc}") from exc

    if root.tag.endswith("ExceptionReport"):
        raise FmiFetchError("FMI rejected the query")

    values: dict[datetime, dict[str, Decimal | None]] = defaultdict(dict)
    for element in root.iterfind("wfs:member/BsWfs:BsWfsElement", _NS):
        time_text = element.findtext("BsWfs:Time", namespaces=_NS)
        name = element.findtext("BsWfs:ParameterName", namespaces=_NS)
        value_text = element.findtext("BsWfs:ParameterValue", namespaces=_NS)
        if time_text is None or name not in names:
            continue
        try:
            time = datetime.fromisoformat(time_text).astimezone(UTC)
        except ValueError as exc:
            raise FmiFetchError(f"invalid time from FMI: {time_text!r}") from exc
        values[time][name] = _decimal(value_text)
    return dict(sorted(values.items()))


def _decimal(text: str | None) -> Decimal | None:
    """FMI marks missing values as NaN."""
    if text is None:
        return None
    try:
        value = Decimal(text.strip())
    except InvalidOperation:
        return None
    return None if value.is_nan() or math.isinf(value) else value


def make_fmi_client(base_url: str) -> httpx.Client:
    return httpx.Client(
        base_url=base_url,
        timeout=httpx.Timeout(20.0),
        headers={"User-Agent": "hetki/0.1"},
    )
