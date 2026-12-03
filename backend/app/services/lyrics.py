"""Lyrics jobs: requests from the user and the worker's side of their life cycle."""

import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.lyrics.pipeline import process_lyrics
from app.lyrics.types import Options
from app.models import JobStatus, LyricsJob, User
from app.repositories import analyses as queue
from app.schemas.lyrics import (
    LyricsJobOut,
    LyricsOut,
    LyricsRequest,
    LyricsResult,
    LyricsTextRequest,
    LyricsTextResult,
)
from app.services import tracks

ERROR_MESSAGES = {
    "file_missing": "The audio file is missing from storage.",
    "decode_failed": "The audio could not be decoded.",
    "model_unavailable": "The speech model could not be loaded. The first use needs internet.",
    "lyrics_failed": "The lyrics could not be processed.",
    "timeout": "Processing the lyrics took too long and was stopped.",
    "worker_crashed": "The process stopped unexpectedly, possibly from too little memory.",
    "worker_lost": "Processing was interrupted too many times.",
}


def _latest(session: Session, track_id: uuid.UUID, *conditions) -> LyricsJob | None:
    statement = (
        select(LyricsJob)
        .where(LyricsJob.track_id == track_id, *conditions)
        .order_by(LyricsJob.created_at.desc(), LyricsJob.id.desc())
        .limit(1)
    )
    return session.scalar(statement)


def start(session: Session, user: User, track_id: uuid.UUID, request: LyricsRequest) -> LyricsJob:
    track = tracks.get(session, user, track_id)
    supplied = None
    if request.lyrics is not None:
        supplied = {
            "segments": [
                {"start": None, "end": None, "text": line} for line in request.lyrics.split("\n")
            ],
            "source": "user",
            "transcript_language": None,
            "speech_model": None,
        }
    elif not request.listen_again:
        # Translating into another language should not mean listening all over again.
        previous = _latest(session, track.id, LyricsJob.status == JobStatus.SUCCEEDED)
        if previous and previous.result["segments"]:
            keys = ("segments", "source", "transcript_language", "speech_model")
            supplied = {key: previous.result[key] for key in keys}
    job = LyricsJob(track_id=track.id, target_language=request.target_language, supplied=supplied)
    session.add(job)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if "uq_lyrics_jobs_one_active_per_track" not in str(exc.orig):
            raise NotFoundError("Track not found.") from exc  # deleted meanwhile
        raise ConflictError(
            "The lyrics of this track are already being processed.", code="lyrics_already_active"
        ) from exc
    return job


def latest(session: Session, user: User, track_id: uuid.UUID) -> LyricsOut:
    track = tracks.get(session, user, track_id)
    job = _latest(session, track.id)
    done = _latest(session, track.id, LyricsJob.status == JobStatus.SUCCEEDED)
    return LyricsOut(
        job=LyricsJobOut.model_validate(job) if job else None,
        result=LyricsResult(
            job_id=done.id,
            target_language=done.target_language,
            created_at=done.created_at,
            **done.result,
        )
        if done
        else None,
    )


# Worker side ---------------------------------------------------------------------------


def claim(session: Session):
    """Return (job id, attempt, audio key, format, target language, supplied words)."""
    job = queue.claim_next(session, LyricsJob)
    if not job:
        session.rollback()
        return None
    session.flush()
    claimed = (
        job.id,
        job.attempts,
        job.track.storage_key,
        job.track.file_format,
        job.target_language,
        job.supplied,
    )
    session.commit()
    return claimed


def heartbeat(session: Session, job_id: uuid.UUID, attempt: int) -> bool:
    alive = queue.update_running(session, job_id, attempt, LyricsJob, heartbeat_at=func.now())
    session.commit()
    return alive


def complete(session: Session, job_id: uuid.UUID, attempt: int, result: dict) -> bool:
    saved = queue.update_running(
        session,
        job_id,
        attempt,
        LyricsJob,
        status=JobStatus.SUCCEEDED,
        result=result,
        finished_at=func.now(),
    )
    session.commit()
    return saved


def fail(session: Session, job_id: uuid.UUID, attempt: int, code: str) -> None:
    queue.update_running(
        session,
        job_id,
        attempt,
        LyricsJob,
        status=JobStatus.FAILED,
        error_code=code,
        error_message=ERROR_MESSAGES[code],
        finished_at=func.now(),
    )
    session.commit()


def release(session: Session, job_id: uuid.UUID, attempt: int) -> None:
    queue.update_running(session, job_id, attempt, LyricsJob, status=JobStatus.QUEUED)
    session.commit()


def recover_stale(session: Session, stale_seconds: int, max_attempts: int) -> None:
    for job in queue.lock_stale(session, stale_seconds, LyricsJob):
        if job.attempts >= max_attempts:
            job.status = JobStatus.FAILED
            job.error_code = "worker_lost"
            job.error_message = ERROR_MESSAGES["worker_lost"]
            job.finished_at = func.now()
        else:
            job.status = JobStatus.QUEUED
    session.commit()


def translate_text(request: LyricsTextRequest, options: Options) -> LyricsTextResult:
    """Translate words the user supplied. The translation failure code goes in `notice`."""
    supplied = {
        "segments": [{"start": None, "end": None, "text": x} for x in request.lyrics.split("\n")],
        "source": "user",
        "transcript_language": None,
        "speech_model": None,
    }
    result = process_lyrics(Path("/nonexistent"), "wav", request.target_language, supplied, options)
    return LyricsTextResult(
        target_language=request.target_language,
        segments=result["segments"],
        dictionary=result["dictionary"],
        translation=result["translation"],
        notice=result["notice"],
    )
