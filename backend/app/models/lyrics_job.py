import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPrimaryKey
from app.models.track import Track


class LyricsJob(UUIDPrimaryKey, Timestamps, Base):
    """A request to transcribe and translate a track, and its outcome."""

    __tablename__ = "lyrics_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ck_lyrics_jobs_status",
        ),
        CheckConstraint("attempts >= 0", name="ck_lyrics_jobs_attempts"),
        CheckConstraint(
            "(status = 'queued' AND finished_at IS NULL) OR "
            "(status = 'running' AND finished_at IS NULL AND attempts > 0 "
            "AND started_at IS NOT NULL AND heartbeat_at IS NOT NULL) OR "
            "(status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)",
            name="ck_lyrics_jobs_state",
        ),
        CheckConstraint(
            "(status = 'failed' AND error_code IS NOT NULL) OR "
            "(status <> 'failed' AND error_code IS NULL AND error_message IS NULL)",
            name="ck_lyrics_jobs_error",
        ),
        CheckConstraint(
            "(status = 'succeeded') = (result IS NOT NULL)", name="ck_lyrics_jobs_result"
        ),
        Index("ix_lyrics_jobs_track_created", "track_id", text("created_at DESC")),
        Index(
            "uq_lyrics_jobs_one_active_per_track",
            "track_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
        Index("ix_lyrics_jobs_queued", "created_at", postgresql_where=text("status = 'queued'")),
        Index(
            "ix_lyrics_jobs_running_heartbeat",
            "heartbeat_at",
            postgresql_where=text("status = 'running'"),
        ),
    )

    track_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"))
    target_language: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), server_default=text("'queued'"))
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(500))
    # Words to translate instead of listening to the audio.
    supplied: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    track: Mapped[Track] = relationship()
