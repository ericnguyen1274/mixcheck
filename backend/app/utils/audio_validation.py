"""Checks that an uploaded file really is the audio it claims to be."""

import struct
from dataclasses import dataclass
from pathlib import Path

from app.core.exceptions import UnprocessableError, UnsupportedMediaError
from app.utils import ffmpeg

MIN_SAMPLE_RATE, MAX_SAMPLE_RATE = 8_000, 192_000
MAX_CHANNELS = 2
MP3_MAX_ERROR_LINES = 20


@dataclass(frozen=True)
class AudioFacts:
    file_format: str
    duration_seconds: float
    sample_rate_hz: int
    channel_count: int


def corrupt(message: str = "The file is damaged or incomplete.") -> UnprocessableError:
    return UnprocessableError(message, code="corrupt_audio")


def sniff_format(path: Path) -> str | None:
    """Identify the format from the file's content, not its name."""
    with open(path, "rb") as handle:
        head = handle.read(12)
        if head[:3] == b"ID3" and len(head) >= 10:
            # Skip the ID3v2 tag; both MP3 and some FLAC files carry one.
            size = 0
            for byte in head[6:10]:
                size = (size << 7) | (byte & 0x7F)
            handle.seek(10 + size)
            return "flac" if handle.read(4) == b"fLaC" else "mp3"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"fLaC":
        return "flac"
    # MPEG audio frame sync, layer III.
    if len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06 == 0x02:
        return "mp3"
    return None


def wav_is_truncated(path: Path) -> bool:
    """True if the data chunk declares more bytes than the file holds."""
    size = path.stat().st_size
    with open(path, "rb") as handle:
        handle.seek(12)
        while len(header := handle.read(8)) == 8:
            name, length = struct.unpack("<4sI", header)
            if name == b"data":
                # 0xFFFFFFFF marks a streamed file of unknown length.
                return length != 0xFFFFFFFF and handle.tell() + length > size
            handle.seek(length + length % 2, 1)
    return True


def validate_audio(path: Path, extension: str, max_duration: int) -> AudioFacts:
    detected = sniff_format(path)
    if detected is None:
        raise UnsupportedMediaError("The file content is not MP3, WAV or FLAC audio.")
    if detected != extension:
        raise UnsupportedMediaError(
            f"The file is named .{extension} but contains {detected.upper()} audio."
        )
    if detected == "wav" and wav_is_truncated(path):
        raise corrupt()
    try:
        info = ffmpeg.probe(path, detected)
    except ffmpeg.MediaError as exc:
        raise corrupt() from exc

    codec_ok = {
        "wav": info.codec.startswith(("pcm_", "adpcm_")),
        "mp3": info.codec.startswith("mp3"),
        "flac": info.codec == "flac",
    }[detected]
    if not codec_ok:
        raise UnsupportedMediaError("The audio codec inside this file is not supported.")
    if not 1 <= info.channels <= MAX_CHANNELS:
        raise UnprocessableError(
            "Only mono and stereo files are supported.", code="unsupported_channels"
        )
    if not MIN_SAMPLE_RATE <= info.sample_rate <= MAX_SAMPLE_RATE:
        raise UnprocessableError(
            "The sample rate must be between 8 kHz and 192 kHz.", code="unsupported_sample_rate"
        )

    too_long = UnprocessableError(
        f"The audio is longer than {max_duration} seconds.", code="audio_too_long"
    )
    # Full decode: catches damage that headers do not reveal.
    frames = 0
    log = ffmpeg.DecodeLog()
    limit = max_duration * info.sample_rate
    try:
        for block in ffmpeg.decode_blocks(
            path, detected, info.channels, strict=detected != "mp3", log=log
        ):
            frames += len(block)
            if frames > limit:
                raise too_long
    except ffmpeg.MediaError as exc:
        raise corrupt() from exc
    if frames == 0 or log.error_lines > MP3_MAX_ERROR_LINES:
        raise corrupt()

    duration = frames / info.sample_rate
    # MP3 lengths are often estimates, so only FLAC's declared length is compared.
    declared = info.declared_duration
    if detected == "flac" and declared and declared - duration > max(0.1, declared * 0.01):
        raise corrupt()
    return AudioFacts(detected, duration, info.sample_rate, info.channels)
