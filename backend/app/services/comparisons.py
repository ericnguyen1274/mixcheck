"""Comparing two analysis results. Differences are calculated when read, never stored."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, UnprocessableError
from app.models import TrackComparison, User
from app.repositories import comparisons
from app.schemas.analysis import ResultOut
from app.schemas.comparison import ComparisonOut, ComparisonSummary
from app.services import analyses

COMPARED = (
    "bpm",
    "duration_seconds",
    "integrated_lufs",
    "rms_dbfs",
    "sample_peak_dbfs",
    "true_peak_dbtp",
    "spectral_centroid_hz",
    "spectral_bandwidth_hz",
    "zero_crossing_rate",
    "bass_ratio",
    "mid_ratio",
    "treble_ratio",
)


def differences(a: ResultOut, b: ResultOut) -> dict[str, float | None]:
    output = {}
    for name in COMPARED:
        left, right = getattr(a, name), getattr(b, name)
        output[name] = None if left is None or right is None else right - left
    return output


def _present(session: Session, user: User, comparison: TrackComparison) -> ComparisonOut:
    a = analyses.result(session, user, comparison.job_a_id)
    b = analyses.result(session, user, comparison.job_b_id)
    warnings = []
    if a.analyzer_version != b.analyzer_version:
        warnings.append("The results come from different analyzer versions.")
    if a.sample_rate_hz != b.sample_rate_hz:
        warnings.append("The files have different sample rates.")
    if "mp3" in " ".join(a.warnings + b.warnings).lower():
        warnings.append("A lossy file is involved, which affects peaks and high frequencies.")
    return ComparisonOut(
        id=comparison.id,
        created_at=comparison.created_at,
        a=a,
        b=b,
        differences=differences(a, b),
        warnings=warnings,
    )


def create(
    session: Session, user: User, job_a_id: uuid.UUID, job_b_id: uuid.UUID
) -> tuple[ComparisonOut, bool]:
    """Return the comparison and whether it is new."""
    _, track_a = analyses.get(session, user, job_a_id)
    _, track_b = analyses.get(session, user, job_b_id)
    if track_a.id == track_b.id:
        raise UnprocessableError("Choose two different tracks.", code="same_track")
    # Both must have results.
    analyses.result(session, user, job_a_id)
    analyses.result(session, user, job_b_id)

    existing = comparisons.find_pair(session, job_a_id, job_b_id)
    if existing:
        return _present(session, user, existing), False
    comparison = TrackComparison(
        user_id=user.id,
        track_a_id=track_a.id,
        job_a_id=job_a_id,
        track_b_id=track_b.id,
        job_b_id=job_b_id,
    )
    session.add(comparison)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        existing = comparisons.find_pair(session, job_a_id, job_b_id)
        if not existing:
            raise NotFoundError("Analysis not found.") from exc
        return _present(session, user, existing), False
    return _present(session, user, comparison), True


def _owned(session: Session, user: User, comparison_id: uuid.UUID) -> TrackComparison:
    comparison = comparisons.get_owned(session, user.id, comparison_id)
    if not comparison:
        raise NotFoundError("Comparison not found.")
    return comparison


def get(session: Session, user: User, comparison_id: uuid.UUID) -> ComparisonOut:
    return _present(session, user, _owned(session, user, comparison_id))


def history(session: Session, user: User, limit: int, offset: int):
    rows, total = comparisons.list_owned(session, user.id, limit, offset)
    items = [
        ComparisonSummary(
            id=item.id,
            created_at=item.created_at,
            job_a_id=item.job_a_id,
            job_b_id=item.job_b_id,
            track_a_title=title_a,
            track_b_title=title_b,
        )
        for item, title_a, title_b in rows
    ]
    return items, total


def delete(session: Session, user: User, comparison_id: uuid.UUID) -> None:
    session.delete(_owned(session, user, comparison_id))
    session.commit()
