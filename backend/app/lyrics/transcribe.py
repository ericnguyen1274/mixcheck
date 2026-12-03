"""Speech-to-text with faster-whisper, running locally on the CPU.

Whisper was trained mostly on speech. Rapped and sung vocals over a beat are much harder,
so the transcript is a draft that the user can correct.
"""

import logging
from collections.abc import Iterable
from pathlib import Path

from app.lyrics.types import MAX_LYRICS_CHARS, MAX_SEGMENTS, LyricsError
from app.utils import ffmpeg

logger = logging.getLogger(__name__)
SAMPLE_RATE = 16_000
# Fewer characters than this is treated as "no lyrics": usually noise heard as words.
MIN_CHARACTERS = 20


def clean_segments(raw: Iterable) -> list[dict]:
    """Drop likely hallucinations, which Whisper produces over instrumental passages."""
    segments: list[dict] = []
    characters = 0
    for item in raw:
        text = item.text.strip()
        silent = item.no_speech_prob > 0.6 and item.avg_logprob < -0.7
        looping = item.compression_ratio > 2.6
        if not text or not any(c.isalnum() for c in text) or silent or looping:
            continue
        characters += len(text)
        if characters > MAX_LYRICS_CHARS or len(segments) >= MAX_SEGMENTS:
            break
        segments.append({"start": round(item.start, 2), "end": round(item.end, 2), "text": text})
    if sum(len(s["text"]) for s in segments) < MIN_CHARACTERS:
        return []
    return segments


def load_model(name: str):
    # Imported here: the library is large and only this process needs it.
    from faster_whisper import WhisperModel

    try:
        # The first use downloads the model; later runs read it from the cache.
        return WhisperModel(name, device="cpu", compute_type="int8")
    except Exception as exc:
        logger.exception("Could not load the speech model")
        raise LyricsError("model_unavailable") from exc


def transcribe(path: Path, file_format: str, model_name: str) -> tuple[list[dict], str | None]:
    """Return (segments, detected language code)."""
    audio = ffmpeg.decode(path, file_format, 1, SAMPLE_RATE).reshape(-1)
    model = load_model(model_name)
    raw, info = model.transcribe(
        audio,
        beam_size=5,
        # Detect the language per passage, for songs that mix languages.
        multilingual=True,
        # Feeding earlier text back makes repetition loops much more likely in music.
        condition_on_previous_text=False,
        # Voice detection is tuned for speech and tends to cut sung vocals.
        vad_filter=False,
    )
    segments = clean_segments(raw)
    return segments, info.language if segments else None
