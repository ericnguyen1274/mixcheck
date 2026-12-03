"""Reads a YouTube video's public details through the YouTube Data API.

This returns information about the video only. Downloading its audio is not part of MixCheck:
the API does not allow it and YouTube's terms forbid it.
"""

import logging
import re
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import httpx

from app.core.exceptions import (
    AppError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)

logger = logging.getLogger(__name__)
API_URL = "https://www.googleapis.com/youtube/v3/videos"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
PATH_PREFIXES = {"shorts", "embed", "live", "v"}
DURATION = re.compile(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")
THUMBNAILS = ("maxres", "standard", "high", "medium", "default")


def parse_video_id(link: str) -> str:
    """The 11-character ID of a YouTube link, or an error. Nothing is fetched from the link."""
    try:
        url = urlparse(link.strip())
        host = (url.hostname or "").lower()
    except ValueError:
        host, url = "", None
    candidate = None
    if url and url.scheme in ("http", "https"):
        parts = [part for part in url.path.split("/") if part]
        if host == "youtu.be" and parts:
            candidate = parts[0]
        elif host in HOSTS and url.path.rstrip("/") == "/watch":
            candidate = (parse_qs(url.query).get("v") or [""])[0]
        elif host in HOSTS and len(parts) == 2 and parts[0] in PATH_PREFIXES:
            candidate = parts[1]
    if not candidate or not VIDEO_ID.fullmatch(candidate):
        raise UnprocessableError("Paste a link to one YouTube video.", code="invalid_youtube_url")
    return candidate


def parse_duration(value: str) -> int | None:
    """Seconds in an ISO 8601 duration such as PT4M13S. Live streams have none."""
    match = DURATION.fullmatch(value or "")
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    total = ((days * 24 + hours) * 60 + minutes) * 60 + seconds
    return total or None  # YouTube reports P0D for live streams


def _thumbnail(snippet: dict) -> str | None:
    thumbnails = snippet.get("thumbnails")
    for name in THUMBNAILS if isinstance(thumbnails, dict) else ():
        url = (thumbnails.get(name) or {}).get("url")
        # Only YouTube's own image host is allowed by the page's security policy.
        if isinstance(url, str) and url.startswith("https://i.ytimg.com/"):
            return url
    return None


def _text(value, limit: int) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def extract(link: str, api_key: str | None, client: httpx.Client | None = None) -> dict:
    video_id = parse_video_id(link)
    if not api_key:
        raise ServiceUnavailableError(
            "Add a YouTube API key to the .env file to read video details.",
            code="youtube_not_configured",
        )
    if not api_key.isascii() or not api_key.isprintable():
        raise ServiceUnavailableError(
            "The YouTube API key was rejected.", code="youtube_auth_failed"
        )
    own_client = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(15, connect=10))
    try:
        response = client.get(
            API_URL,
            params={"part": "snippet,contentDetails", "id": video_id},
            headers={"x-goog-api-key": api_key},
        )
    except httpx.HTTPError as exc:
        logger.warning("Could not reach the YouTube API: %s", type(exc).__name__)
        raise ServiceUnavailableError(
            "The YouTube API could not be reached.", code="youtube_unavailable"
        ) from exc
    finally:
        if own_client:
            client.close()
    if response.status_code != 200:
        logger.warning("YouTube API answered %s: %s", response.status_code, response.text[:300])
        text = response.text
        if "quotaExceeded" in text or "rateLimitExceeded" in text:
            raise ServiceUnavailableError(
                "The YouTube API quota is used up for today.", code="youtube_quota"
            )
        if response.status_code in (400, 401, 403):
            raise ServiceUnavailableError(
                "The YouTube API key was rejected, or YouTube Data API v3 is not enabled for it.",
                code="youtube_auth_failed",
            )
        raise ServiceUnavailableError(
            "The YouTube API could not be used right now.", code="youtube_unavailable"
        )
    try:
        item = (response.json().get("items") or [None])[0]
        if item is None:
            raise NotFoundError(
                "That video is private, removed or does not exist.", code="youtube_video_not_found"
            )
        snippet, details = item["snippet"], item.get("contentDetails", {})
        published = _text(snippet.get("publishedAt"), 40)
        if published:
            datetime.fromisoformat(published.replace("Z", "+00:00"))
        return {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "title": _text(snippet.get("title"), 300),
            "channel": _text(snippet.get("channelTitle"), 200),
            "thumbnail": _thumbnail(snippet),
            "duration_seconds": parse_duration(details.get("duration", "")),
            "published_at": published or None,
            "live": snippet.get("liveBroadcastContent") not in (None, "none"),
        }
    except AppError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        logger.warning("Unexpected YouTube API answer", exc_info=True)
        raise ServiceUnavailableError(
            "The YouTube API gave an answer MixCheck could not read.", code="youtube_unavailable"
        ) from exc
