from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, SettingsDep
from app.api.v1.responses import errors
from app.schemas.youtube import YoutubeRequest, YoutubeVideo
from app.services import youtube

router = APIRouter(prefix="/youtube", tags=["youtube"], responses=errors(401))


@router.post(
    "/extract",
    response_model=YoutubeVideo,
    responses=errors(404, 422, 429, 503),
    summary="Read a YouTube video's title, channel, length and thumbnail",
)
def extract(body: YoutubeRequest, request: Request, user: CurrentUser, settings: SettingsDep):
    """Details only. MixCheck does not download audio from YouTube."""
    request.app.state.external_limiter.check(f"youtube:{user.id}")
    key = settings.youtube_api_key.get_secret_value().strip() if settings.youtube_api_key else None
    return youtube.extract(body.url, key)
