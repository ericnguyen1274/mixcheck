import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_password_is_escaped_and_hidden():
    settings = Settings(
        _env_file=None,
        postgres_user="u",
        postgres_password="p@ss:/word",
        postgres_db="d",
        jwt_secret="s" * 32,
    )
    assert settings.database_url.password == "p@ss:/word"
    assert "p%40ss%3A%2Fword" in settings.database_url.render_as_string(hide_password=False)
    assert "p@ss" not in str(settings.database_url)
    assert "p@ss" not in repr(settings)


def test_credentials_have_no_defaults(monkeypatch):
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_cors_origins_are_split(unit_settings):
    settings = unit_settings.model_copy(update={"cors_origins": " http://a.test, ,http://b.test"})
    assert settings.cors_origin_list == ["http://a.test", "http://b.test"]
