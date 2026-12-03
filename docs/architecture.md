# MixCheck architecture

## 1. Components

```mermaid
flowchart LR
    B["Browser<br/>React + TypeScript"] --> N["Web server<br/>nginx: static files, /api proxy"]
    N -->|REST, JWT| A["API<br/>FastAPI"]
    A -->|read and write| DB[("PostgreSQL")]
    A -->|save, stream, delete| S[("Local storage volume")]
    W["Worker<br/>same Python codebase"] -->|claim jobs, save results| DB
    W -->|read audio, write artifacts| S
    W --> E["Analyzers<br/>librosa, NumPy, SciPy, FFmpeg"]
```

Docker Compose runs `db`, `migrate` (once), `api`, `worker` and `web`. `migrate`, `api` and
`worker` share one image; `api` and the workers share the audio volume. A
`lyrics-worker` service, from the same image, caches speech models in its own volume. In development the Vite
server replaces nginx and proxies `/api`.

## 2. Layers

| Layer | Does | Must not |
|---|---|---|
| `api` | HTTP, validation, auth dependency, status codes | Query the database directly or analyze audio |
| `services` | Use cases, transactions, ownership rules | Know about HTTP |
| `repositories` | SQLAlchemy queries | Commit transactions or hold business rules |
| `analyzers` | Pure functions: audio in, typed values out | Import FastAPI, SQLAlchemy or settings |
| `workers` | Claim jobs, call analyzers, persist outcomes | Contain DSP code |
| `core` | Settings, security, logging, errors | Depend on features |

Dependencies point downward: `api` and `workers` call `services`; `services` call
`repositories`, `analyzers` and storage.

## 3. Analysis job flow

The `analysis_jobs` table is the queue. A separate worker process polls it. This keeps
CPU-heavy work out of the API without adding a broker.

```mermaid
sequenceDiagram
    participant C as Browser
    participant A as API
    participant D as PostgreSQL
    participant W as Worker
    C->>A: POST /tracks/{id}/analyses
    A->>D: insert job (queued)
    A-->>C: 202 with job id
    W->>D: claim with FOR UPDATE SKIP LOCKED
    D-->>W: job (running, attempt n)
    loop while analyzing
        W->>D: update heartbeat
    end
    W->>D: one transaction: insert result, mark succeeded
    C->>A: GET /analyses/{job_id} (polls)
    A-->>C: succeeded
```

Reliability rules:

- Claiming sets `status = running`, increments `attempts`, sets `started_at` and `heartbeat_at`,
  then commits. No lock is held during analysis.
- A `running` job with a stale heartbeat is requeued, or failed after 3 attempts.
- A worker finishes a job only if it is still `running` with the same `attempts` value.
  Otherwise it discards its output, so a slow, superseded worker cannot overwrite a newer one.
- If the track was deleted mid-analysis, the job row is gone: the worker logs it and removes
  any artifact it wrote.
- The analysis runs in a child process with a time limit, so a hang or crash does not take
  down the worker.

**Moving to Celery later:** add a dispatcher that publishes the job ID after the job row is
committed, and have a Celery task call the same `run_analysis(job_id)` service. The table
remains the source of truth for status. Analyzers and API contracts stay unchanged.

### Lyrics jobs

`lyrics_jobs` is a second queue with the same claiming, heartbeat and recovery rules, served by
its own container so that long transcriptions do not delay analyses. `app/lyrics` holds the code:
`transcribe` (faster-whisper on CPU, filtering likely hallucinations), `dictionary` (built-in,
user and optional Wiktionary slang entries, matched against the words), `translate` (Gemini REST
API with a JSON schema, answer validated; the next configured model is tried on quota or server
errors) and `pipeline`. A translation failure keeps the transcript and dictionary matches. Asking
for another language reuses the words. The lyrics and dictionaries are untrusted: the model is
told to ignore instructions in them, has no tools, and the page renders its answer as plain text.
`dictionary_import` builds a SQLite file from the kaikki.org extracts and replaces the old one
only after a complete import.

## 4. Storage

