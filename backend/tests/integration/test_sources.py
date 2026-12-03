"""The YouTube link and pasted-lyrics flows."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.lyrics import pipeline
from app.main import create_app
from app.services import youtube
from tests.integration.conftest import Api

LINK = "https://youtu.be/dQw4w9WgXcQ"


def test_both_endpoints_need_a_signed_in_user(client):
    assert client.post("/api/v1/youtube/extract", json={"url": LINK}).status_code == 401
    body = {"target_language": "vi", "lyrics": "no cap"}
    assert client.post("/api/v1/lyrics/translate", json=body).status_code == 401


def test_extract_without_a_key_says_how_to_add_one(alice):
    response = alice.post("/youtube/extract", json={"url": LINK})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "youtube_not_configured"


def test_extract_rejects_other_links_before_anything_else(alice):
    response = alice.post(
        "/youtube/extract", json={"url": "https://evil.example/watch?v=dQw4w9WgXcQ"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_youtube_url"


def test_extract_returns_the_video(alice, monkeypatch):
    seen = {}

    def fake(link, key, client=None):
        seen.update(link=link, key=key)
        return {
            "video_id": "dQw4w9WgXcQ",
            "url": link,
            "title": "A song",
            "channel": "An artist",
            "thumbnail": None,
            "duration_seconds": 212,
            "published_at": None,
            "live": False,
        }

    monkeypatch.setattr(youtube, "extract", fake)
    alice.client.app.state.settings = alice.client.app.state.settings.model_copy(
        update={"youtube_api_key": SecretStr("key-123")}
    )
    response = alice.post("/youtube/extract", json={"url": LINK})
    assert response.status_code == 200
    assert response.json()["title"] == "A song"
    assert seen == {"link": LINK, "key": "key-123"}
    assert "key-123" not in response.text


@pytest.mark.parametrize(
    "body",
    [
        {"target_language": "vi"},
        {"target_language": "xx", "lyrics": "a"},
        {"target_language": "vi", "lyrics": " \n "},
        {"target_language": "vi", "lyrics": "a" * 12_001},
    ],
)
def test_translate_validates_the_request(alice, body):
    assert alice.post("/lyrics/translate", json=body).status_code == 422


def test_translate_without_a_key_still_explains_slang(alice):
    response = alice.post(
        "/lyrics/translate", json={"target_language": "vi", "lyrics": "no cap\nI'm finna dip"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["translation"] is None
    assert data["notice"] == "translation_not_configured"
    assert [s["text"] for s in data["segments"]] == ["no cap", "I'm finna dip"]
    assert {"no cap", "finna", "dip"} <= {m["term"] for m in data["dictionary"]}


def test_translate_returns_the_translation(alice, monkeypatch):
    def fake(segments, target, options, matches):
        return {
            "detected_language": "English",
            "summary": "s",
            "lines": ["x"] * len(segments),
            "missing_lines": 0,
            "slang": [],
            "model": "fake",
        }

    monkeypatch.setattr(pipeline, "translate", fake)
    data = alice.post(
        "/lyrics/translate", json={"target_language": "es", "lyrics": "no cap"}
    ).json()
    assert data["notice"] is None and data["translation"]["lines"] == ["x"]


def test_outside_calls_are_rate_limited(settings):
    limited = settings.model_copy(update={"external_calls_per_minute": 2})
    with TestClient(create_app(limited)) as client:
        user = Api(client, "carol@example.com")
        body = {"target_language": "vi", "lyrics": "no cap"}
        codes = [user.post("/lyrics/translate", json=body).status_code for _ in range(3)]
        assert codes == [200, 200, 429]


def test_song_search_needs_a_token_and_a_query(alice, client):
    assert client.get("/api/v1/lyrics/search?q=abc").status_code == 401
    assert alice.get("/lyrics/search?q=a").status_code == 422
    response = alice.get("/lyrics/search?q=abc")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "genius_not_configured"


def test_song_search_returns_links(alice, monkeypatch):
    from app.services import genius

    found = [{"title": "T", "artist": "A", "url": "https://genius.com/t"}]
    monkeypatch.setattr(genius, "search", lambda query, token, client=None: found)
    assert alice.get("/lyrics/search?q=abc").json() == found
