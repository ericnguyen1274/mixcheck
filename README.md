# MixCheck

Audio analysis for rappers, producers, independent artists and audio engineers: upload a track,
get measurements and estimates, look at its waveform and spectrum, and compare it with another
track.

MixCheck reports numbers and says how far to trust them. It does **not** judge whether a mix is
good or "professional". The audio measurements are signal processing (DSP). Lyrics use AI models: Whisper to hear the
words, slang dictionaries and, optionally, the free tier of Gemini to translate and explain them.

![Track analysis](docs/screenshots/analysis.png)

## Features

- Accounts with JWT sessions; each user sees only their own data
- MP3, WAV and FLAC upload with content, size, duration and decode validation
- Background analysis: tempo and key estimates, integrated LUFS, RMS, sample and true peak,
  spectral centroid and bandwidth, zero-crossing rate, bass/mid/treble distribution
- Playback with a seekable waveform, spectrogram and average spectrum
- Two-track comparison with charts
- Lyrics: local speech recognition (or paste your own), translation into 39 languages, and
  slang dictionaries with English and Vietnamese meanings
- Analysis history, re-analysis and safe deletion

**Stack:** React, TypeScript, Vite, Tailwind CSS, WaveSurfer.js, Recharts · FastAPI,
SQLAlchemy, Pydantic, PostgreSQL · librosa, NumPy, SciPy, SoundFile, FFmpeg · Docker Compose,
GitHub Actions, pytest, Vitest

## Quick start with Docker

```bash
cp .env.example .env
# In .env set POSTGRES_PASSWORD and JWT_SECRET (openssl rand -hex 32)
docker compose up --build
```

| URL | What |
|---|---|
| http://localhost:8080 | The application |
| http://localhost:8000/docs | Interactive API documentation |
| http://localhost:8000/api/v1/health/ready | Readiness check |

Check a running stack end to end (needs only Python 3):

```bash
python3 scripts/smoke_test.py http://localhost:8080
```

`docker compose down` stops it. `docker compose down -v` also **deletes all accounts and audio**.

This setup is for local use: ports listen on this machine only and there is no HTTPS.

## Three ways in: the Analyze page

`/analyze` has three tabs:

- **Upload a beat** (for producers and beatmakers). Audio is measured: tempo and key estimates,
  loudness, spectrum, waveform. Results open at `/analyze/<track id>`. Hearing vocals is off by
  default here; switch it on for tracks with a voice.
- **Lyrics.** Paste lyrics or load a `.txt` file to get a slang dictionary and a translation.
  Search a song to get a **link to its page on Genius**, open it and copy the words yourself.
  MixCheck does not copy lyrics from Genius, AZLyrics or other sites: they belong to their rights
  holders and the sites' terms forbid scraping. The Genius API returns links, not lyrics.
- **YouTube link.** `POST /api/v1/youtube/extract` reads a video's title, channel, length and
  thumbnail through the YouTube Data API. Lyrics can then be pasted for translation. Typing in
  the link box suggests earlier lookups using a prefix tree (`frontend/src/utils/trie.ts`).

**MixCheck does not download audio from YouTube.** The API does not provide it and YouTube's terms
forbid it. To measure sound, upload your own file.

