# MixCheck database

PostgreSQL 16. Source: [`database/schema.sql`](../database/schema.sql).

## ERD

```mermaid
erDiagram
    users ||--o{ tracks : owns
    users ||--o{ track_comparisons : owns
    tracks ||--o{ analysis_jobs : has
    tracks ||--o{ lyrics_jobs : has
    analysis_jobs ||--o| audio_analysis_results : produces
    tracks ||--o{ track_comparisons : "side A or B"
    audio_analysis_results ||--o{ track_comparisons : "side A or B"

    users {
        uuid id PK
        varchar email UK
        text password_hash
        varchar display_name
        int token_version
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    tracks {
        uuid id PK
        uuid user_id FK
        varchar title
        varchar original_filename
        varchar storage_key UK
        varchar file_format
        bigint size_bytes
        char sha256
        float duration_seconds
        int sample_rate_hz
        smallint channel_count
        timestamptz created_at
        timestamptz updated_at
    }
    analysis_jobs {
        uuid id PK
        uuid track_id FK
        varchar status
        smallint attempts
        varchar error_code
        varchar error_message
        timestamptz started_at
        timestamptz heartbeat_at
        timestamptz finished_at
        timestamptz created_at
        timestamptz updated_at
    }
    audio_analysis_results {
        uuid job_id PK,FK
        varchar analyzer_version
        jsonb parameters
        float rms_amplitude
        float sample_peak_amplitude
        float true_peak_dbtp
        float integrated_lufs
        float bpm
        jsonb bpm_candidates
        smallint key_tonic
        varchar key_mode
        float key_confidence
        jsonb key_candidates
        float spectral_centroid_hz
        float spectral_bandwidth_hz
        float zero_crossing_rate
        float bass_ratio
        float mid_ratio
        float treble_ratio
        jsonb warnings
        varchar artifact_storage_key UK
        timestamptz created_at
        timestamptz updated_at
    }
    track_comparisons {
        uuid id PK
        uuid user_id FK
        uuid track_a_id FK
        uuid job_a_id FK
        uuid track_b_id FK
        uuid job_b_id FK
        timestamptz created_at
        timestamptz updated_at
    }
```

## Lyrics (migration `0002`)

`lyrics_jobs` holds `track_id` (cascading), `target_language`, the same status, attempt, error and
time columns as `analysis_jobs`, plus two JSONB columns: `supplied` (words to translate without
listening) and `result` (segments, dictionary matches, translation, slang notes). `result` is present exactly when the
job succeeded, and a track has at most one queued or running lyrics job. The lyrics are only read
as a whole, so they are not split into rows. `database/schema.sql` covers `0001` only.

## Normalization

- File facts (duration, sample rate, channels) live only on `tracks`, measured at upload.
  The result API joins them in.
- A result reaches its track through its job; `job_id` is its primary key.
- dBFS values and comparison differences are derived when read.
- **Deliberate redundancy:** `track_comparisons` repeats `user_id` and the track IDs so
  composite foreign keys can enforce ownership and job/track consistency.
- **JSONB** holds only variable-length or descriptive data (candidates, warnings, parameters).
  Anything compared or filtered is a typed column.

## What the database enforces

| Rule | Mechanism |
|---|---|
| Emails are unique and lowercase | Unique and check constraints |
| One queued or running job per track | Partial unique index |
| Job fields agree with status | Check constraints |
| No NaN or infinite measurements | `finite_float` domain |
| Key fields, and band shares, are all present or all null | Check constraints |
| Compared tracks differ and belong to the comparison's owner | Check and composite foreign keys |
| Compared jobs match their tracks and have results | Foreign keys |

## What the application must enforce

- A result is inserted and its job marked `succeeded` in one transaction, so the two never disagree.
- Valid status transitions and the `attempts` check when finishing a job.
- Configured upload limits, which are stricter than the database bounds.
- The shape of items inside JSONB arrays (Pydantic models).

## Indexes

| Index | Serves |
|---|---|
| `uq_users_email` | Login |
| `ix_tracks_user_created` | Paginated track list |
| `ix_jobs_track_created` | History per track and cascades |
| `uq_jobs_one_active_per_track` | Concurrency rule |
| `ix_jobs_queued` | Worker claiming the oldest job |
| `ix_jobs_running_heartbeat` | Finding stalled jobs |
| `ix_cmp_user_created` | Paginated comparison list |
| `uq_cmp_pair`, `ix_cmp_job_b`, `ix_cmp_track_a`, `ix_cmp_track_b` | Duplicate check and cascades |

History across all of a user's tracks joins `tracks` to `analysis_jobs`. That is fine at MVP
scale; measure before adding more denormalization.

## Deletion

Deleting a track cascades to its jobs, results and every comparison that includes it. The UI
must say so before confirming. Files are removed after the commit; see
[architecture.md](architecture.md#4-storage).

## Migrations

Alembic (`backend/migrations/`) is authoritative. Revision `0001` creates the schema, including
the domain, triggers and partial indexes. Integration tests confirm that:

- `0001` produces the same columns, constraints, indexes, triggers and functions as `schema.sql`;
- the SQLAlchemy models match the migrated database, including check constraints;
- downgrading removes everything and upgrading works again.

`schema.sql` stays a record of the Phase 1 design; later migrations are not copied into it.
