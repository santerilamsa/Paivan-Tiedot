import logging
from datetime import date, timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.weather.climate import ClimateProvider
from app.weather.provider import ForecastProvider
from app.weather.repository import upsert_daily, upsert_forecast, upsert_normals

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


# Long enough to refill a month after a few weeks of downtime, well under FMI's one-year cap.
DAILY_LOOKBACK = timedelta(days=40)


def ingest_climate(
    session_factory: sessionmaker[Session], provider: ClimateProvider, station: int, today: date
) -> int:
    """Fetch the station's normals and its recent daily observations up to yesterday.
    Returns the number of days saved."""
    normals = provider.fetch_normals(station)
    days = provider.fetch_daily(station, today - DAILY_LOOKBACK, today - timedelta(days=1))
    with session_factory.begin() as session:
        upsert_normals(session, station, normals)
        saved = upsert_daily(session, station, days)
    logger.info("Stored %d observed days for station %d", saved, station)
    return saved