Optional keys in `.env`: `YOUTUBE_API_KEY` (Google Cloud Console, enable *YouTube Data API v3*) and
`GENIUS_ACCESS_TOKEN` (create an API client at https://genius.com/api-clients). Without them those
features explain what is missing.

## Lyrics and translation

Choose a language on the upload page (or **Off**), or use the panel on a track's page.
There are 39 target languages.

1. **Words.** [faster-whisper](https://github.com/SYSTRAN/faster-whisper) transcribes on your
   machine, in whatever language it hears. The first job downloads the speech model, so it needs
   internet. Rap and singing over a beat are hard for speech recognition: expect mistakes, correct
   them with **Edit words**, or paste the real lyrics to skip listening.
2. **Slang dictionary.** Words that can be slang are looked up and shown with their meanings.
   This needs no key.
3. **Translation.** Create a free key at [Google AI Studio](https://aistudio.google.com/apikey),
   put it in `.env` as `GEMINI_API_KEY`, then run `docker compose up -d`. The dictionary matches
   are sent along, and the model is told to use a meaning only where it fits the line. Machine
   translation of slang can still be wrong.

**Before you add a key** (see the [Gemini API terms](https://ai.google.dev/gemini-api/terms)):
the free tier is rate limited; Google may use free-tier content to improve its products and people
may review it, so do not submit confidential or unreleased lyrics; users must be 18 or older; and
some regions require the paid tier. The lyric text is sent to Google; the audio is not.

`GEMINI_MODELS` lists the models to try, in order. Google renames and retires models, so if
translation stops working, check the [current list](https://ai.google.dev/gemini-api/docs/models).

### Slang dictionaries

| Source | Contents | Setup |
|---|---|---|
| Built in (`backend/app/lyrics/dictionaries`) | A short glossary written for MixCheck, with English and Vietnamese meanings: 216 English entries, mostly hip-hop and pop, and 5–20 each for es, fr, de, pt, ko, ja, zh, ru, id, th, vi | None |
| Yours (`dictionaries/custom.csv`) | Anything you add; shown first | Edit the file; used by the next job |
| Wiktionary (optional) | Senses marked as slang, in many languages. The English edition explains in English, the Vietnamese edition in Vietnamese (expect much less) | One download, below |

```bash
docker compose run --rm lyrics-worker python -m app.lyrics.dictionary_import
```

This downloads several gigabytes from [kaikki.org](https://kaikki.org) and can take a long time;
only the filtered slang is stored. Options: `--editions en` and `--languages en,es,fr`. Run it
again to update. Wiktionary text is licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

A line of `custom.csv` is `language,term,variants,en,vi`, with variants separated by `;` and at
least one of `en` and `vi`. Quote values that contain commas:

```csv
en,no cap,nocap,"no lie, seriously",nói thật
```

Commercial dictionaries such as Urban Dictionary are not copied or scraped.

| `WHISPER_MODEL` | Use |
|---|---|
| `base` | Faster, less accurate |
| `small` (default) | Suits a machine with 8 GB of memory |
| `medium`, `large-v3-turbo` | More accurate and slower; give Docker more memory |

Native installs on Intel Macs are not supported by the pinned libraries; use Docker there.

## Local development

Needs Python 3.12, Node.js 20.19+ or 22.12+, FFmpeg on the `PATH`, and PostgreSQL 16 (the
Compose `db` service is the easiest).

```bash
cp .env.example .env        # set POSTGRES_PASSWORD and JWT_SECRET
docker compose up -d db

cd backend
python3.12 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.lock
alembic upgrade head
uvicorn app.main:create_app --factory --reload
```

In a second terminal, the worker for analysis and lyrics (without it, jobs stay queued):

```bash
cd backend && source .venv/bin/activate
python -m app.workers.runner
```

In a third, the web interface at http://localhost:5173:

```bash
cd frontend
npm ci
npm run dev
```

The worker runs each analysis in a `forkserver` child process, which is not available on native
Windows. On Windows use Docker or WSL.

Demo audio (synthetic, generated by code), from `backend/`:

```bash
python -m tests.fixtures.generate demo-audio
```

## Tests and linting

```bash
# backend/ (virtual environment active)
ruff check . && ruff format --check .
pytest -m "not integration"      # no database needed
REQUIRE_DATABASE=1 pytest        # everything; needs PostgreSQL

# frontend/
npm run lint && npm run format:check && npm test && npm run build
```

Integration tests create and drop temporary databases, so `POSTGRES_USER` needs that permission
(the Compose user has it). Without `REQUIRE_DATABASE=1` they are skipped when PostgreSQL is
unavailable. Test audio is generated by code, so there are no licensing concerns.

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs backend and frontend checks, then
builds the containers and runs the smoke test against them.

## Architecture

```mermaid
flowchart LR
    B["Browser"] --> N["nginx<br/>React app, /api proxy"]
    N --> A["FastAPI"]
    A --> DB[("PostgreSQL<br/>data and job queue")]
    A --> S[("Audio storage")]
    W["Analysis worker"] --> DB
    W --> S
    L["Lyrics worker<br/>Whisper"] --> DB
    L --> S
    L -.optional.-> C["Gemini API<br/>translation"]
```

The database table of analysis jobs is the queue, so no broker is needed yet. Details, job
reliability and security decisions: [docs/architecture.md](docs/architecture.md).

## Database

```mermaid
erDiagram
    users ||--o{ tracks : owns
    users ||--o{ track_comparisons : owns
    tracks ||--o{ analysis_jobs : has
    tracks ||--o{ lyrics_jobs : has
    analysis_jobs ||--o| audio_analysis_results : produces
    tracks ||--o{ track_comparisons : "side A or B"
    audio_analysis_results ||--o{ track_comparisons : "side A or B"
```

All columns, constraints and indexes: [docs/database.md](docs/database.md).

## API

Everything is under `/api/v1`: authentication, tracks, analyses, lyrics, comparisons and health
checks.
See [docs/api.md](docs/api.md). After changing the API, regenerate it from `backend/` with
`PYTHONPATH=. python ../scripts/generate_api_docs.py`.

## Example analysis output

From a real run on the generated 24-second demo (`demo_a_minor_92bpm.wav`: a chord progression in
A minor with clicks at 92 BPM). Values are rounded and fields omitted here; the full response is
in [docs/examples/analysis-result.json](docs/examples/analysis-result.json).

```json
{
  "bpm": 92.0,
  "key": "A minor",
  "key_confidence": 0.66,
  "integrated_lufs": -18.7,
  "rms_dbfs": -20.88,
  "sample_peak_dbfs": -7.18,
  "true_peak_dbtp": -7.0,
  "spectral_centroid_hz": 426,
  "spectral_bandwidth_hz": 516,
  "zero_crossing_rate": 0.019,
  "bass_ratio": 0.388,
  "mid_ratio": 0.604,
  "treble_ratio": 0.009
}
```

Synthetic audio is much easier than real music. These correct results do not show how accurate
tempo or key estimates are on real songs.

## Screenshots

| Dashboard | Upload |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Upload](docs/screenshots/upload.png) |

| Comparison | History |
|---|---|
| ![Comparison](docs/screenshots/comparison.png) | ![History](docs/screenshots/history.png) |

| Sign in | Phone |
|---|---|
| ![Sign in](docs/screenshots/login.png) | <img src="docs/screenshots/mobile-analysis.png" alt="Analysis on a phone" width="300"> |

## Limitations

**Measurements** (definitions in [docs/requirements.md](docs/requirements.md#5-measurements-and-their-limits))

- Tempo often lands on half or double the felt tempo, and is unreliable with sparse drums or
  tempo changes. One tempo is reported for the whole track.
- Key detection confuses relative and neighbouring keys, ignores key changes and modes, and is
  weak on drum-only audio, 808 slides and detuned material. Its confidence is a heuristic, not a
  probability.
- Accuracy has been tested only on synthetic signals, not benchmarked on annotated real music.
- True peak is an approximation. MP3 measurements differ from those of the lossless source.
- Band shares are relative and say nothing about quality.

**Application**

- No password reset, email verification or refresh tokens; sessions expire after 30 minutes.
- The access token is kept in `sessionStorage`, so script injection could read it. The Docker
  web server sends a Content Security Policy to reduce that risk.
- Rate limiting is in memory and per API process.
- Local disk storage only; each worker handles one job at a time (more analysis workers can be
  started with `docker compose up --scale worker=2`).
- Speech recognition and translation have not been benchmarked on real songs. Translation was
  tested against a stand-in for the API, not the live service, and the Wiktionary import against
  sample data in the documented format, not the real download.
- The pickers on the comparison page list the 100 most recent successful analyses.
- Uploads cannot be cancelled or resumed.
- Raising `MAX_UPLOAD_BYTES` above 1 GB also needs a change in `frontend/nginx.conf`.
- Not hardened or load-tested for public deployment.

## Roadmap

1. Benchmark tempo and key on annotated, legally usable datasets
2. Cookie-based sessions, refresh tokens, password reset and email verification
3. HTTPS deployment guide, backups and metrics
4. Redis and Celery when one database queue is no longer enough
5. S3-compatible storage
6. Reference-track library and loudness over time
7. Vocal separation before transcription, and editing single lines

## Maintenance

```bash
# Remove files that no database row refers to (for example after a crash)
docker compose exec worker python -m app.workers.cleanup --dry-run

# New migration: review the file by hand, then check models and migrations agree
alembic revision --autogenerate -m "describe the change"
alembic upgrade head && alembic check

# Regenerate pinned dependencies after editing backend/pyproject.toml (needs uv)
uv pip compile --python-version 3.12 pyproject.toml -o requirements.lock
uv pip compile --python-version 3.12 --extra dev pyproject.toml -o requirements-dev.lock
```

Autogenerate misses check constraints, triggers, functions and domains. Write those by hand.

## Documents

| Document | Contents |
|---|---|
| [docs/requirements.md](docs/requirements.md) | Scope, requirements, measurement definitions and limits |
| [docs/architecture.md](docs/architecture.md) | Components, job processing, security, folder layout, decisions |
| [docs/database.md](docs/database.md) | ERD, table rules, indexes, deletion behaviour |
| [docs/api.md](docs/api.md) | Endpoints and models |
