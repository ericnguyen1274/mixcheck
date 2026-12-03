-- MixCheck reference schema for PostgreSQL 16.
-- Phase 2 turns this into the first Alembic migration; Alembic is then authoritative.

BEGIN;

-- Rejects NaN and +/-Infinity (PostgreSQL sorts NaN above Infinity).
CREATE DOMAIN finite_float AS double precision
    CHECK (VALUE > '-Infinity'::double precision AND VALUE < 'Infinity'::double precision);

CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

CREATE TABLE users (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email          varchar(320) NOT NULL,
    password_hash  text         NOT NULL,
    display_name   varchar(80)  NOT NULL,
    token_version  integer      NOT NULL DEFAULT 0,
    is_active      boolean      NOT NULL DEFAULT true,
    created_at     timestamptz  NOT NULL DEFAULT now(),
    updated_at     timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_email_normalized CHECK (email = lower(btrim(email)) AND email <> ''),
    CONSTRAINT ck_users_display_name CHECK (btrim(display_name) <> ''),
    CONSTRAINT ck_users_token_version CHECK (token_version >= 0)
);

CREATE TABLE tracks (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            uuid         NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title              varchar(200) NOT NULL,
    original_filename  varchar(255) NOT NULL,
    storage_key        varchar(512) NOT NULL,
    file_format        varchar(4)   NOT NULL,
    size_bytes         bigint       NOT NULL,
    sha256             char(64)     NOT NULL,
    duration_seconds   finite_float NOT NULL,
    sample_rate_hz     integer      NOT NULL,
    channel_count      smallint     NOT NULL,
    created_at         timestamptz  NOT NULL DEFAULT now(),
    updated_at         timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_tracks_storage_key UNIQUE (storage_key),
    -- Target of the ownership foreign keys on track_comparisons.
    CONSTRAINT uq_tracks_id_user UNIQUE (id, user_id),
    CONSTRAINT ck_tracks_title CHECK (btrim(title) <> ''),
    CONSTRAINT ck_tracks_format CHECK (file_format IN ('mp3', 'wav', 'flac')),
    CONSTRAINT ck_tracks_size CHECK (size_bytes > 0),
    CONSTRAINT ck_tracks_sha256 CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_tracks_duration CHECK (duration_seconds > 0),
    -- Wider than the configurable upload limits on purpose.
    CONSTRAINT ck_tracks_sample_rate CHECK (sample_rate_hz BETWEEN 8000 AND 384000),
    CONSTRAINT ck_tracks_channels CHECK (channel_count BETWEEN 1 AND 8)
);

CREATE INDEX ix_tracks_user_created ON tracks (user_id, created_at DESC, id DESC);

CREATE TABLE analysis_jobs (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    track_id       uuid         NOT NULL REFERENCES tracks (id) ON DELETE CASCADE,
    status         varchar(16)  NOT NULL DEFAULT 'queued',
    attempts       smallint     NOT NULL DEFAULT 0,
    error_code     varchar(64),
    error_message  varchar(500),
    started_at     timestamptz,
    heartbeat_at   timestamptz,
    finished_at    timestamptz,
    created_at     timestamptz  NOT NULL DEFAULT now(),
    updated_at     timestamptz  NOT NULL DEFAULT now(),
    -- Target of the track/job foreign keys on track_comparisons.
    CONSTRAINT uq_analysis_jobs_id_track UNIQUE (id, track_id),
    CONSTRAINT ck_jobs_status CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
    CONSTRAINT ck_jobs_attempts CHECK (attempts >= 0),
    CONSTRAINT ck_jobs_state CHECK (
        (status = 'queued'    AND finished_at IS NULL) OR
        (status = 'running'   AND finished_at IS NULL AND attempts > 0
                              AND started_at IS NOT NULL AND heartbeat_at IS NOT NULL) OR
        (status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)
    ),
    CONSTRAINT ck_jobs_error CHECK (
        (status = 'failed' AND error_code IS NOT NULL) OR
        (status <> 'failed' AND error_code IS NULL AND error_message IS NULL)
    )
);

CREATE INDEX ix_jobs_track_created ON analysis_jobs (track_id, created_at DESC, id DESC);
CREATE UNIQUE INDEX uq_jobs_one_active_per_track ON analysis_jobs (track_id)
    WHERE status IN ('queued', 'running');
CREATE INDEX ix_jobs_queued ON analysis_jobs (created_at) WHERE status = 'queued';
CREATE INDEX ix_jobs_running_heartbeat ON analysis_jobs (heartbeat_at) WHERE status = 'running';

