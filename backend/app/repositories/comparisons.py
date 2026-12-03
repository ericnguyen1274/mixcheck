import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.models import Track, TrackComparison


def get_owned(session: Session, user_id: uuid.UUID, comparison_id: uuid.UUID):
    statement = select(TrackComparison).where(
        TrackComparison.id == comparison_id, TrackComparison.user_id == user_id
    )
    return session.scalar(statement)


def find_pair(session: Session, job_a_id: uuid.UUID, job_b_id: uuid.UUID):
    statement = select(TrackComparison).where(
        TrackComparison.job_a_id == job_a_id, TrackComparison.job_b_id == job_b_id
    )
    return session.scalar(statement)


def count(session: Session, user_id: uuid.UUID) -> int:
    statement = select(func.count()).select_from(TrackComparison)
    return session.scalar(statement.where(TrackComparison.user_id == user_id)) or 0


def list_owned(session: Session, user_id: uuid.UUID, limit: int, offset: int):
    track_a, track_b = aliased(Track), aliased(Track)
    statement = (
        select(TrackComparison, track_a.title, track_b.title)
        .join(track_a, track_a.id == TrackComparison.track_a_id)
        .join(track_b, track_b.id == TrackComparison.track_b_id)
        .where(TrackComparison.user_id == user_id)
        .order_by(TrackComparison.created_at.desc(), TrackComparison.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return session.execute(statement).all(), count(session, user_id)