A small `Storage` interface (`save`, `write_bytes`, `local_path`, `delete`, `iter_keys`) with a
local-disk implementation. A remote backend would have to provide `local_path` by downloading to
a temporary file.

```
storage/
  audio/<user_id>/<track_id>.<ext>
  artifacts/<track_id>/<job_id>-<attempt>.json.gz
```

Waveform peaks, spectrum and a downsampled spectrogram go in one compressed artifact per
result. They are large, read whole and never filtered in SQL.

**Why not MinIO:** the `minio/minio` repository was
[archived on 25 April 2026](https://github.com/minio/minio) and marked as no longer maintained.
Local storage is enough for the MVP. An S3-compatible backend can implement the same interface.

**Safe deletion:** delete the database row (cascading) and commit, then delete the files.
If file deletion fails, the leftover is harmless and unreachable; a cleanup command removes
files with no matching row that are older than a grace period (so in-progress uploads survive).

## 5. Security

| Risk | Control |
|---|---|
| Password theft | Argon2id hashes |
| Token misuse | Short expiry; `token_version` claim checked against the user row |
| Token in browser storage | MVP keeps it in `sessionStorage`; script injection could read it. Mitigate with a strict Content Security Policy and no raw HTML. Cookie sessions are a roadmap item |
| Audio element cannot send headers | Signed playback URL limited to one track and a few minutes; query strings are redacted from logs |
| Password guessing | Rate limit on login and registration (per process in the MVP) |
| Hostile media files | Check content signature, force the FFmpeg demuxer, allow only local file protocols, no shell, time limits, non-root container |
| Path traversal | Storage names come only from server-generated IDs |
| Resource exhaustion | Request size enforced while streaming, duration limit, per-user storage quota |
| Cross-user access | Ownership filter in every query; database constraints on comparisons |

## 6. Folder layout

```
mixcheck/
  README.md
  docker-compose.yml
  .env.example
  .github/workflows/ci.yml
  docs/           requirements, architecture, database, api, examples, screenshots
  database/       Phase 1 reference schema and constraint tests
  scripts/        smoke_test.py, generate_api_docs.py
  backend/
    pyproject.toml, requirements*.lock, Dockerfile, alembic.ini
    migrations/versions/
    app/
      main.py
      api/          deps, errors, middleware, v1/{auth,users,tracks,analyses,comparisons,health,responses}
      core/         config, database, security, ratelimit, logging, exceptions
      models/       base, user, track, analysis_job, analysis_result, comparison
      schemas/      common, auth, user, track, analysis, comparison
      repositories/ users, tracks, analyses, comparisons
      services/     auth, users, tracks, analyses, comparisons, presenters
      analyzers/    loader, levels, loudness, tempo, key, spectral, visualization, pipeline, types
      lyrics/       transcribe, translate, pipeline, types
      workers/      runner, cleanup
      utils/        storage, ffmpeg, audio_validation
    tests/          unit/, integration/, fixtures/generate.py
  frontend/
    Dockerfile, nginx.conf, vite.config.ts
    src/            components/, pages/, hooks/, services/, types/, layouts/, utils/
```

## 7. Decisions

| Decision | Why | Cost |
|---|---|---|
| Synchronous SQLAlchemy 2 | Simpler; shared cleanly by API and worker | Less concurrency than async |
| Database table as queue | Durable, no extra service | Polling delay; limited scale |
| Separate worker process | API stays responsive; crashes are isolated | One more container |
| Full decode at upload | Detects most corruption and gives true metadata | Upload takes a few seconds longer |
| FFmpeg for LUFS and true peak | Already in the stack; established implementation | Parsing its text output needs tests |
| UUID keys | Not guessable, safe in file names | Larger indexes |
| Python 3.12 in containers | Conservative choice for the numba/librosa stack | Not the newest Python |
| Charts drawn from backend data | One source of truth; the browser never re-analyzes audio | Resolution is fixed at analysis time |

Full decoding cannot catch every defect: a cleanly truncated file may still decode. Upload
validation also compares declared and actual length where the format declares one.
