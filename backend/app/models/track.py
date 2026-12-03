import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import FINITE_FLOAT, Base, Timestamps, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.models.analysis_job import AnalysisJob
    from app.models.user import User


class Track(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "tracks"
    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_tracks_storage_key"),
        UniqueConstraint("id", "user_id", name="uq_tracks_id_user"),
        CheckConstraint("btrim(title) <> ''", name="ck_tracks_title"),
        CheckConstraint("file_format IN ('mp3', 'wav', 'flac')", name="ck_tracks_format"),
        CheckConstraint("size_bytes > 0", name="ck_tracks_size"),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_tracks_sha256"),
        CheckConstraint("duration_seconds > 0", name="ck_tracks_duration"),
        CheckConstraint("sample_rate_hz BETWEEN 8000 AND 384000", name="ck_tracks_sample_rate"),
        CheckConstraint("channel_count BETWEEN 1 AND 8", name="ck_tracks_channels"),
        Index("ix_tracks_user_created", "user_id", text("created_at DESC"), text("id DESC")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    original_filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(512))
    file_format: Mapped[str] = mapped_column(String(4))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(CHAR(64))
    duration_seconds: Mapped[float] = mapped_column(FINITE_FLOAT)
    sample_rate_hz: Mapped[int] = mapped_column(Integer)
    channel_count: Mapped[int] = mapped_column(SmallInteger)

    user: Mapped["User"] = relationship(back_populates="tracks")
    jobs: Mapped[list["AnalysisJob"]] = relationship(
        back_populates="track", cascade="all, delete-orphan", passive_deletes=True
    )
