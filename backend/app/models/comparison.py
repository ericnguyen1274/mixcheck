import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, UUIDPrimaryKey


def _cascade(columns: list[str], targets: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(columns, targets, name=name, ondelete="CASCADE")


def _side_constraints(side: str) -> tuple[ForeignKeyConstraint, ...]:
    track, job = f"track_{side}_id", f"job_{side}_id"
    return (
        # The track belongs to the comparison's owner.
        _cascade([track, "user_id"], ["tracks.id", "tracks.user_id"], f"fk_cmp_track_{side}_owner"),
        # The job belongs to the track.
        _cascade(
            [job, track],
            ["analysis_jobs.id", "analysis_jobs.track_id"],
            f"fk_cmp_job_{side}_track",
        ),
        # The job has a result.
        _cascade([job], ["audio_analysis_results.job_id"], f"fk_cmp_result_{side}"),
    )


class TrackComparison(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "track_comparisons"
    __table_args__ = (
        *_side_constraints("a"),
        *_side_constraints("b"),
        CheckConstraint("track_a_id <> track_b_id", name="ck_cmp_distinct_tracks"),
        UniqueConstraint("job_a_id", "job_b_id", name="uq_cmp_pair"),
        Index("ix_cmp_user_created", "user_id", text("created_at DESC"), text("id DESC")),
        Index("ix_cmp_track_a", "track_a_id"),
        Index("ix_cmp_track_b", "track_b_id"),
        Index("ix_cmp_job_b", "job_b_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    track_a_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    job_a_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    track_b_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    job_b_id: Mapped[uuid.UUID] = mapped_column(Uuid)
