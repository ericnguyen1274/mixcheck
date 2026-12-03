"""Queries for analysis jobs and results, including the job queue."""

import uuid
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import AnalysisJob, AudioAnalysisResult, JobStatus, Track

ACTIVE = (JobStatus.QUEUED, JobStatus.RUNNING)


def get_owned(
    session: Session, user_id: uuid.UUID, job_id: uuid.UUID
) -> tuple[AnalysisJob, Track] | None:
    statement = (
        select(AnalysisJob, Track)
        .join(Track, Track.id == AnalysisJob.track_id)
        .where(AnalysisJob.id == job_id, Track.user_id == user_id)
    )
    row = session.execute(statement).first()
    return (row[0], row[1]) if row else None


def history(
    session: Session,
    user_id: uuid.UUID,
    track_id: uuid.UUID | None,
    status: str | None,
    limit: int,
    offset: int,
):
    conditions = [Track.user_id == user_id]
    if track_id:
        conditions.append(AnalysisJob.track_id == track_id)
    if status:
        conditions.append(AnalysisJob.status == status)
    base = select(AnalysisJob).join(Track, Track.id == AnalysisJob.track_id).where(*conditions)
    total = session.scalar(select(func.count()).select_from(base.subquery()))
    statement = (
        select(AnalysisJob, Track.title, AudioAnalysisResult)
        .join(Track, Track.id == AnalysisJob.track_id)
        .outerjoin(AudioAnalysisResult, AudioAnalysisResult.job_id == AnalysisJob.id)
        .where(*conditions)
        .order_by(AnalysisJob.created_at.desc(), AnalysisJob.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return session.execute(statement).all(), total or 0


def counts(session: Session, user_id: uuid.UUID) -> tuple[int, int]:
    """Return (tracks with a successful analysis, active jobs)."""
    statement = (
        select(
            func.count(func.distinct(AnalysisJob.track_id)).filter(
                AnalysisJob.status == JobStatus.SUCCEEDED
            ),
            func.count().filter(AnalysisJob.status.in_(ACTIVE)),
        )
        .select_from(AnalysisJob)
        .join(Track, Track.id == AnalysisJob.track_id)
        .where(Track.user_id == user_id)
    )
    analyzed, active = session.execute(statement).one()
    return analyzed, active


# The queue functions also serve LyricsJob, which has the same state columns.


def claim_next(session: Session, model=AnalysisJob):
    """Mark the oldest queued job as running. The caller commits."""
    statement = (
        select(model)
        .where(model.status == JobStatus.QUEUED)
        .order_by(model.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.scalar(statement)
    if job:
        job.status = JobStatus.RUNNING
        job.attempts += 1
        job.started_at = func.now()
        job.heartbeat_at = func.now()
    return job


def update_running(
    session: Session, job_id: uuid.UUID, attempt: int, model=AnalysisJob, /, **values
) -> bool:
    """Change a job only if this attempt still owns it."""
    statement = (
        update(model)
        .where(
            model.id == job_id,
            model.attempts == attempt,
            model.status == JobStatus.RUNNING,
        )
        .values(**values)
    )
    return session.execute(statement).rowcount == 1


def lock_stale(session: Session, stale_seconds: int, model=AnalysisJob) -> list:
    cutoff = func.now() - timedelta(seconds=stale_seconds)
    statement = (
        select(model)
        .where(model.status == JobStatus.RUNNING, model.heartbeat_at < cutoff)
        .with_for_update(skip_locked=True)
    )
    return list(session.scalars(statement))
