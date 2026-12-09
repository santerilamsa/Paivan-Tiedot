import logging

from sqlalchemy.orm import Session, sessionmaker

from app.prices.provider import PriceProvider
from app.prices.repository import upsert_price_slots

logger = logging.getLogger(__name__)


def ingest_prices(
    session_factory: sessionmaker[Session], provider: PriceProvider, area: str
) -> int:
    """Fetch the latest prices for `area` and store them. Returns the number of slots saved."""
    points = provider.fetch(area)
    with session_factory.begin() as session:
        saved = upsert_price_slots(session, area, points)
    logger.info("Stored %d price slots for %s", saved, area)
    return saved