-- One result per successful job. The track is reached through the job.
CREATE TABLE audio_analysis_results (
    job_id                 uuid PRIMARY KEY REFERENCES analysis_jobs (id) ON DELETE CASCADE,
    analyzer_version       varchar(32)  NOT NULL,
    parameters             jsonb        NOT NULL,

    -- Levels are linear amplitudes; dBFS is derived when read.
    rms_amplitude          finite_float NOT NULL,
    sample_peak_amplitude  finite_float NOT NULL,
    true_peak_dbtp         finite_float,
    integrated_lufs        finite_float,

    bpm                    finite_float,
    bpm_candidates         jsonb        NOT NULL DEFAULT '[]'::jsonb,

    key_tonic              smallint,     -- 0 = C ... 11 = B
    key_mode               varchar(5),
    key_confidence         finite_float, -- heuristic, not a probability
    key_candidates         jsonb        NOT NULL DEFAULT '[]'::jsonb,

    spectral_centroid_hz   finite_float,
    spectral_bandwidth_hz  finite_float,
    zero_crossing_rate     finite_float NOT NULL,

    bass_ratio             finite_float,
    mid_ratio              finite_float,
    treble_ratio           finite_float,

    warnings               jsonb        NOT NULL DEFAULT '[]'::jsonb,
    artifact_storage_key   varchar(512) NOT NULL,

    created_at             timestamptz  NOT NULL DEFAULT now(),
    updated_at             timestamptz  NOT NULL DEFAULT now(),

    CONSTRAINT uq_results_artifact_key UNIQUE (artifact_storage_key),
    CONSTRAINT ck_results_levels CHECK (
        rms_amplitude >= 0 AND sample_peak_amplitude >= 0
        -- small tolerance for floating point rounding
        AND rms_amplitude <= sample_peak_amplitude * 1.000001
    ),
    CONSTRAINT ck_results_bpm CHECK (bpm > 0),
    CONSTRAINT ck_results_key CHECK (
        num_nulls(key_tonic, key_mode, key_confidence) IN (0, 3)
        AND key_tonic BETWEEN 0 AND 11
        AND key_mode IN ('major', 'minor')
        AND key_confidence BETWEEN 0 AND 1
    ),
    CONSTRAINT ck_results_spectral CHECK (
        spectral_centroid_hz >= 0 AND spectral_bandwidth_hz >= 0
    ),
    CONSTRAINT ck_results_zcr CHECK (zero_crossing_rate BETWEEN 0 AND 1),
    CONSTRAINT ck_results_bands CHECK (
        num_nulls(bass_ratio, mid_ratio, treble_ratio) IN (0, 3)
        AND bass_ratio BETWEEN 0 AND 1
        AND mid_ratio BETWEEN 0 AND 1
        AND treble_ratio BETWEEN 0 AND 1
        AND abs(bass_ratio + mid_ratio + treble_ratio - 1) < 0.001
    ),
    CONSTRAINT ck_results_json CHECK (
        jsonb_typeof(parameters) = 'object'
        AND jsonb_typeof(bpm_candidates) = 'array'
        AND jsonb_typeof(key_candidates) = 'array'
        AND jsonb_typeof(warnings) = 'array'
    )
);

-- Pins the exact results compared, so a saved comparison never changes.
-- Differences are calculated when read, not stored.
CREATE TABLE track_comparisons (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- Repeated from tracks so the database can enforce that both tracks share one owner.
    user_id     uuid        NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    track_a_id  uuid        NOT NULL,
    job_a_id    uuid        NOT NULL,
    track_b_id  uuid        NOT NULL,
    job_b_id    uuid        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT fk_cmp_track_a_owner FOREIGN KEY (track_a_id, user_id)
        REFERENCES tracks (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_cmp_track_b_owner FOREIGN KEY (track_b_id, user_id)
        REFERENCES tracks (id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_cmp_job_a_track FOREIGN KEY (job_a_id, track_a_id)
        REFERENCES analysis_jobs (id, track_id) ON DELETE CASCADE,
    CONSTRAINT fk_cmp_job_b_track FOREIGN KEY (job_b_id, track_b_id)
        REFERENCES analysis_jobs (id, track_id) ON DELETE CASCADE,
    CONSTRAINT fk_cmp_result_a FOREIGN KEY (job_a_id)
        REFERENCES audio_analysis_results (job_id) ON DELETE CASCADE,
    CONSTRAINT fk_cmp_result_b FOREIGN KEY (job_b_id)
        REFERENCES audio_analysis_results (job_id) ON DELETE CASCADE,
    CONSTRAINT ck_cmp_distinct_tracks CHECK (track_a_id <> track_b_id),
    -- Ordered pair: A/B and B/A are different views (delta is B minus A).
    CONSTRAINT uq_cmp_pair UNIQUE (job_a_id, job_b_id)
);

CREATE INDEX ix_cmp_user_created ON track_comparisons (user_id, created_at DESC, id DESC);
CREATE INDEX ix_cmp_track_a ON track_comparisons (track_a_id);
CREATE INDEX ix_cmp_track_b ON track_comparisons (track_b_id);
CREATE INDEX ix_cmp_job_b ON track_comparisons (job_b_id);

CREATE TRIGGER trg_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_tracks_updated_at BEFORE UPDATE ON tracks
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_jobs_updated_at BEFORE UPDATE ON analysis_jobs
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_results_updated_at BEFORE UPDATE ON audio_analysis_results
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_comparisons_updated_at BEFORE UPDATE ON track_comparisons
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

COMMIT;
