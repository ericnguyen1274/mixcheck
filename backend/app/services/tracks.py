"""Uploading, listing, playing and deleting tracks."""

import hashlib
import logging
import uuid
from datetime import timedelta
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import Settings
from app.core.exceptions import (
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableError,
    UnsupportedMediaError,
)
from app.models import Track, User
from app.repositories import tracks, users
from app.schemas.analysis import JobOut
from app.schemas.track import TrackOut, TrackWithAnalysis
from app.services import auth, presenters
from app.utils.audio_validation import validate_audio
from app.utils.ffmpeg import FORMATS
from app.utils.storage import LocalStorage

logger = logging.getLogger(__name__)
PLAYBACK = "playback"
MEDIA_TYPES = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac"}
CHUNK = 1024 * 1024


def _printable(value: str, limit: int) -> str:
    return "".join(c for c in value if c.isprintable()).strip()[:limit].strip()


def _copy_limited(source: BinaryIO, target: Path, limit: int) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with open(target, "wb") as output:
        while chunk := source.read(CHUNK):
            size += len(chunk)
            if size > limit:
                raise PayloadTooLargeError(f"The file is larger than {limit // CHUNK} MB.")
            digest.update(chunk)
            output.write(chunk)
    if size == 0:
        raise UnprocessableError("The file is empty.", code="empty_file")
    return size, digest.hexdigest()


def upload(
    session: Session,
    settings: Settings,
    storage: LocalStorage,
    user: User,
    source: BinaryIO,
    filename: str,
    title: str | None,
) -> Track:
    # The client's name is only display text; it never becomes a path.
    name = _printable(PurePosixPath(filename.replace("\\", "/")).name, 255)
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in FORMATS:
        raise UnsupportedMediaError()
    user_id = user.id
    session.rollback()  # no open transaction while the file is decoded

    staged = storage.staging_path(f".{extension}")
    key = None
    try:
        size, digest = _copy_limited(source, staged, settings.max_upload_bytes)
        facts = validate_audio(staged, extension, settings.max_duration_seconds)

        users.lock(session, user_id)
        if tracks.storage_used(session, user_id) + size > settings.user_quota_bytes:
            raise PayloadTooLargeError(
                "This upload would exceed your storage quota.", code="quota_exceeded"
            )
        track_id = uuid.uuid4()
        key = f"audio/{user_id}/{track_id}.{facts.file_format}"
        storage.save(key, staged)
        track = Track(
            id=track_id,
            user_id=user_id,
            title=_printable(title or "", 200)
            or _printable(name.rsplit(".", 1)[0], 200)
            or "Track",
            original_filename=name,
            storage_key=key,
            file_format=facts.file_format,
            size_bytes=size,
            sha256=digest,
            duration_seconds=facts.duration_seconds,
            sample_rate_hz=facts.sample_rate_hz,
            channel_count=facts.channel_count,
        )
        session.add(track)
        session.commit()
    except Exception:
        session.rollback()
        if key:
            storage.delete(key)
        raise
    finally:
        staged.unlink(missing_ok=True)
    logger.info("Track uploaded: %s", track.id)
    return track


def get(session: Session, user: User, track_id: uuid.UUID) -> Track:
    track = tracks.get_owned(session, user.id, track_id)
    if not track:
        raise NotFoundError("Track not found.")
    return track


def with_analysis(session: Session, items: list[Track]) -> list[TrackWithAnalysis]:
    ids = [track.id for track in items]
    jobs = tracks.latest_jobs(session, ids)
    results = tracks.latest_results(session, ids)
    return [
        TrackWithAnalysis(
            **TrackOut.model_validate(track).model_dump(),
            latest_job=JobOut.model_validate(jobs[track.id]) if track.id in jobs else None,
            latest_result=presenters.summary(results[track.id]) if track.id in results else None,
        )
        for track in items
    ]


def delete(session: Session, storage: LocalStorage, user: User, track_id: uuid.UUID) -> None:
    track = get(session, user, track_id)
    # Lock the row so a worker cannot add an artifact between listing and deleting.
    session.refresh(track, with_for_update=True)
    keys = [track.storage_key, *tracks.storage_keys(session, track.id)]
    session.delete(track)
    session.commit()
    for key in keys:
        try:
            storage.delete(key)
        except OSError:
            # Unreachable now; the cleanup command removes it later.
            logger.exception("Could not delete a stored file")


def playback_token(settings: Settings, user: User, track: Track) -> str:
    return security.create_token(
        settings.jwt_secret.get_secret_value(),
        PLAYBACK,
        timedelta(seconds=settings.playback_url_seconds),
        sub=str(user.id),
        ver=user.token_version,
        trk=str(track.id),
    )


def audio_for_token(
    session: Session, settings: Settings, storage: LocalStorage, track_id: uuid.UUID, token: str
) -> tuple[Path, str]:
    claims = security.decode_token(settings.jwt_secret.get_secret_value(), token, PLAYBACK)
    user = auth.user_for_claims(session, claims["sub"], claims.get("ver"))
    if claims.get("trk") != str(track_id):
        raise NotFoundError("Track not found.")
    track = get(session, user, track_id)
    path = storage.local_path(track.storage_key)
    if not path.is_file():
        raise NotFoundError("The audio file is missing.")
    return path, MEDIA_TYPES[track.file_format]
