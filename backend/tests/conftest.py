import os
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.db.seed import seed_inventory
from app.db.session import build_engine, get_session
from app.main import create_app
from app.services.telemetry import NullTelemetry


@pytest.fixture(scope="session")
def database_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test")
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql" or not (parsed.database or "").endswith("_test"):
        pytest.fail(
            "TEST_DATABASE_URL must identify a dedicated PostgreSQL database ending in _test"
        )
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    engine = build_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(database_engine):
    # All fixture mutations are rolled back; the test database is never truncated.
    with database_engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection) as session:
            seed_inventory(session)
            yield session
        transaction.rollback()


@pytest.fixture()
def client(db_session):
    app = create_app(telemetry_sink=NullTelemetry(), settings=Settings(_env_file=None))

    def override_session():
        yield db_session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app) as client:
        yield client
