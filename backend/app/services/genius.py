"""Finds a song's page on Genius through its official API.

The API returns song details and a link. MixCheck shows the link and does not copy lyrics from
the page: they belong to their rights holders and Genius's terms do not allow scraping them.
"""

import logging

import httpx

from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)
API_URL = "https://api.genius.com/search"
MAX_HITS = 8


def _text(value, limit: int) -> str:
    return value.strip()[:limit] if isinstance(value, str) else ""


def search(query: str, token: str | None, client: httpx.Client | None = None) -> list[dict]:
    if not token:
        raise ServiceUnavailableError(
            "Add a Genius access token to the .env file to search for songs.",
            code="genius_not_configured",
        )
    if not token.isascii() or not token.isprintable():
        raise ServiceUnavailableError("The Genius token was rejected.", code="genius_auth_failed")
    own_client = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(15, connect=10))
    try:
        response = client.get(
            API_URL, params={"q": query}, headers={"Authorization": f"Bearer {token}"}
        )
    except httpx.HTTPError as exc:
        logger.warning("Could not reach Genius: %s", type(exc).__name__)
        raise ServiceUnavailableError(
            "Genius could not be reached.", code="genius_unavailable"
        ) from exc
    finally:
        if own_client:
            client.close()
    if response.status_code in (401, 403):
        raise ServiceUnavailableError("The Genius token was rejected.", code="genius_auth_failed")
    if response.status_code != 200:
        logger.warning("Genius answered %s", response.status_code)
        raise ServiceUnavailableError(
            "Genius could not be used right now.", code="genius_unavailable"
        )
    try:
        hits = response.json()["response"]["hits"]
        found = []
        for hit in hits:
            song = hit["result"]
            url = _text(song.get("url"), 300)
            # Only links to Genius itself are passed on.
            if hit.get("type") != "song" or not url.startswith("https://genius.com/"):
                continue
            found.append(
                {
                    "title": _text(song.get("title"), 200),
                    "artist": _text((song.get("primary_artist") or {}).get("name"), 200),
                    "url": url,
                }
            )
        return found[:MAX_HITS]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        logger.warning("Unexpected Genius answer", exc_info=True)
        raise ServiceUnavailableError(
            "Genius gave an answer MixCheck could not read.", code="genius_unavailable"
        ) from exc
