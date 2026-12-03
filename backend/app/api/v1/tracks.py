import uuid

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile

from app.api.deps import CurrentUser, PageDep, SessionDep, SettingsDep, StorageDep
from app.api.v1.responses import errors
from app.core.exceptions import UnprocessableError
from app.repositories import tracks as repository
from app.schemas.common import Page
from app.schemas.track import PlaybackUrl, TrackOut, TrackWithAnalysis
from app.services import tracks

router = APIRouter(prefix="/tracks", tags=["tracks"])

UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {
                        "file": {"type": "string", "format": "binary"},
                        "title": {"type": "string", "maxLength": 200},
                    },
                }
            }
        },
    }
}


@router.post(
    "",
    response_model=TrackOut,
    status_code=status.HTTP_201_CREATED,
    responses=errors(401, 413, 415, 422),
    openapi_extra=UPLOAD_BODY,
    summary="Upload an MP3, WAV or FLAC file",
)
async def upload(
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
):
    # The body is parsed here, after authentication, so strangers cannot upload files.
    async with request.form(max_files=1, max_fields=2) as form:
        file = form.get("file")
        title = form.get("title")
        if not isinstance(file, UploadFile) or not (title is None or isinstance(title, str)):
            raise UnprocessableError("Send one file in the 'file' field.", code="missing_file")
        return await run_in_threadpool(
            tracks.upload,
            session,
            settings,
            storage,
            user,
            file.file,
            file.filename or "",
            title,
        )


@router.get("", response_model=Page[TrackWithAnalysis], responses=errors(401, 422))
def list_tracks(user: CurrentUser, session: SessionDep, page: PageDep):
    items, total = repository.list_owned(session, user.id, page.limit, page.offset)
    return Page(
        items=tracks.with_analysis(session, list(items)),
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/{track_id}", response_model=TrackWithAnalysis, responses=errors(401, 404))
def get_track(track_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return tracks.with_analysis(session, [tracks.get(session, user, track_id)])[0]


@router.delete("/{track_id}", status_code=204, responses=errors(401, 404))
def delete_track(track_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep):
    tracks.delete(session, storage, user, track_id)
    return Response(status_code=204)


@router.post("/{track_id}/playback-url", response_model=PlaybackUrl, responses=errors(401, 404))
def playback_url(
    track_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    settings: SettingsDep,
):
    track = tracks.get(session, user, track_id)
    token = tracks.playback_token(settings, user, track)
    path = request.app.url_path_for("stream_audio", track_id=str(track.id))
    return PlaybackUrl(url=f"{path}?token={token}", expires_in=settings.playback_url_seconds)


@router.get(
    "/{track_id}/audio",
    name="stream_audio",
    response_class=FileResponse,
    responses={206: {"description": "Partial content"}, **errors(401, 404)},
    summary="Stream audio using a signed playback URL (supports Range requests)",
)
def stream_audio(
    track_id: uuid.UUID,
    session: SessionDep,
    settings: SettingsDep,
    storage: StorageDep,
    token: str = Query(max_length=2000),
):
    path, media_type = tracks.audio_for_token(session, settings, storage, track_id, token)
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
