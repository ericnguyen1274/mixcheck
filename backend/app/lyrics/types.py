from dataclasses import dataclass
from pathlib import Path

# Target languages offered by the application, with the names used in the translation request.
LANGUAGES = {
    "vi": "Vietnamese",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "sv": "Swedish",
    "no": "Norwegian",
    "da": "Danish",
    "fi": "Finnish",
    "pl": "Polish",
    "cs": "Czech",
    "hu": "Hungarian",
    "ro": "Romanian",
    "el": "Greek",
    "ru": "Russian",
    "uk": "Ukrainian",
    "tr": "Turkish",
    "ar": "Arabic",
    "he": "Hebrew",
    "fa": "Persian",
    "hi": "Hindi",
    "bn": "Bengali",
    "ta": "Tamil",
    "ur": "Urdu",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese (Simplified)",
    "zh-TW": "Chinese (Traditional)",
    "th": "Thai",
    "lo": "Lao",
    "km": "Khmer",
    "my": "Burmese",
    "id": "Indonesian",
    "ms": "Malay",
    "tl": "Filipino",
    "sw": "Swahili",
}
MAX_LYRICS_CHARS = 12_000
MAX_SEGMENTS = 600


@dataclass(frozen=True)
class Options:
    """Everything the lyrics process needs. Passed to a child process, so it stays picklable."""

    whisper_model: str
    gemini_api_key: str | None = None
    # Tried in order when one is unavailable or out of free quota.
    gemini_models: tuple[str, ...] = ()
    custom_dictionary: Path | None = None
    dictionary_database: Path | None = None


class LyricsError(Exception):
    """A failure with a code that is safe to show to the user."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
