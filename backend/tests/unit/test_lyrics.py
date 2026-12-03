import csv
import gzip
import io
import json
from types import SimpleNamespace as NS

import httpx
import pytest

from app.lyrics import dictionary, dictionary_import, pipeline
from app.lyrics import translate as translator
from app.lyrics.dictionary import find_slang, guess_languages, load_custom
from app.lyrics.transcribe import clean_segments
from app.lyrics.translate import build_translation, translate
from app.lyrics.types import LANGUAGES, LyricsError, Options

OPTIONS = Options("small", "test-key", ("first-model", "second-model"))
WORDS = [{"start": 0.0, "end": 2.0, "text": "no cap, this beat go crazy"}]


def heard(text, silence=0.1, logprob=-0.3, compression=1.2):
    return NS(
        text=text,
        start=1.0,
        end=2.0,
        no_speech_prob=silence,
        avg_logprob=logprob,
        compression_ratio=compression,
    )


def answer():
    return {
        "detected_language": "Tiếng Anh",
        "summary": "Khoe beat.",
        "lines": [{"i": 0, "translation": "nói thật, beat này cháy quá"}],
        "slang": [{"term": "no cap", "meaning": "nói thật", "meaning_en": "no lie"}],
    }


def reply(data=None, finish="STOP"):
    parts = [
        {"text": "thinking", "thought": True},
        {"text": json.dumps(answer() if data is None else data)},
    ]
    body = {"candidates": [{"finishReason": finish, "content": {"parts": parts}}]}
    return httpx.Response(200, json=body)


def error(status, message="error"):
    return httpx.Response(status, json={"error": {"message": message}})


def run(*replies, options=OPTIONS, matches=()):
    """Translate against a fake service; returns the result and the requests it received."""
    queue, seen = list(replies), []

    def handler(request):
        seen.append(request)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        return translate(WORDS, "vi", options, list(matches), client), seen


def test_hallucinations_are_removed():
    kept = clean_segments(
        [
            heard("I came up from the bottom"),
            heard("thanks for watching", silence=0.9, logprob=-1.2),
            heard("yeah yeah yeah yeah", compression=4.0),
            heard("♪♪♪"),
        ]
    )
    assert [s["text"] for s in kept] == ["I came up from the bottom"]


def test_a_few_stray_words_mean_no_lyrics():
    assert clean_segments([heard("uh yeah")]) == []


def test_request_carries_the_key_dictionary_and_target_language():
    result, [request] = run(reply(), matches=find_slang(["no cap, this beat go crazy"]))
    assert request.url.path.endswith("/models/first-model:generateContent")
    assert request.headers["x-goog-api-key"] == "test-key"
    assert "test-key" not in str(request.url)
    body = json.loads(request.content)
    assert "Vietnamese" in body["systemInstruction"]["parts"][0]["text"]
    assert "nói thật" in body["contents"][0]["parts"][0]["text"]
    assert "responseFormat" in body["generationConfig"]
    assert result["lines"] == ["nói thật, beat này cháy quá"]
    assert result["slang"][0]["in_dictionary"] is True
    assert result["model"] == "first-model"


@pytest.mark.parametrize(
    "failure",
    [error(429), error(404), httpx.ConnectError("offline"), reply(finish="RECITATION")],
)
def test_the_next_model_is_tried(failure):
    result, seen = run(failure, reply())
    assert result["model"] == "second-model"
    assert len(seen) == 2


def test_older_output_format_is_tried_after_a_bad_request():
    result, seen = run(error(400, "Unknown name responseFormat"), reply())
    assert result["model"] == "first-model"
    assert "responseJsonSchema" in json.loads(seen[1].content)["generationConfig"]


def test_server_errors_are_retried(monkeypatch):
    monkeypatch.setattr(translator.time, "sleep", lambda _: None)
    result, seen = run(error(503), reply())
    assert result["model"] == "first-model" and len(seen) == 2


