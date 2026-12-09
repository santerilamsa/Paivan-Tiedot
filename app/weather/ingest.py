import logging

from sqlalchemy.orm import Session, sessionmaker

from app.weather.provider import ForecastProvider
from app.weather.repository import upsert_forecast

logger = logging.getLogger(__name__)


def ingest_forecast(
    session_factory: sessionmaker[Session], provider: ForecastProvider, place: str
) -> int:
    """Fetch the latest forecast for `place` and store it. Returns the number of hours saved."""
    points = provider.fetch(place)
    with session_factory.begin() as session:
        saved = upsert_forecast(session, place, points)
    logger.info("Stored %d forecast hours for %s", saved, place)
    return saved
