"""Finds slang in lyrics using dictionaries.

Three sources, in order of priority:
1. the user's own entries (a CSV file),
2. the glossary shipped with MixCheck (`dictionaries/*.tsv`),
3. slang extracted from Wiktionary by `app.lyrics.dictionary_import` (optional).

A match only says that a word *can* be slang. Whether it is in a given line depends on context.
"""

import csv
import logging
import re
import sqlite3
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

logger = logging.getLogger(__name__)
BUILTIN_DIR = Path(__file__).parent / "dictionaries"
MAX_MATCHES = 80
MAX_NGRAM = 5
MAX_CUSTOM_ENTRIES = 20_000
MAX_SENSES = 3
# Languages written without spaces, or with endings attached to words.
SUBSTRING_LANGUAGES = {"ja", "zh", "th", "ko"}
MAX_SUBSTRING = 8

# Vowel and tone marks (Thai, Hindi, Arabic...) belong to words but are not matched by \w.
_MARKS = "".join(
    chr(c) for c in range(0x300, 0x1E000) if unicodedata.category(chr(c)).startswith("M")
)
_WORD = rf"(?:[^\W_]|[{_MARKS}])+"
TOKEN = re.compile(rf"{_WORD}(?:['.]{_WORD})*'?")
SCRIPTS = {
    "ja": re.compile(r"[぀-ヿ]"),
    "ko": re.compile(r"[가-힣]"),
    "zh": re.compile(r"[一-鿿]"),
    "th": re.compile(r"[฀-๿]"),
    "ru": re.compile(r"[Ѐ-ӿ]"),
}
# Very common words, used to guess which languages a Latin-script text contains.
COMMON_WORDS = {
    "es": "el la que de y los las una por con pero yo tú mi como esta está",
    "fr": "je tu le la les et est des une pas que moi toi dans pour avec c'est",
    "de": "ich du der die das und ist nicht ein eine mit mir dich wir auf",
    "pt": "eu você não um uma que de com meu minha pra para mas os é",
    "it": "il che non di un una per sono mi ti con questo più io",
    "id": "aku kamu yang dan di ini itu tak tidak dengan gue lu aja",
    "vi": "anh em không là của một những người tôi và có đã cho với",
}
# Wiktionary lists a slang sense for many everyday words; these are only noise.
IGNORED_WORDS = set(
    "a an and are as at be but by do for from get go got he her him his i if in is it its just "
    "like me my no not of off on or our out she so that the them then they this to up us was we "
    "what when who will with yeah you your oh uh".split()
)


@dataclass(frozen=True)
class Entry:
    language: str
    term: str
    source: str  # "custom", "mixcheck" or "wiktionary"
    en: str | None
    vi: str | None
    common_word: bool = False


def tokens(text: str) -> list[tuple[str, str | None]]:
    """Words as (normal form, alternative): "ballin'" also matches "balling"."""
    words = []
    text = unicodedata.normalize("NFC", text).casefold().replace("\u2019", "'")
    for word in TOKEN.findall(text):
        plain = word.rstrip("'")
        words.append((plain, f"{plain}g" if word.endswith("in'") else None))
    return words


def normalize(term: str) -> str:
    return " ".join(word for word, _ in tokens(term))


def guess_languages(lines: Iterable[str], hint: str | None = None) -> list[str]:
    """Languages whose dictionaries apply. English is always included: songs borrow from it."""
    lines = list(lines)
    text = "\n".join(lines)
    found = {"en"}
    if hint:
        found.add(hint.split("-")[0])
    found.update(code for code, pattern in SCRIPTS.items() if pattern.search(text))
    if "ja" in found and hint != "zh":
        found.discard("zh")  # Japanese also uses Chinese characters.
    words = [word for line in lines for word, _ in tokens(line)]
    for code, common in COMMON_WORDS.items():
        vocabulary = set(common.split())
        hits = [word for word in words if word in vocabulary]
        if len(set(hits)) >= 3 and len(hits) >= len(words) * 0.12:
            found.add(code)
    return sorted(found)


def _entry_keys(term: str, variants: Iterable[str]) -> set[str]:
    return {key for key in (normalize(value) for value in (term, *variants)) if key}


@lru_cache
def _builtin(language: str) -> dict[str, Entry]:
    path = BUILTIN_DIR / f"{language}.tsv"
    if not re.fullmatch(r"[a-z]{2,3}", language) or not path.is_file():
        return {}
    index: dict[str, Entry] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE):
            entry = Entry(
                language,
                row["term"],
                "mixcheck",
                row["en"],
                row["vi"],
                row["common_word"] == "c",
            )
            variants = [v for v in row["variants"].split(";") if v]
            for key in _entry_keys(row["term"], variants):
                index.setdefault(key, entry)
    return index