@pytest.mark.parametrize(
    "replies,code",
    [
        (
            [error(400, "API key not valid. Please pass a valid API key.")],
            "translation_auth_failed",
        ),
        ([error(403)], "translation_auth_failed"),
        ([error(429), error(429)], "translation_quota"),
        ([error(404), error(404)], "translation_unavailable"),
        ([reply(finish="MAX_TOKENS")] * 2, "translation_incomplete"),
        ([reply(finish="SAFETY")] * 2, "translation_blocked"),
        (
            [httpx.Response(200, json={"promptFeedback": {"blockReason": "OTHER"}})] * 2,
            "translation_blocked",
        ),
        ([httpx.Response(200, text="not json")] * 2, "translation_incomplete"),
    ],
)
def test_translation_failures_have_codes(replies, code):
    with pytest.raises(LyricsError) as raised:
        run(*replies)
    assert raised.value.code == code


@pytest.mark.parametrize("key", ["khóa", "a\nb"])
def test_unusable_keys_are_reported_not_sent(key):
    with pytest.raises(LyricsError) as raised:
        run(options=Options("small", key, ("m",)))
    assert raised.value.code == "translation_auth_failed"


def test_malformed_answers_are_rejected_or_trimmed():
    with pytest.raises(LyricsError):
        build_translation({"lines": [{"i": 99, "translation": "x"}]}, 1, [])
    result = build_translation(
        {"lines": [{"i": 0, "translation": "a"}], "slang": ["bad", {"term": "x"}]}, 2, []
    )
    assert result["lines"] == ["a", ""]
    assert result["missing_lines"] == 1
    assert result["slang"] == []


# Dictionaries --------------------------------------------------------------------------


def terms(matches):
    return {m["term"] for m in matches}


def test_every_builtin_glossary_is_well_formed():
    files = sorted(dictionary.BUILTIN_DIR.glob("*.tsv"))
    assert len(files) >= 10
    for path in files:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
        for row in rows:
            assert row["term"] and row["en"] and row["vi"], (path.name, row)
            assert dictionary.normalize(row["term"]), (path.name, row)
        assert dictionary._builtin(path.stem)


def test_slang_is_found_with_english_and_vietnamese_meanings():
    found = find_slang(["I'm finna secure the bag, no cap", "She ballin\u2019, we cappin'"])
    assert {"finna", "secure the bag", "no cap", "ball", "cap"} <= terms(found)
    [bag] = [m for m in found if m["term"] == "secure the bag"]
    assert bag["definitions"][0]["en"] and bag["definitions"][0]["vi"]
    assert (bag["line"], bag["language"]) == (0, "en")


def test_words_inside_other_words_do_not_match():
    assert terms(find_slang(["The captain escaped the capital"])) == set()


@pytest.mark.parametrize(
    "line,term",
    [
        ("Qué guay, tío, con el corillo en la calle y la plata", "corillo"),
        ("Je kiffe cette meuf, c'est ouf et je ne dors pas", "meuf"),
        ("와 이 노래 대박이야", "대박"),
        ("この曲はまじでやばいね", "やばい"),
        ("这首歌太给力了", "给力"),
        ("เพลงนี้ปังมาก", "ปัง"),
    ],
)
def test_other_languages(line, term):
    assert term in terms(find_slang([line]))


def test_languages_are_guessed_from_the_text():
    assert guess_languages(["no cap on god"]) == ["en"]
    assert guess_languages(["まじで 最高"]) == ["en", "ja"]
    assert "es" in guess_languages(["la noche que me quiero con una"])
    assert "fr" in guess_languages(["hello"], "fr")


