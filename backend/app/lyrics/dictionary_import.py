"""Builds the optional Wiktionary slang dictionary from the extracts published by kaikki.org.

    python -m app.lyrics.dictionary_import                     # English and Vietnamese editions
    python -m app.lyrics.dictionary_import --editions en --languages en,es,fr

Only senses that Wiktionary marks as slang are kept. The English edition explains words of many
languages in English; the Vietnamese edition explains them in Vietnamese. The download is large
(gigabytes) but is filtered while it arrives, so only the small result is written to disk.
Wiktionary text is available under CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/
"""

import argparse
import gzip
import json
import logging
import shutil
import sqlite3
import sys
import urllib.request
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import BinaryIO

from app.lyrics.dictionary import normalize

logger = logging.getLogger("dictionary_import")
URLS = {
    "en": "https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz",
    "vi": "https://kaikki.org/viwiktionary/raw-wiktextract-data.jsonl.gz",
}
# Cheap test on the raw line, so most of the data is never parsed.
MARKERS = (b"slang", "lóng".encode(), "Lóng".encode())
MAX_LINE = 20 * 1024 * 1024
MAX_GLOSS = 300
PROGRESS_EVERY = 500_000


def _labels(sense: dict) -> Iterator[str]:
    for field in ("tags", "raw_tags", "categories"):
        values = sense.get(field)
        for value in values if isinstance(values, list) else []:
            name = value.get("name") if isinstance(value, dict) else value
            if isinstance(name, str):
                yield name.casefold()


def _is_slang(sense: dict) -> bool:
    return any("slang" in label or "lóng" in label for label in _labels(sense))


def slang_rows(item: dict, languages: set[str] | None) -> Iterator[tuple]:
    """Rows (lang, key, word, gloss, common) for one Wiktionary entry."""
    word, language, senses = item.get("word"), item.get("lang_code"), item.get("senses")
    if not (isinstance(word, str) and isinstance(language, str) and isinstance(senses, list)):
        return
    if languages and language not in languages:
        return
    senses = [s for s in senses if isinstance(s, dict) and s.get("glosses")]
    slang = [s for s in senses if _is_slang(s)]
    key = normalize(word)
    if not slang or not key or len(word) > 80:
        return
    common = len(slang) < len(senses)  # it also has an everyday meaning
    for sense in slang:
        gloss = sense["glosses"][-1]  # the most specific one
        if isinstance(gloss, str) and gloss.strip():
            yield language, key, word, gloss.strip()[:MAX_GLOSS], int(common)


def read_lines(stream: BinaryIO) -> Iterator[bytes]:
    number = 0
    while line := stream.readline(MAX_LINE):
        number += 1
        if number % PROGRESS_EVERY == 0:
            logger.info("%s entries read", f"{number:,}")
        yield line


def parse(lines: Iterable[bytes], languages: set[str] | None) -> Iterator[tuple]:
    for line in lines:
        if not any(marker in line for marker in MARKERS):
            continue
        try:
            item = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if isinstance(item, dict):
            yield from slang_rows(item, languages)


def import_edition(
    database: Path, edition: str, stream: BinaryIO, languages: set[str] | None
) -> int:
    """Replace one edition's rows. The old database stays in use until the import succeeds."""
    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_name(database.name + ".new")
    temporary.unlink(missing_ok=True)
    if database.is_file():
        shutil.copyfile(database, temporary)
    try:
        connection = sqlite3.connect(temporary)
        try:
            with connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS senses (lang TEXT NOT NULL, key TEXT NOT NULL, "
                    "word TEXT NOT NULL, edition TEXT NOT NULL, gloss TEXT NOT NULL, "
                    "common INTEGER NOT NULL)"
                )
                connection.execute("CREATE INDEX IF NOT EXISTS senses_key ON senses (lang, key)")
                connection.execute("DELETE FROM senses WHERE edition = ?", (edition,))
                with gzip.GzipFile(fileobj=stream) as lines:
                    cursor = connection.executemany(
                        "INSERT INTO senses (lang, key, word, gloss, common, edition) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        ((*row, edition) for row in parse(read_lines(lines), languages)),
                    )
                count = cursor.rowcount
                if count <= 0:
                    raise ValueError("No slang entries were found; the data may have changed")
        finally:
            connection.close()
        temporary.replace(database)
    finally:
        temporary.unlink(missing_ok=True)
    return count


def main(argv: list[str] | None = None) -> int:
    from app.core.config import get_dictionary_database

    parser = argparse.ArgumentParser(description="Download slang from Wiktionary.")
    parser.add_argument("--editions", default="en,vi", help="en, vi or both (default)")
    parser.add_argument("--languages", help="comma-separated codes to keep (default: all)")
    parser.add_argument("--file", type=Path, help="use a downloaded .jsonl.gz (one edition only)")
    parser.add_argument("--database", type=Path, help="where to write the dictionary")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    editions = [e.strip() for e in args.editions.split(",") if e.strip()]
    if not editions or any(e not in URLS for e in editions):
        parser.error("--editions must be en, vi or en,vi")
    if args.file and len(editions) != 1:
        parser.error("--file needs exactly one edition, for example --editions en")
    languages = (
        {code.strip().lower() for code in args.languages.split(",") if code.strip()}
        if args.languages
        else None
    )
    database = args.database or get_dictionary_database()
    failed = []
    for edition in editions:
        logger.info("Importing the %s Wiktionary. This can take a long time.", edition)
        try:
            if args.file:
                stream = args.file.open("rb")
            else:
                request = urllib.request.Request(  # noqa: S310 - fixed https addresses
                    URLS[edition], headers={"User-Agent": "MixCheck dictionary import"}
                )
                stream = urllib.request.urlopen(request, timeout=120)  # noqa: S310
            with stream:
                count = import_edition(database, edition, stream, languages)
            logger.info("Saved %s slang meanings from the %s edition", f"{count:,}", edition)
        except (OSError, EOFError, ValueError, sqlite3.Error) as error:
            logger.error("The %s edition failed: %s", edition, error)
            failed.append(edition)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
