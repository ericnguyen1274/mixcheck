from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import User
from app.repositories import analyses, comparisons, tracks
from app.schemas.user import Limits, UserStats


def stats(session: Session, settings: Settings, user: User) -> UserStats:
    _, total = tracks.list_owned(session, user.id, 0, 0)
    analyzed, active = analyses.counts(session, user.id)
    return UserStats(
        track_count=total,
        analyzed_track_count=analyzed,
        active_job_count=active,
        comparison_count=comparisons.count(session, user.id),
        storage_bytes=tracks.storage_used(session, user.id),
        limits=Limits(
            max_upload_bytes=settings.max_upload_bytes,
            max_duration_seconds=settings.max_duration_seconds,
            quota_bytes=settings.user_quota_bytes,
        ),
    )
