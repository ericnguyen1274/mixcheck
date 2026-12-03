import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.models.analysis_result import AudioAnalysisResult
    from app.models.track import Track


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AnalysisJob(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        UniqueConstraint("id", "track_id", name="uq_analysis_jobs_id_track"),
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')", name="ck_jobs_status"
        ),
        CheckConstraint("attempts >= 0", name="ck_jobs_attempts"),
        CheckConstraint(
            "(status = 'queued' AND finished_at IS NULL) OR "
            "(status = 'running' AND finished_at IS NULL AND attempts > 0 "
            "AND started_at IS NOT NULL AND heartbeat_at IS NOT NULL) OR "
            "(status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)",
            name="ck_jobs_state",
        ),
        CheckConstraint(
            "(status = 'failed' AND error_code IS NOT NULL) OR "
            "(status <> 'failed' AND error_code IS NULL AND error_message IS NULL)",
            name="ck_jobs_error",
        ),
        Index("ix_jobs_track_created", "track_id", text("created_at DESC"), text("id DESC")),
        Index(
            "uq_jobs_one_active_per_track",
            "track_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
        Index("ix_jobs_queued", "created_at", postgresql_where=text("status = 'queued'")),
        Index(
            "ix_jobs_running_heartbeat",
            "heartbeat_at",
            postgresql_where=text("status = 'running'"),
        ),
    )

    track_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), server_default=text("'queued'"))
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    track: Mapped["Track"] = relationship(back_populates="jobs")
    result: Mapped["AudioAnalysisResult | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", passive_deletes=True
    )
