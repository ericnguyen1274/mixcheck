import httpx
import pytest

from app.core.exceptions import AppError
from app.services import youtube
from app.services.youtube import parse_duration, parse_video_id

ID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "link",
    [
        f"https://www.youtube.com/watch?v={ID}",
        f"https://youtube.com/watch?v={ID}&t=10s&list=x",
        f"https://m.youtube.com/watch?v={ID}",
        f"https://music.youtube.com/watch?v={ID}",
        f"https://youtu.be/{ID}?si=abc",
        f"https://www.youtube.com/shorts/{ID}",
        f"https://www.youtube.com/embed/{ID}",
        f"  https://www.youtube.com/live/{ID}  ",
    ],
)
def test_video_ids_are_read_from_links(link):
    assert parse_video_id(link) == ID


@pytest.mark.parametrize(
    "link",
    [
        "",
        "dQw4w9WgXcQ",
        "ftp://youtube.com/watch?v=" + ID,
        f"https://evil.example/watch?v={ID}",
        f"https://youtube.com.evil.example/watch?v={ID}",
        f"https://evil.example/?u=https://youtube.com/watch?v={ID}",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch?v=" + ID + "x",
        "https://www.youtube.com/playlist?list=abc",
        "https://www.youtube.com/@channel",
        "http://[::1",
    ],
)
def test_other_links_are_rejected(link):
    with pytest.raises(AppError) as raised:
        parse_video_id(link)
    assert raised.value.code == "invalid_youtube_url"


@pytest.mark.parametrize(
    "value,seconds",
    [
        ("PT4M13S", 253),
        ("PT1H", 3600),
        ("P1DT1S", 86401),
        ("PT0S", None),
        ("P0D", None),
        ("", None),
    ],
)
def test_durations(value, seconds):
    assert parse_duration(value) == seconds


def video(**snippet):
    base = {
        "title": "A song",
        "channelTitle": "An artist",
        "publishedAt": "2024-01-02T03:04:05Z",
        "thumbnails": {
            "high": {"url": "https://i.ytimg.com/vi/x/hq.jpg"},
            "default": {"url": "https://evil.example/x.jpg"},
        },
    }
    return {"items": [{"snippet": {**base, **snippet}, "contentDetails": {"duration": "PT3M"}}]}


def call(response, key="secret-key"):
    seen = []

    def handler(request):
        seen.append(request)
        if isinstance(response, Exception):
            raise response
        return response

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        try:
            return youtube.extract(f"https://youtu.be/{ID}", key, client), seen
        finally:
            assert all("secret-key" not in str(r.url) for r in seen)


def test_details_are_returned_and_the_key_stays_out_of_the_url():
    result, [request] = call(httpx.Response(200, json=video()))
    assert request.headers["x-goog-api-key"] == "secret-key"
    assert request.url.params["id"] == ID
    assert result["title"] == "A song" and result["channel"] == "An artist"
    assert result["duration_seconds"] == 180
    assert result["thumbnail"] == "https://i.ytimg.com/vi/x/hq.jpg"
    assert result["url"] == f"https://www.youtube.com/watch?v={ID}"
    assert result["live"] is False


def test_thumbnails_from_other_hosts_are_dropped():
    result, _ = call(httpx.Response(200, json=video(thumbnails={"high": {"url": "http://x/y"}})))
    assert result["thumbnail"] is None


@pytest.mark.parametrize(
    "response,code",
    [
        (httpx.Response(200, json={"items": []}), "youtube_video_not_found"),
        (
            httpx.Response(403, json={"error": {"errors": [{"reason": "quotaExceeded"}]}}),
            "youtube_quota",
        ),
        (
            httpx.Response(400, json={"error": {"message": "API key not valid"}}),
            "youtube_auth_failed",
        ),
        (httpx.Response(403, text="forbidden"), "youtube_auth_failed"),
        (httpx.Response(500), "youtube_unavailable"),
        (httpx.Response(200, text="not json"), "youtube_unavailable"),
        (httpx.Response(200, json={"items": [{"snippet": "bad"}]}), "youtube_unavailable"),
        (httpx.ConnectError("offline"), "youtube_unavailable"),
    ],
)
def test_failures_have_codes(response, code):
    with pytest.raises(AppError) as raised:
        call(response)
    assert raised.value.code == code


def test_a_missing_or_unusable_key():
    with pytest.raises(AppError) as raised:
        youtube.extract(f"https://youtu.be/{ID}", None)
    assert raised.value.code == "youtube_not_configured"
    with pytest.raises(AppError) as raised:
        youtube.extract(f"https://youtu.be/{ID}", "khóa")
    assert raised.value.code == "youtube_auth_failed"
