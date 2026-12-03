-- Constraint, cascade and trigger tests. Run after schema.sql on an empty database.
\set QUIET on
BEGIN;

-- Passes only if the statement fails with the expected SQLSTATE.
CREATE FUNCTION pg_temp.expect_error(label text, stmt text, state text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE stmt;
    EXCEPTION WHEN OTHERS THEN
        IF SQLSTATE <> state THEN
            RAISE EXCEPTION 'FAIL %: expected %, got % (%)', label, state, SQLSTATE, SQLERRM;
        END IF;
        RAISE NOTICE 'ok   %', label;
        RETURN;
    END;
    RAISE EXCEPTION 'FAIL %: statement succeeded', label;
END;
$$;

CREATE FUNCTION pg_temp.expect_true(label text, passed boolean) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    IF passed IS NOT TRUE THEN RAISE EXCEPTION 'FAIL %', label; END IF;
    RAISE NOTICE 'ok   %', label;
END;
$$;

-- Fixtures: users 1 and 2; tracks 1 and 2 belong to user 1, track 3 to user 2.
INSERT INTO users (id, email, password_hash, display_name, updated_at) VALUES
 ('00000000-0000-0000-0000-000000000001', 'a@example.com', 'x', 'A', '2000-01-01'),
 ('00000000-0000-0000-0000-000000000002', 'b@example.com', 'x', 'B', '2000-01-01');

INSERT INTO tracks (id, user_id, title, original_filename, storage_key, file_format,
                    size_bytes, sha256, duration_seconds, sample_rate_hz, channel_count)
SELECT ('10000000-0000-0000-0000-00000000000' || n)::uuid,
       ('00000000-0000-0000-0000-00000000000' || CASE WHEN n = 3 THEN 2 ELSE 1 END)::uuid,
       'T' || n, 't.wav', 'k' || n, 'wav', 100, repeat('a', 64), 10, 44100, 2
FROM generate_series(1, 3) n;

INSERT INTO analysis_jobs (id, track_id, status, attempts, finished_at)
SELECT ('20000000-0000-0000-0000-00000000000' || n)::uuid,
       ('10000000-0000-0000-0000-00000000000' || n)::uuid, 'succeeded', 1, now()
FROM generate_series(1, 3) n;

INSERT INTO audio_analysis_results (job_id, analyzer_version, parameters, rms_amplitude,
    sample_peak_amplitude, zero_crossing_rate, artifact_storage_key)
SELECT id, '0.1.0', '{}', 0.1, 0.5, 0.05, 'art-' || id FROM analysis_jobs;

-- Silent audio: unmeasurable values are NULL.
SELECT pg_temp.expect_true('nullable measurements accepted',
    (SELECT count(*) = 3 FROM audio_analysis_results
     WHERE bpm IS NULL AND key_tonic IS NULL AND bass_ratio IS NULL AND integrated_lufs IS NULL));

SELECT pg_temp.expect_error('duplicate email',
 $q$INSERT INTO users (email, password_hash, display_name) VALUES ('a@example.com','x','C')$q$, '23505');
SELECT pg_temp.expect_error('uppercase email',
 $q$INSERT INTO users (email, password_hash, display_name) VALUES ('C@example.com','x','C')$q$, '23514');
SELECT pg_temp.expect_error('unsupported format',
 $q$UPDATE tracks SET file_format = 'ogg'$q$, '23514');
SELECT pg_temp.expect_error('zero duration',
 $q$UPDATE tracks SET duration_seconds = 0$q$, '23514');
SELECT pg_temp.expect_error('NaN duration',
 $q$UPDATE tracks SET duration_seconds = 'NaN'$q$, '23514');
SELECT pg_temp.expect_error('infinite loudness',
 $q$UPDATE audio_analysis_results SET integrated_lufs = '-Infinity'$q$, '23514');
SELECT pg_temp.expect_error('RMS above peak',
 $q$UPDATE audio_analysis_results SET rms_amplitude = 0.9$q$, '23514');
SELECT pg_temp.expect_error('partial key',
 $q$UPDATE audio_analysis_results SET key_tonic = 1$q$, '23514');
SELECT pg_temp.expect_error('key tonic out of range',
 $q$UPDATE audio_analysis_results SET key_tonic = 12, key_mode = 'major', key_confidence = 0.5$q$, '23514');
SELECT pg_temp.expect_error('partial bands',
 $q$UPDATE audio_analysis_results SET bass_ratio = 1$q$, '23514');
SELECT pg_temp.expect_error('bands not summing to 1',
 $q$UPDATE audio_analysis_results SET bass_ratio = 0.5, mid_ratio = 0.5, treble_ratio = 0.5$q$, '23514');
SELECT pg_temp.expect_error('failed job without error code',
 $q$UPDATE analysis_jobs SET status = 'failed'$q$, '23514');
SELECT pg_temp.expect_error('running job without heartbeat',
 $q$INSERT INTO analysis_jobs (track_id, status, attempts, started_at)
    VALUES ('10000000-0000-0000-0000-000000000001', 'running', 1, now())$q$, '23514');

INSERT INTO analysis_jobs (id, track_id)
VALUES ('20000000-0000-0000-0000-000000000009', '10000000-0000-0000-0000-000000000001');
SELECT pg_temp.expect_error('second active job on one track',
 $q$INSERT INTO analysis_jobs (track_id) VALUES ('10000000-0000-0000-0000-000000000001')$q$, '23505');

-- Comparisons: (user, track A, job A, track B, job B)
CREATE FUNCTION pg_temp.cmp(u int, ta int, ja int, tb int, jb int) RETURNS text
LANGUAGE sql AS $$
 SELECT format('INSERT INTO track_comparisons (user_id, track_a_id, job_a_id, track_b_id, job_b_id)
                VALUES (%L,%L,%L,%L,%L)',
   '00000000-0000-0000-0000-00000000000' || u,
   '10000000-0000-0000-0000-00000000000' || ta, '20000000-0000-0000-0000-00000000000' || ja,
   '10000000-0000-0000-0000-00000000000' || tb, '20000000-0000-0000-0000-00000000000' || jb)
$$;

SELECT pg_temp.expect_error('compare another user''s track', pg_temp.cmp(1,1,1,3,3), '23503');
SELECT pg_temp.expect_error('job from the wrong track',      pg_temp.cmp(1,1,2,2,1), '23503');
SELECT pg_temp.expect_error('job without a result',          pg_temp.cmp(1,1,9,2,2), '23503');
SELECT pg_temp.expect_error('track compared with itself',    pg_temp.cmp(1,1,1,1,1), '23514');
DO $$ BEGIN EXECUTE pg_temp.cmp(1,1,1,2,2); END $$;
SELECT pg_temp.expect_error('duplicate comparison',          pg_temp.cmp(1,1,1,2,2), '23505');

UPDATE users SET display_name = 'A2' WHERE email = 'a@example.com';
SELECT pg_temp.expect_true('updated_at trigger',
    (SELECT updated_at > '2020-01-01' FROM users WHERE email = 'a@example.com'));

DELETE FROM tracks WHERE id = '10000000-0000-0000-0000-000000000002';
SELECT pg_temp.expect_true('track delete cascades to jobs, results, comparisons',
    (SELECT count(*) FROM analysis_jobs WHERE track_id = '10000000-0000-0000-0000-000000000002') = 0
    AND (SELECT count(*) FROM audio_analysis_results) = 2
    AND (SELECT count(*) FROM track_comparisons) = 0);
SELECT pg_temp.expect_true('other track survives',
    (SELECT count(*) = 2 FROM tracks));

-- Recreate a comparison, then delete the whole account.
INSERT INTO tracks (id, user_id, title, original_filename, storage_key, file_format,
                    size_bytes, sha256, duration_seconds, sample_rate_hz, channel_count)
VALUES ('10000000-0000-0000-0000-000000000004', '00000000-0000-0000-0000-000000000001',
        'T4', 't.wav', 'k4', 'wav', 100, repeat('a', 64), 10, 44100, 2);
INSERT INTO analysis_jobs (id, track_id, status, attempts, finished_at)
VALUES ('20000000-0000-0000-0000-000000000004', '10000000-0000-0000-0000-000000000004',
        'succeeded', 1, now());
INSERT INTO audio_analysis_results (job_id, analyzer_version, parameters, rms_amplitude,
    sample_peak_amplitude, zero_crossing_rate, artifact_storage_key)
VALUES ('20000000-0000-0000-0000-000000000004', '0.1.0', '{}', 0, 0, 0, 'art-4');
DO $$ BEGIN EXECUTE pg_temp.cmp(1,1,1,4,4); END $$;

DELETE FROM users WHERE email = 'a@example.com';
SELECT pg_temp.expect_true('user delete removes only that user''s data',
    (SELECT count(*) FROM tracks) = 1
    AND (SELECT count(*) FROM analysis_jobs) = 1
    AND (SELECT count(*) FROM audio_analysis_results) = 1
    AND (SELECT count(*) FROM track_comparisons) = 0);

ROLLBACK;
\echo 'ALL SCHEMA TESTS PASSED'
