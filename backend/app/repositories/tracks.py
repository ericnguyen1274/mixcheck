import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import AnalysisJob, AudioAnalysisResult, Track


def get_owned(session: Session, user_id: uuid.UUID, track_id: uuid.UUID) -> Track | None:
    return session.scalar(select(Track).where(Track.id == track_id, Track.user_id == user_id))


def list_owned(
    session: Session, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[Sequence[Track], int]:
    owned = Track.user_id == user_id
    total = session.scalar(select(func.count()).select_from(Track).where(owned))
    statement = (
        select(Track)
        .where(owned)
        .order_by(Track.created_at.desc(), Track.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return session.scalars(statement).all(), total or 0


def storage_used(session: Session, user_id: uuid.UUID) -> int:
    statement = select(func.coalesce(func.sum(Track.size_bytes), 0)).where(Track.user_id == user_id)
    return int(session.scalar(statement))


def latest_jobs(session: Session, track_ids: list[uuid.UUID]) -> dict[uuid.UUID, AnalysisJob]:
    statement = (
        select(AnalysisJob)
        .where(AnalysisJob.track_id.in_(track_ids))
        .ext(distinct_on(AnalysisJob.track_id))
        .order_by(AnalysisJob.track_id, AnalysisJob.created_at.desc(), AnalysisJob.id.desc())
    )
    return {job.track_id: job for job in session.scalars(statement)}


def latest_results(
    session: Session, track_ids: list[uuid.UUID]
) -> dict[uuid.UUID, AudioAnalysisResult]:
    statement = (
        select(AnalysisJob.track_id, AudioAnalysisResult)
        .join(AudioAnalysisResult, AudioAnalysisResult.job_id == AnalysisJob.id)
        .where(AnalysisJob.track_id.in_(track_ids))
        .ext(distinct_on(AnalysisJob.track_id))
        .order_by(AnalysisJob.track_id, AnalysisJob.created_at.desc(), AnalysisJob.id.desc())
    )
    return {track_id: result for track_id, result in session.execute(statement)}


def storage_keys(session: Session, track_id: uuid.UUID) -> list[str]:
    statement = (
        select(AudioAnalysisResult.artifact_storage_key)
        .join(AnalysisJob, AnalysisJob.id == AudioAnalysisResult.job_id)
        .where(AnalysisJob.track_id == track_id)
    )
    return list(session.scalars(statement))


def referenced_keys(session: Session) -> set[str]:
    audio = set(session.scalars(select(Track.storage_key)))
    return audio | set(session.scalars(select(AudioAnalysisResult.artifact_storage_key)))