def load_custom(path: Path | None) -> dict[str, dict[str, Entry]]:
    """The user's CSV: language,term,variants,en,vi. Bad rows are skipped, not fatal."""
    index: dict[str, dict[str, Entry]] = {}
    if not path or not path.is_file():
        return index
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for number, row in enumerate(csv.DictReader(handle)):
                if number >= MAX_CUSTOM_ENTRIES:
                    break
                values = {k: (v or "").strip()[:500] for k, v in row.items() if isinstance(k, str)}
                language, term = values.get("language", "").lower(), values.get("term", "")
                en, vi = values.get("en") or None, values.get("vi") or None
                if not language or not term or not (en or vi):
                    logger.warning("Skipped custom dictionary line %d", number + 2)
                    continue
                entry = Entry(language, term, "custom", en, vi)
                for key in _entry_keys(term, values.get("variants", "").split(";")):
                    index.setdefault(language, {})[key] = entry
    except (OSError, UnicodeError, csv.Error):
        logger.warning("Could not read the custom dictionary %s", path, exc_info=True)
    return index


def _wiktionary(path: Path | None, language: str, keys: list[str]) -> dict[str, list[Entry]]:
    found: dict[str, list[Entry]] = {}
    if not path or not path.is_file() or not keys:
        return found
    try:
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            for start in range(0, len(keys), 500):
                chunk = keys[start : start + 500]
                marks = ",".join("?" * len(chunk))
                # Only the number of "?" marks is formatted into the statement.
                query = (
                    "SELECT key, word, edition, gloss, common FROM senses "  # noqa: S608
                    f"WHERE lang = ? AND key IN ({marks}) ORDER BY rowid"
                )
                for key, word, edition, gloss, common in connection.execute(
                    query, (language, *chunk)
                ):
                    senses = found.setdefault(key, [])
                    if sum((s.vi is not None) == (edition == "vi") for s in senses) < MAX_SENSES:
                        en, vi = (None, gloss) if edition == "vi" else (gloss, None)
                        entry = Entry(language, word, "wiktionary", en, vi, bool(common))
                        senses.append(entry)
        finally:
            connection.close()
    except sqlite3.Error:
        logger.warning("Could not read the Wiktionary dictionary", exc_info=True)
    return found


def _candidates(lines: list[str], substrings: bool) -> dict[str, tuple[int, str]]:
    """Possible dictionary keys, each with the first line it appears on."""
    found: dict[str, tuple[int, str]] = {}
    for number, line in enumerate(lines):
        words = tokens(line)
        for start in range(len(words)):
            for end in range(start + 1, min(start + MAX_NGRAM, len(words)) + 1):
                part = words[start:end]
                plain = " ".join(word for word, _ in part)
                longer = " ".join(alternative or word for word, alternative in part)
                for key in (plain, longer):
                    found.setdefault(key, (number, plain))
        if substrings:
            for word, _ in words:
                for start in range(len(word)):
                    for end in range(start + 1, min(start + MAX_SUBSTRING, len(word)) + 1):
                        found.setdefault(word[start:end], (number, word[start:end]))
    return found


def find_slang(
    lines: list[str],
    language_hint: str | None = None,
    custom_path: Path | None = None,
    database_path: Path | None = None,
) -> list[dict]:
    """Dictionary entries whose words occur in the lyrics, most useful first."""
    custom = load_custom(custom_path)
    languages = guess_languages(lines, language_hint)
    languages += [code for code in custom if code not in languages]
    matches: dict[tuple[str, str], dict] = {}
    for language in languages:
        substrings = language in SUBSTRING_LANGUAGES
        candidates = _candidates(lines, substrings)
        own, builtin = custom.get(language, {}), _builtin(language)
        wiki_keys = [
            key
            for key in candidates
            if key not in IGNORED_WORDS and (len(key) > 1 or SCRIPTS["zh"].match(key))
        ]
        wiktionary = _wiktionary(database_path, language, wiki_keys)
        for key, (number, heard) in candidates.items():
            entries = [index[key] for index in (own, builtin) if key in index]
            entries += wiktionary.get(key, [])
            if not entries:
                continue
            head = entries[0]
            # Several spellings of one entry are reported once.
            identity = (language, normalize(head.term))
            if identity in matches:
                known = matches[identity]["definitions"]
                for entry in entries:
                    item = {"source": entry.source, "en": entry.en, "vi": entry.vi}
                    if item not in known:
                        known.append(item)
                continue
            from_wiktionary = next((e for e in entries if e.source == "wiktionary"), None)
            definitions = []
            for entry in entries:
                item = {"source": entry.source, "en": entry.en, "vi": entry.vi}
                if item not in definitions:
                    definitions.append(item)
            matches[identity] = {
                "term": head.term,
                "heard": heard,
                "line": number,
                "language": language,
                # The user's and the curated glossary's judgement wins over Wiktionary's.
                "common_word": head.common_word,
                "definitions": definitions,
                "url": f"https://{'vi' if from_wiktionary.vi else 'en'}.wiktionary.org/wiki/"
                f"{quote(from_wiktionary.term)}"
                if from_wiktionary
                else None,
            }
    rank = {"custom": 0, "mixcheck": 1, "wiktionary": 2}
    ordered = sorted(
        matches.values(),
        key=lambda m: (
            rank[m["definitions"][0]["source"]],
            m["common_word"],
            -len(m["term"]),
            m["line"],
        ),
    )[:MAX_MATCHES]
    return sorted(ordered, key=lambda m: (m["line"], m["term"]))
