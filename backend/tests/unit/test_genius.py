import httpx
import pytest

from app.core.exceptions import AppError
from app.services import genius


def hit(url="https://genius.com/a-song-lyrics", kind="song", **extra):
    return {
        "type": kind,
        "result": {
            "title": "A Song",
            "url": url,
            "primary_artist": {"name": "An Artist"},
            **extra,
        },
    }


def call(response, token="secret-token"):
    seen = []

    def handler(request):
        seen.append(request)
        if isinstance(response, Exception):
            raise response
        return response

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        return genius.search("a song", token, client), seen


def test_hits_are_links_only_and_only_to_genius():
    body = {
        "response": {
            "hits": [
                hit(),
                hit("https://evil.example/x"),
                hit("http://genius.com/x"),
                hit("https://genius.com.evil.example/x"),
                hit(kind="video"),
                hit("https://genius.com/other", lyrics="should not be copied"),
            ]
        }
    }
    found, [request] = call(httpx.Response(200, json=body))
    assert [h["url"] for h in found] == [
        "https://genius.com/a-song-lyrics",
        "https://genius.com/other",
    ]
    assert found[0] == {"title": "A Song", "artist": "An Artist", "url": found[0]["url"]}
    assert request.headers["authorization"] == "Bearer secret-token"
    assert "secret-token" not in str(request.url)
    assert request.url.params["q"] == "a song"


@pytest.mark.parametrize(
    "response,code",
    [
        (httpx.Response(401), "genius_auth_failed"),
        (httpx.Response(403), "genius_auth_failed"),
        (httpx.Response(500), "genius_unavailable"),
        (httpx.Response(200, text="not json"), "genius_unavailable"),
        (httpx.Response(200, json={"response": {"hits": [{"result": 5}]}}), "genius_unavailable"),
        (httpx.ConnectError("offline"), "genius_unavailable"),
    ],
)
def test_failures_have_codes(response, code):
    with pytest.raises(AppError) as raised:
        call(response)
    assert raised.value.code == code


@pytest.mark.parametrize(
    "token,code", [(None, "genius_not_configured"), ("khóa", "genius_auth_failed")]
)
def test_missing_or_unusable_token(token, code):
    with pytest.raises(AppError) as raised:
        genius.search("x", token)
    assert raised.value.code == code
