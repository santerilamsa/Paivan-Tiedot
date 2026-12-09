import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_now, get_session
from app.config import Settings
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get("HETKI_TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        if os.environ.get("CI"):
            pytest.fail("HETKI_TEST_DATABASE_URL must be set in CI")
        pytest.skip("HETKI_TEST_DATABASE_URL not set")

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")

    engine = create_engine(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


TABLES = (
    "price_slots",
    "weather_forecasts",
    "weather_daily",
    "climate_normals",
    "road_observations",
    "road_forecasts",
)


@pytest.fixture
def session_factory(db_engine: Engine) -> Iterator[sessionmaker[Session]]:
    yield sessionmaker(bind=db_engine, expire_on_commit=False)
    with db_engine.begin() as connection:
        connection.execute(text("TRUNCATE " + ", ".join(TABLES)))


CLOCK_START = datetime(2026, 12, 8, 22, 0, tzinfo=UTC)  # 2026-12-09 00:00 in Helsinki


@pytest.fixture
def now() -> list[datetime]:
    """Mutable clock: tests set now[0] before calling the API."""
    return [CLOCK_START]


@pytest.fixture
def client(session_factory: sessionmaker[Session], now: list[datetime]) -> Iterator[TestClient]:
    app = create_app(Settings(scheduler_enabled=False))

    def session_override() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_now] = lambda: now[0]
    with TestClient(app) as test_client:
        yield test_client
