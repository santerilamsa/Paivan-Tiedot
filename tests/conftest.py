import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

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


@pytest.fixture
def session_factory(db_engine: Engine) -> Iterator[sessionmaker[Session]]:
    yield sessionmaker(bind=db_engine, expire_on_commit=False)
    with db_engine.begin() as connection:
        connection.execute(text("TRUNCATE price_slots"))
