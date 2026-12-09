import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import Settings
from app.db import get_session_factory
from app.prices.ingest import ingest_prices
from app.prices.provider import PriceFetchError, SpotHintaProvider, make_spot_hinta_client
from app.road.ingest import ingest_road_weather
from app.road.provider import DigitrafficProvider, RoadFetchError, make_digitraffic_client
from app.weather.climate import FmiClimateProvider
from app.weather.fmi import FmiFetchError, make_fmi_client
from app.weather.ingest import ingest_climate, ingest_forecast
from app.weather.provider import FmiForecastProvider

logger = logging.getLogger(__name__)


def run_price_ingestion(settings: Settings) -> None:
    with make_spot_hinta_client(settings.spot_hinta_base_url) as client:
        try:
            ingest_prices(get_session_factory(), SpotHintaProvider(client), settings.price_area)
        except PriceFetchError:
            logger.exception("Price ingestion failed; retrying on the next run")


def run_forecast_ingestion(settings: Settings) -> None:
    with make_fmi_client(settings.fmi_base_url) as client:
        try:
            ingest_forecast(
                get_session_factory(), FmiForecastProvider(client), settings.weather_place
            )
        except FmiFetchError:
            logger.exception("Forecast ingestion failed; retrying on the next run")


def run_climate_ingestion(settings: Settings) -> None:
    today = datetime.now(ZoneInfo(settings.timezone)).date()
    with make_fmi_client(settings.fmi_base_url) as client:
        try:
            ingest_climate(
                get_session_factory(), FmiClimateProvider(client), settings.climate_station, today
            )
        except FmiFetchError:
            logger.exception("Climate ingestion failed; retrying on the next run")


def run_road_ingestion(settings: Settings) -> None:
    with make_digitraffic_client(settings.digitraffic_base_url) as client:
        try:
            ingest_road_weather(
                get_session_factory(),
                DigitrafficProvider(client),
                settings.road_station,
                settings.road_section,
            )
        except RoadFetchError:
            logger.exception("Road weather ingestion failed; retrying on the next run")


def build_scheduler(settings: Settings) -> BackgroundScheduler:
    tz = ZoneInfo(settings.timezone)
    scheduler = BackgroundScheduler(timezone=tz)
    # Tomorrow's prices are published around 14:00 Finnish time; an hourly run
    # picks them up soon after and fills any gaps left by failed runs.
    scheduler.add_job(
        run_price_ingestion,
        CronTrigger(minute=7, timezone=tz),
        args=[settings],
        id="ingest_prices",
        next_run_time=datetime.now(tz),
        max_instances=1,
        coalesce=True,
    )
    # FMI refreshes its forecast several times a day; hourly keeps the chart current.
    scheduler.add_job(
        run_forecast_ingestion,
        CronTrigger(minute=17, timezone=tz),
        args=[settings],
        id="ingest_forecast",
        next_run_time=datetime.now(tz),
        max_instances=1,
        coalesce=True,
    )
    # Yesterday's daily statistics appear in the morning; the afternoon run catches late ones.
    scheduler.add_job(
        run_climate_ingestion,
        CronTrigger(hour="7,13", minute=40, timezone=tz),
        args=[settings],
        id="ingest_climate",
        next_run_time=datetime.now(tz),
        max_instances=1,
        coalesce=True,
    )
    # Stations report every few minutes; slipperiness can change within the hour.
    scheduler.add_job(
        run_road_ingestion,
        CronTrigger(minute="*/10", timezone=tz),
        args=[settings],
        id="ingest_road_weather",
        next_run_time=datetime.now(tz),
        max_instances=1,
        coalesce=True,
    )
    return scheduler
