"""One lyrics job: get the words (unless supplied), look up slang, then translate."""

from pathlib import Path

from app.lyrics.dictionary import find_slang
from app.lyrics.transcribe import transcribe
from app.lyrics.translate import translate
from app.lyrics.types import LyricsError, Options


def process_lyrics(
    path: Path,
    file_format: str,
    target_language: str,
    supplied: dict | None,
    options: Options,
) -> dict:
    """`supplied` holds an earlier transcript or the user's own text, which skips listening."""
    if supplied:
        words = dict(supplied)
    else:
        segments, language = transcribe(path, file_format, options.whisper_model)
        words = {
            "segments": segments,
            "source": "transcribed",
            "transcript_language": language,
            "speech_model": options.whisper_model,
        }
    result = {**words, "dictionary": [], "translation": None, "notice": None}
    if not words["segments"]:
        result["notice"] = "no_lyrics"
        return result
    # Works without an API key, so slang is explained even when translation is off.
    result["dictionary"] = find_slang(
        [s["text"] for s in words["segments"]],
        words["transcript_language"],
        options.custom_dictionary,
        options.dictionary_database,
    )
    try:
        result["translation"] = translate(
            words["segments"], target_language, options, result["dictionary"]
        )
    except LyricsError as error:
        # The transcript is still useful, so keep it and say why there is no translation.
        result["notice"] = error.code
    return result
