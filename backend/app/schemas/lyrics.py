import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.lyrics.types import LANGUAGES, MAX_LYRICS_CHARS, MAX_SEGMENTS


class LyricsRequest(BaseModel):
    target_language: str = Field(description=f"One of: {', '.join(LANGUAGES)}")
    lyrics: str | None = Field(
        default=None,
        max_length=MAX_LYRICS_CHARS,
        description="Your own text, one line per lyric line. Skips listening to the audio.",
    )
    listen_again: bool = Field(
        default=False, description="Transcribe again instead of reusing the latest words."
    )

    @field_validator("target_language")
    @classmethod
    def known_language(cls, value: str) -> str:
        if value not in LANGUAGES:
            raise ValueError("Unsupported language")
        return value

    @field_validator("lyrics")
    @classmethod
    def has_lines(cls, value: str | None) -> str | None:
        if value is None:
            return None
        lines = [line.strip() for line in value.replace("\x00", "").splitlines() if line.strip()]
        if not lines:
            raise ValueError("Enter at least one line")
        if len(lines) > MAX_SEGMENTS:
            raise ValueError(f"Use at most {MAX_SEGMENTS} lines")
        return "\n".join(lines)


class LyricsTextRequest(BaseModel):
    target_language: str = Field(description=f"One of: {', '.join(LANGUAGES)}")
    lyrics: str = Field(max_length=MAX_LYRICS_CHARS)

    @field_validator("target_language")
    @classmethod
    def known_language(cls, value: str) -> str:
        if value not in LANGUAGES:
            raise ValueError("Unsupported language")
        return value

    @field_validator("lyrics")
    @classmethod
    def has_lines(cls, value: str) -> str:
        lines = [line.strip() for line in value.replace("\x00", "").splitlines() if line.strip()]
        if not lines:
            raise ValueError("Enter at least one line")
        if len(lines) > MAX_SEGMENTS:
            raise ValueError(f"Use at most {MAX_SEGMENTS} lines")
        return "\n".join(lines)


class LyricsSegment(BaseModel):
    start: float | None
    end: float | None
    text: str


class SlangNote(BaseModel):
    term: str
    meaning: str
    meaning_en: str = ""
    in_dictionary: bool = False


class Translation(BaseModel):
    detected_language: str
    summary: str
    lines: list[str]
    missing_lines: int
    slang: list[SlangNote]
    model: str


class Definition(BaseModel):
    source: Literal["custom", "mixcheck", "wiktionary"]
    en: str | None
    vi: str | None


class DictionaryMatch(BaseModel):
    term: str
    # The words as they appear in the lyrics, and the first line they are on.
    heard: str
    line: int
    language: str
    # True when the word also has an ordinary meaning, so the slang sense may not apply.
    common_word: bool
    definitions: list[Definition]
    url: str | None


class LyricsResult(BaseModel):
    job_id: uuid.UUID
    target_language: str
    source: Literal["transcribed", "user"]
    transcript_language: str | None
    speech_model: str | None
    segments: list[LyricsSegment]
    dictionary: list[DictionaryMatch] = []
    translation: Translation | None
    # Why something is missing, for example no_lyrics or translation_not_configured.
    notice: str | None
    created_at: datetime


class LyricsJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    track_id: uuid.UUID
    target_language: str
    status: str
    error_code: str | None
    error_message: str | None
    created_at: datetime


class LyricsOut(BaseModel):
    """The latest request, and the latest successful result (which may be older)."""

    job: LyricsJobOut | None
    result: LyricsResult | None


class LyricsTextResult(BaseModel):
    target_language: str
    segments: list[LyricsSegment]
    dictionary: list[DictionaryMatch]
    translation: Translation | None
    notice: str | None


class SongHit(BaseModel):
    title: str
    artist: str
    url: str
