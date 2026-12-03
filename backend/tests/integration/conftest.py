"""Real PostgreSQL fixtures. Each test gets databases of its own.

Skipped when PostgreSQL is unavailable, unless REQUIRE_DATABASE=1 (for CI).
"""

import os
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.database import build_engine, build_session_factory
from app.main import create_app
from app.workers.runner import Worker
from tests.fixtures import generate as g

BACKEND = Path(__file__).resolve().parents[2]


def unavailable(reason: str):
    if os.getenv("REQUIRE_DATABASE") == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def base_settings() -> Settings:
    try:
        return Settings(jwt_secret=os.getenv("JWT_SECRET") or "integration-secret-" + "x" * 32)
    except ValueError:
        unavailable("POSTGRES_* settings are not configured")


@pytest.fixture
def make_database(base_settings):
    admin = create_engine(base_settings.database_url, isolation_level="AUTOCOMMIT")
    try:
        admin.connect().close()
    except OperationalError:
        unavailable("PostgreSQL is not reachable")
    created = []

    def make():
        name = f"mixcheck_test_{uuid.uuid4().hex[:12]}"
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        created.append(name)
        return base_settings.database_url.set(database=name)

    yield make
    with admin.connect() as connection:
        for name in created:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()


def alembic_config(url) -> Config:
    config = Config(BACKEND / "alembic.ini")
    config.attributes["database_url"] = url
    return config


@pytest.fixture
def settings(make_database, base_settings, tmp_path) -> Settings:
    url = make_database()
    command.upgrade(alembic_config(url), "head")
    return base_settings.model_copy(
        update={
            "postgres_db": url.database,
            "storage_dir": tmp_path / "storage",
            "auth_attempts_per_minute": 1000,
            "worker_heartbeat_seconds": 0.2,
        }
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def sessions(settings):
    engine = build_engine(settings)
    yield build_session_factory(engine)
    engine.dispose()


@pytest.fixture
def worker(settings, sessions) -> Worker:
    return Worker(settings, sessions)


@pytest.fixture(scope="session")
def audio(tmp_path_factory) -> dict[str, bytes]:
    folder = tmp_path_factory.mktemp("audio")
    files = {
        "a.wav": g.demo_song(120, 57, True, 8),
        "b.flac": g.demo_song(92, 60, False, 10),
        "c.mp3": g.demo_song(140, 54, True, 8),
    }
    return {name: g.write(folder / name, data).read_bytes() for name, data in files.items()}


class Api:
    """A signed-in user."""

    def __init__(self, client: TestClient, email: str, password: str = "correct horse battery"):
        self.client, self.email, self.password = client, email, password
        body = {"email": email, "password": password, "display_name": "Tester"}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201
        self.login()

    def login(self) -> None:
        body = {"email": self.email, "password": self.password}
        token = self.client.post("/api/v1/auth/login", json=body).json()["access_token"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def request(self, method: str, path: str, **kwargs):
        return self.client.request(method, f"/api/v1{path}", headers=self.headers, **kwargs)

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def delete(self, path):
        return self.request("DELETE", path)

    def upload(self, name: str, data: bytes, title: str | None = None):
        form = {"title": title} if title else None
        return self.post("/tracks", files={"file": (name, data)}, data=form)


@pytest.fixture
def alice(client) -> Api:
    return Api(client, "alice@example.com")


@pytest.fixture
def bob(client) -> Api:
    return Api(client, "bob@example.com")
