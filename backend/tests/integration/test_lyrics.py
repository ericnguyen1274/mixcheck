"""Lyrics API and queue. Speech and translation are replaced; they have unit tests."""

import pytest

from app.lyrics.types import LyricsError
from app.workers.runner import Worker


def fake_lyrics(path, file_format, language, supplied, options):
    words = supplied or {
        "segments": [{"start": 0.0, "end": 1.5, "text": "heard from the audio"}],
        "source": "transcribed",
        "transcript_language": "en",
        "speech_model": options.whisper_model,
    }
    return {**words, "translation": None, "notice": "translation_not_configured"}


def failing_lyrics(*_):
    raise LyricsError("model_unavailable")


@pytest.fixture
def lyrics_worker(settings, sessions):
    return Worker(settings, sessions, lyrics_task=fake_lyrics)


@pytest.fixture
def track(alice, audio):
    return alice.upload("a.wav", audio["a.wav"]).json()["id"]


def url(track):
    return f"/tracks/{track}/lyrics"


def test_transcribe_then_reuse_edit_and_listen_again(alice, track, lyrics_worker):
    assert alice.get(url(track)).json() == {"job": None, "result": None}
    started = alice.post(url(track), json={"target_language": "vi"})
    assert started.status_code == 202, started.text
    assert alice.post(url(track), json={"target_language": "en"}).json()["error"]["code"] == (
        "lyrics_already_active"
    )
    assert lyrics_worker.run_once()
    first = alice.get(url(track)).json()
    assert first["job"]["status"] == "succeeded"
    assert first["result"]["source"] == "transcribed"

    # The user's corrections replace the transcript.
    body = {"target_language": "vi", "lyrics": " dòng một \n\n dòng hai "}
    assert alice.post(url(track), json=body).status_code == 202
    # The earlier result stays visible while the new request waits.
    waiting = alice.get(url(track)).json()
    assert waiting["job"]["status"] == "queued"
    assert waiting["result"]["job_id"] == first["result"]["job_id"]
    assert lyrics_worker.run_once()
    edited = alice.get(url(track)).json()["result"]
    assert [s["text"] for s in edited["segments"]] == ["dòng một", "dòng hai"]

    # Another language reuses the corrected words.
    alice.post(url(track), json={"target_language": "ja"})
    lyrics_worker.run_once()
    reused = alice.get(url(track)).json()["result"]
    assert (reused["target_language"], reused["source"]) == ("ja", "user")

    alice.post(url(track), json={"target_language": "ja", "listen_again": True})
    lyrics_worker.run_once()
    assert alice.get(url(track)).json()["result"]["source"] == "transcribed"


def test_failure_is_reported(alice, track, settings, sessions):
    alice.post(url(track), json={"target_language": "vi"})
    assert Worker(settings, sessions, lyrics_task=failing_lyrics).run_once()
    job = alice.get(url(track)).json()["job"]
    assert (job["status"], job["error_code"]) == ("failed", "model_unavailable")


def test_audio_analysis_runs_before_lyrics(alice, track, lyrics_worker):
    alice.post(url(track), json={"target_language": "vi"})
    analysis = alice.post(f"/tracks/{track}/analyses").json()
    lyrics_worker.run_once()
    assert alice.get(f"/analyses/{analysis['id']}").json()["status"] == "succeeded"
    assert alice.get(url(track)).json()["job"]["status"] == "queued"


def test_a_worker_can_serve_one_queue(alice, track, settings, sessions):
    alice.post(url(track), json={"target_language": "vi"})
    analysis_only = Worker(settings, sessions, lyrics_task=fake_lyrics, queues=("analysis",))
    assert not analysis_only.run_once()
    assert Worker(settings, sessions, lyrics_task=fake_lyrics, queues=("lyrics",)).run_once()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"target_language": "xx"},
        {"target_language": "vi", "lyrics": "  \n "},
        {"target_language": "vi", "lyrics": "a" * 12_001},
        {"target_language": "vi", "lyrics": "a\n" * 601},
    ],
)
def test_requests_are_validated(alice, track, body):
    assert alice.post(url(track), json=body).status_code == 422


def test_lyrics_are_private_and_deleted_with_the_track(alice, bob, track, lyrics_worker):
    assert bob.get(url(track)).status_code == 404
    assert bob.post(url(track), json={"target_language": "vi"}).status_code == 404
    alice.post(url(track), json={"target_language": "vi"})
    assert alice.delete(f"/tracks/{track}").status_code == 204
    assert not lyrics_worker.run_once()
