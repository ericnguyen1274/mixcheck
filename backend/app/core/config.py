"""Application settings, read from environment variables (and a local .env file)."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from app.lyrics.types import Options

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DICTIONARY_FILE = "wiktionary-slang.sqlite3"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # The repository .env serves both Docker Compose and a locally run backend.
        # Real environment variables take precedence over the file.
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = ""

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr
    postgres_db: str = Field(min_length=1)
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=60)

    # Signs access and playback tokens. Generate with: openssl rand -hex 32
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=30, ge=1, le=1440)
    playback_url_seconds: int = Field(default=900, ge=30, le=3600)
    auth_attempts_per_minute: int = Field(default=10, ge=1)

    storage_dir: Path = REPOSITORY_ROOT / "storage"
    max_upload_bytes: int = Field(default=200 * 1024 * 1024, ge=1024)
    max_duration_seconds: int = Field(default=600, ge=1, le=3600)
    user_quota_bytes: int = Field(default=2 * 1024**3, ge=1024)

    worker_poll_seconds: float = Field(default=1.0, gt=0)
    worker_heartbeat_seconds: float = Field(default=5.0, gt=0)
    job_stale_seconds: int = Field(default=60, ge=10)
    job_timeout_seconds: int = Field(default=600, ge=10)
    job_max_attempts: int = Field(default=3, ge=1, le=10)

    # Speech-to-text, run locally. Larger models are more accurate, slower and use more memory.
    whisper_model: Literal["tiny", "base", "small", "medium", "large-v3-turbo"] = "small"
    lyrics_timeout_seconds: int = Field(default=3600, ge=60)
    # Translation is off without a key. A free Google AI Studio key is enough.
    gemini_api_key: SecretStr | None = None
    # Comma-separated; the next one is tried when a model is unavailable or out of quota.
    gemini_models: str = "gemini-3.6-flash,gemini-3.1-flash-lite"
    # Optional. Lets the YouTube link flow read a video's title, channel and length.
    youtube_api_key: SecretStr | None = None
    # Optional. Lets the Lyrics tab find a song's page on Genius (a link; no lyrics are fetched).
    genius_access_token: SecretStr | None = None
    # Requests per minute and user for features that spend an external quota.
    external_calls_per_minute: int = Field(default=10, ge=1)
    # Your own slang entries, and the dictionary built by app.lyrics.dictionary_import.
    custom_dictionary: Path = REPOSITORY_ROOT / "dictionaries" / "custom.csv"
    dictionary_dir: Path = REPOSITORY_ROOT / "storage" / "dictionaries"

    @property
    def lyrics_options(self) -> Options:
        key = self.gemini_api_key.get_secret_value().strip() if self.gemini_api_key else ""
        return Options(
            whisper_model=self.whisper_model,
            gemini_api_key=key or None,
            gemini_models=tuple(m.strip() for m in self.gemini_models.split(",") if m.strip()),
            custom_dictionary=self.custom_dictionary,
            dictionary_database=self.dictionary_dir / DICTIONARY_FILE,
        )

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_dictionary_database() -> Path:
    """Where the Wiktionary dictionary lives. Needs no database or login settings."""
    default = REPOSITORY_ROOT / "storage" / "dictionaries"
    return Path(os.environ.get("DICTIONARY_DIR") or default) / DICTIONARY_FILE
