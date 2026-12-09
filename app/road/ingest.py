import logging

from sqlalchemy.orm import Session, sessionmaker

from app.road.provider import RoadWeatherProvider
from app.road.repository import save_observation, upsert_road_forecast

logger = logging.getLogger(__name__)


def ingest_road_weather(
    session_factory: sessionmaker[Session],
    provider: RoadWeatherProvider,
    station: int,
    section: str,
) -> None:
    """Fetch the station's latest reading and the section's forecast, and store both."""
    observation = provider.fetch_observation(station)
    forecasts = provider.fetch_forecast(section)
    with session_factory.begin() as session:
        if observation is not None:
            save_observation(session, station, observation)
        upsert_road_forecast(session, section, forecasts)
    logger.info(
        "Stored road weather: station %d %s, %d forecast times",
        station,
        "read" if observation else "had no readings",
        len(forecasts),
    )
