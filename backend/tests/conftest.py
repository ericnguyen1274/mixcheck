import pytest

from app.core.config import Settings


@pytest.fixture
def unit_settings() -> Settings:
    """Points at a closed port, so unit tests never touch a real database."""
    return Settings(
        _env_file=None,
        app_env="test",
        postgres_host="127.0.0.1",
        postgres_port=1,
        postgres_user="nobody",
        postgres_password="unused",
        postgres_db="none",
        jwt_secret="unit-test-secret-" + "x" * 32,
        db_connect_timeout_seconds=1,
        cors_origins="http://localhost:5173",
    )
