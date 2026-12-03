"""Analysis jobs: creating, reading, and the worker's side of their life cycle."""

import gzip
import json
import logging
import uuid

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analyzers.types import AnalysisOutput
from app.core.exceptions import ConflictError, NotFoundError
from app.models import AnalysisJob, AudioAnalysisResult, JobStatus, Track, User
from app.repositories import analyses
from app.schemas.analysis import HistoryItem, JobOut, ResultOut
from app.services import presenters, tracks
from app.utils.storage import LocalStorage

logger = logging.getLogger(__name__)

ERROR_MESSAGES = {
    "file_missing": "The audio file is missing from storage.",
    "decode_failed": "The audio could not be decoded.",
    "analysis_failed": "The analysis failed unexpectedly.",
    "timeout": "The analysis took too long and was stopped.",
    "worker_crashed": "The analysis process stopped unexpectedly.",
    "worker_lost": "The analysis was interrupted too many times.",
}


def start(session: Session, user: User, track_id: uuid.UUID) -> AnalysisJob:
    track = tracks.get(session, user, track_id)
    job = AnalysisJob(track_id=track.id)
    session.add(job)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if "uq_jobs_one_active_per_track" not in str(exc.orig):
            raise NotFoundError("Track not found.") from exc  # deleted meanwhile
        raise ConflictError(
            "This track is already being analyzed.", code="analysis_already_active"
        ) from exc
    return job


def get(session: Session, user: User, job_id: uuid.UUID) -> tuple[AnalysisJob, Track]:
    found = analyses.get_owned(session, user.id, job_id)
    if not found:
        raise NotFoundError("Analysis not found.")
    return found


def history(session: Session, user: User, track_id, status, limit: int, offset: int):
    rows, total = analyses.history(session, user.id, track_id, status, limit, offset)
    items = [
        HistoryItem(
            **JobOut.model_validate(job).model_dump(),
            track_title=title,
            summary=presenters.summary(result) if result else None,
        )
        for job, title, result in rows
    ]
    return items, total


def _finished(session: Session, user: User, job_id: uuid.UUID):
    job, track = get(session, user, job_id)
    if job.status == JobStatus.FAILED:
        raise ConflictError("This analysis failed, so it has no result.", code="analysis_failed")
    if job.result is None:
        raise ConflictError("The result is not ready yet.", code="result_not_ready")
    return job, track, job.result


def result(session: Session, user: User, job_id: uuid.UUID) -> ResultOut:
    job, track, stored = _finished(session, user, job_id)
    return presenters.result_out(track, job, stored)


def artifact(session: Session, storage: LocalStorage, user: User, job_id: uuid.UUID) -> bytes:
    """The gzip-compressed JSON used for charts."""
    _, _, stored = _finished(session, user, job_id)
    try:
        return storage.local_path(stored.artifact_storage_key).read_bytes()
    except FileNotFoundError as exc:
        raise NotFoundError("The visualization data is missing.") from exc


# Worker side ---------------------------------------------------------------------------


def claim(session: Session) -> tuple[uuid.UUID, int, str, str] | None:
    """Return (job id, attempt, audio key, format) for the next job."""
    job = analyses.claim_next(session)
    if not job:
        session.rollback()
        return None
    session.flush()
    claimed = (job.id, job.attempts, job.track.storage_key, job.track.file_format)
    session.commit()
    return claimed


def heartbeat(session: Session, job_id: uuid.UUID, attempt: int) -> bool:
    """False means the job was deleted or taken over, so the work should stop."""
    alive = analyses.update_running(session, job_id, attempt, heartbeat_at=func.now())
    session.commit()
    return alive


def complete(
    session: Session, storage: LocalStorage, job_id: uuid.UUID, attempt: int, output: AnalysisOutput
) -> bool:
    job = session.get(AnalysisJob, job_id)
    if not job:
        session.rollback()
        return False
    key = f"artifacts/{job.track_id}/{job_id}-{attempt}.json.gz"
    payload = json.dumps(output.artifact, separators=(",", ":"), allow_nan=False)
    storage.write_bytes(key, gzip.compress(payload.encode()))
    saved = False
    try:
        # Marking the job first locks its row and proves this attempt still owns it.
        saved = analyses.update_running(
            session, job_id, attempt, status=JobStatus.SUCCEEDED, finished_at=func.now()
        )
        if saved:
            session.add(
                AudioAnalysisResult(
                    job_id=job_id,
                    analyzer_version=output.analyzer_version,
                    parameters=output.parameters,
                    warnings=output.warnings,
                    artifact_storage_key=key,
                    **output.metrics,
                )
            )
        session.commit()
    except Exception:
        saved = False
        session.rollback()
        raise
    finally:
        if not saved:
            storage.delete(key)
    return saved


def fail(session: Session, job_id: uuid.UUID, attempt: int, code: str) -> None:
    analyses.update_running(
        session,
        job_id,
        attempt,
        status=JobStatus.FAILED,
        error_code=code,
        error_message=ERROR_MESSAGES[code],
        finished_at=func.now(),
    )
    session.commit()


def release(session: Session, job_id: uuid.UUID, attempt: int) -> None:
    """Put an unfinished job back in the queue, for example on shutdown."""
    analyses.update_running(session, job_id, attempt, status=JobStatus.QUEUED)
    session.commit()


def recover_stale(session: Session, stale_seconds: int, max_attempts: int) -> int:
    stale = analyses.lock_stale(session, stale_seconds)
    for job in stale:
        if job.attempts >= max_attempts:
            job.status = JobStatus.FAILED
            job.error_code = "worker_lost"
            job.error_message = ERROR_MESSAGES["worker_lost"]
            job.finished_at = func.now()
        else:
            job.status = JobStatus.QUEUED
        logger.warning("Recovered a stalled job", extra={"job_id": str(job.id)})
    session.commit()
    return len(stale)
