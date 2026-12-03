import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.api.deps import CurrentUser, SessionDep, SettingsDep
from app.api.v1.responses import errors
from app.schemas.lyrics import (
    LyricsJobOut,
    LyricsOut,
    LyricsRequest,
    LyricsTextRequest,
    LyricsTextResult,
    SongHit,
)
from app.services import genius, lyrics

router = APIRouter(tags=["lyrics"], responses=errors(401))


@router.post(
    "/tracks/{track_id}/lyrics",
    response_model=LyricsJobOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=errors(404, 409, 422),
    summary="Queue lyrics transcription and translation",
)
def start_lyrics(track_id: uuid.UUID, body: LyricsRequest, user: CurrentUser, session: SessionDep):
    return lyrics.start(session, user, track_id, body)


@router.get(
    "/tracks/{track_id}/lyrics",
    response_model=LyricsOut,
    responses=errors(404),
    summary="Lyrics, translation and slang notes",
)
def get_lyrics(track_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return lyrics.latest(session, user, track_id)


@router.post(
    "/lyrics/translate",
    response_model=LyricsTextResult,
    responses=errors(422, 429),
    summary="Translate lyrics you supply, with slang dictionary matches",
)
def translate_text(
    body: LyricsTextRequest, request: Request, user: CurrentUser, settings: SettingsDep
):
    """No audio needed. Waits for the answer, so it can take up to a minute."""
    request.app.state.external_limiter.check(f"translate:{user.id}")
    return lyrics.translate_text(body, settings.lyrics_options)


@router.get(
    "/lyrics/search",
    response_model=list[SongHit],
    responses=errors(429, 503),
    summary="Find a song's page on Genius (links only; no lyrics)",
)
def search_songs(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    request: Request,
    user: CurrentUser,
    settings: SettingsDep,
):
    request.app.state.external_limiter.check(f"genius:{user.id}")
    token = settings.genius_access_token
    return genius.search(q.strip(), token.get_secret_value().strip() if token else None)