def test_custom_entries_come_first_and_bad_rows_are_skipped(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_text(
        "\ufefflanguage,term,variants,en,vi\n"
        "en,no cap,,my meaning,nghĩa của tôi\n"
        "en,zorp,zorps;zorping,,một từ mới\n"
        ",missing,,x,y\n"
        "en,empty,,,\n",
        encoding="utf-8",
    )
    assert set(load_custom(path)["en"]) == {"no cap", "zorp", "zorps", "zorping"}
    found = find_slang(["no cap we zorping"], custom_path=path)
    assert {"no cap", "zorp"} <= terms(found)
    [first] = [m for m in found if m["term"] == "no cap"]
    assert [d["source"] for d in first["definitions"]] == ["custom", "mixcheck"]


def test_unreadable_custom_file_is_ignored(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_bytes(b"\xff\xfe\x00bad")
    assert load_custom(path) == {}


def extract(*entries):
    lines = [json.dumps(e, ensure_ascii=False) for e in entries] + ['{"broken": "slang"']
    return io.BytesIO(gzip.compress("\n".join(lines).encode()))


def entry(word, language="en", gloss="meaning", **sense):
    return {
        "word": word,
        "lang_code": language,
        "senses": [{"glosses": [gloss], **sense}],
    }


def test_wiktionary_import_keeps_only_slang(tmp_path):
    database = tmp_path / "slang.sqlite3"
    english = extract(
        entry("skibidi", gloss="nonsense word", tags=["slang"]),
        entry("table", gloss="furniture; not slang"),
        entry("verlan", "fr", gloss="back slang", tags=["colloquial"]),
        entry("zinzin", "fr", gloss="crazy", tags=["slang"]),
    )
    assert dictionary_import.import_edition(database, "en", english, None) == 2
    vietnamese = extract(entry("skibidi", gloss="từ vô nghĩa", raw_tags=["Tiếng lóng"]))
    dictionary_import.import_edition(database, "vi", vietnamese, None)

    [found] = find_slang(["skibidi on the table"], database_path=database)
    assert found["definitions"] == [
        {"source": "wiktionary", "en": "nonsense word", "vi": None},
        {"source": "wiktionary", "en": None, "vi": "từ vô nghĩa"},
    ]
    assert found["url"] == "https://en.wiktionary.org/wiki/skibidi"
    assert "zinzin" in terms(find_slang(["zinzin"], "fr", database_path=database))


def test_failed_import_keeps_the_old_dictionary(tmp_path):
    database = tmp_path / "slang.sqlite3"
    good = extract(entry("skibidi", tags=["slang"]))
    dictionary_import.import_edition(database, "en", good, None)
    before = database.read_bytes()
    truncated = io.BytesIO(extract(entry("other", tags=["slang"])).getvalue()[:-12])
    with pytest.raises(EOFError):
        dictionary_import.import_edition(database, "en", truncated, None)
    assert database.read_bytes() == before
    assert list(tmp_path.iterdir()) == [database]


def test_import_can_be_limited_to_languages(tmp_path):
    data = extract(entry("a1", tags=["slang"]), entry("b1", "de", tags=["slang"]))
    path = tmp_path / "x.jsonl.gz"
    path.write_bytes(data.getvalue())
    database = tmp_path / "slang.sqlite3"
    args = ["--editions", "en", "--languages", "de", "--file", str(path)]
    assert dictionary_import.main([*args, "--database", str(database)]) == 0
    assert find_slang(["a1 b1"], "de", database_path=database)[0]["term"] == "b1"


def test_damaged_dictionary_file_is_ignored(tmp_path):
    database = tmp_path / "slang.sqlite3"
    database.write_text("not a database")
    assert "no cap" in terms(find_slang(["no cap"], database_path=database))


# Pipeline ------------------------------------------------------------------------------


def test_without_a_key_words_and_dictionary_are_kept(tmp_path):
    supplied = {"segments": WORDS, "source": "user", "transcript_language": None}
    result = pipeline.process_lyrics(tmp_path / "x.wav", "wav", "vi", supplied, Options("small"))
    assert result["segments"] == WORDS
    assert result["translation"] is None
    assert result["notice"] == "translation_not_configured"
    assert "no cap" in terms(result["dictionary"])


def test_instrumentals_are_not_sent_for_translation(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "transcribe", lambda *_: ([], None))
    monkeypatch.setattr(pipeline, "translate", pytest.fail)
    result = pipeline.process_lyrics(tmp_path / "x.wav", "wav", "vi", None, OPTIONS)
    assert result["notice"] == "no_lyrics"
    assert result["dictionary"] == []


def test_target_languages_include_many_languages():
    assert len(LANGUAGES) >= 30 and all(len(code) <= 8 for code in LANGUAGES)
