import io
import uuid
from datetime import timedelta

import pytest

from app.core import security
from app.core.exceptions import (
    RateLimitedError,
    UnauthorizedError,
    UnprocessableError,
    UnsupportedMediaError,
)
from app.core.ratelimit import RateLimiter
from app.utils import audio_validation, ffmpeg
from app.utils.storage import LocalStorage
from tests.fixtures import generate as g

SECRET = "k" * 32


def test_password_hashing():
    stored = security.hash_password("a long password")
    assert "a long password" not in stored
    assert security.verify_password(stored, "a long password")
    assert not security.verify_password(stored, "wrong")
    assert not security.verify_password("not a hash", "a long password")


def test_token_round_trip_and_rejections():
    user = str(uuid.uuid4())
    token = security.create_token(SECRET, "access", timedelta(minutes=1), sub=user)
    assert str(security.decode_token(SECRET, token, "access")["sub"]) == user
    expired = security.create_token(SECRET, "access", timedelta(seconds=-1), sub=user)
    bad_subject = security.create_token(SECRET, "access", timedelta(minutes=1), sub="x")
    for secret, value, kind in [
        (SECRET, token, "playback"),
        ("z" * 32, token, "access"),
        (SECRET, expired, "access"),
        (SECRET, bad_subject, "access"),
        (SECRET, "garbage", "access"),
    ]:
        with pytest.raises(UnauthorizedError):
            security.decode_token(secret, value, kind)


def test_rate_limiter():
    limiter = RateLimiter(2)
    limiter.check("a")
    limiter.check("a")
    limiter.check("b")
    with pytest.raises(RateLimitedError):
        limiter.check("a")


@pytest.mark.parametrize("key", ["../x", "/etc/passwd", "a/../../b", "", "a//b", "A/b"])
def test_storage_rejects_unsafe_keys(tmp_path, key):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).local_path(key)


def test_storage_save_and_delete(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.write_bytes("artifacts/ab/cd-1.json.gz", b"data")
    assert [key for key, _ in storage.iter_keys()] == ["artifacts/ab/cd-1.json.gz"]
    storage.delete("artifacts/ab/cd-1.json.gz")
    assert not (tmp_path / "artifacts").exists()
    storage.delete("artifacts/ab/cd-1.json.gz")  # deleting twice is fine


@pytest.mark.parametrize("extension", ["wav", "flac", "mp3"])
def test_valid_audio(tmp_path, extension):
    path = g.write(tmp_path / f"x.{extension}", g.sine(440, 1.0))
    facts = audio_validation.validate_audio(path, extension, 10)
    assert facts.file_format == extension
    assert (facts.sample_rate_hz, facts.channel_count) == (44100, 1)
    assert facts.duration_seconds == pytest.approx(1.0, abs=0.1)


def rejected(path, extension, error, code, max_duration=10):
    with pytest.raises(error) as caught:
        audio_validation.validate_audio(path, extension, max_duration)
    assert caught.value.code == code


def test_wrong_content(tmp_path):
    path = tmp_path / "x.wav"
    path.write_bytes(b"this is not audio" * 100)
    rejected(path, "wav", UnsupportedMediaError, "unsupported_format")


def test_extension_must_match_content(tmp_path):
    path = g.write(tmp_path / "x.flac", g.sine(440, 1.0))
    rejected(path, "wav", UnsupportedMediaError, "unsupported_format")


@pytest.mark.parametrize("extension", ["wav", "flac"])
def test_truncated_file(tmp_path, extension):
    path = g.write(tmp_path / f"x.{extension}", g.noise(3.0))
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2])
    rejected(path, extension, UnprocessableError, "corrupt_audio")


@pytest.mark.parametrize(
    ("extension", "head"),
    [
        ("wav", b"RIFF\x00\x00\x00\x00WAVE"),
        ("flac", b"fLaC"),
        ("mp3", b"ID3\x04\x00\x00\x00\x00\x00\x00"),
    ],
)
def test_header_followed_by_garbage(tmp_path, extension, head):
    path = tmp_path / f"x.{extension}"
    path.write_bytes(head + bytes(range(256)) * 40)
    rejected(path, extension, UnprocessableError, "corrupt_audio")


def test_limits(tmp_path):
    long = g.write(tmp_path / "long.wav", g.sine(440, 3.0))
    rejected(long, "wav", UnprocessableError, "audio_too_long", max_duration=2)
    surround = g.write(tmp_path / "six.wav", g.noise(1.0)[:, None].repeat(6, axis=1))
    rejected(surround, "wav", UnprocessableError, "unsupported_channels")
    slow = g.write(tmp_path / "slow.wav", g.sine(100, 1.0, rate=4000), 4000)
    rejected(slow, "wav", UnprocessableError, "unsupported_sample_rate")


def test_ffmpeg_cannot_follow_network_protocols(tmp_path):
    playlist = tmp_path / "x.mp3"
    playlist.write_text("#EXTM3U\nhttp://127.0.0.1:1/a.mp3\n")
    with pytest.raises(ffmpeg.MediaError):
        list(ffmpeg.decode_blocks(playlist, "mp3", 1))
    with pytest.raises(ffmpeg.MediaError):
        ffmpeg.probe(playlist, "hls")


def test_copy_limit(tmp_path):
    from app.core.exceptions import PayloadTooLargeError
    from app.services.tracks import _copy_limited

    with pytest.raises(PayloadTooLargeError):
        _copy_limited(io.BytesIO(b"x" * 11), tmp_path / "f", 10)
