"""Initial schema: users, tracks, jobs, results, comparisons.

A frozen snapshot: it must not import the application models, which will change.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

FLOAT = postgresql.DOMAIN("finite_float", postgresql.DOUBLE_PRECISION(), create_type=False)
JSON = postgresql.JSONB()

# In creation order, with each table's updated_at trigger.
TRIGGERS = {
    "users": "trg_users_updated_at",
    "tracks": "trg_tracks_updated_at",
    "analysis_jobs": "trg_jobs_updated_at",
    "audio_analysis_results": "trg_results_updated_at",
    "track_comparisons": "trg_comparisons_updated_at",
}


def col(name, type_, *, null=False, default=None):
    server_default = sa.text(default) if default is not None else None
    return sa.Column(name, type_, nullable=null, server_default=server_default)


def pk_id():
    return col("id", sa.Uuid(), default="gen_random_uuid()")


def timestamps():
    return (
        col("created_at", sa.DateTime(timezone=True), default="now()"),
        col("updated_at", sa.DateTime(timezone=True), default="now()"),
    )


def fk(table, columns, target, target_columns, name=None):
    return sa.ForeignKeyConstraint(
        columns,
        [f"{target}.{c}" for c in target_columns],
        name=name or f"{table}_{columns[0]}_fkey",
        ondelete="CASCADE",
    )


def check(name, condition):
    return sa.CheckConstraint(condition, name=name)


def newest_first(name, table, owner):
    op.create_index(name, table, [owner, sa.text("created_at DESC"), sa.text("id DESC")])


def partial_index(name, column, where, unique=False):
    op.create_index(name, "analysis_jobs", [column], unique=unique, postgresql_where=sa.text(where))


def upgrade() -> None:
    op.execute(
        "CREATE DOMAIN finite_float AS double precision CHECK "
        "(VALUE > '-Infinity'::double precision AND VALUE < 'Infinity'::double precision)"
    )
    op.execute(
        """CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$"""
    )
    create_users()
    create_tracks()
    create_jobs()
    create_results()
    create_comparisons()
    for table, trigger in TRIGGERS.items():
        op.execute(
            f"CREATE TRIGGER {trigger} BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def create_users():
    op.create_table(
        "users",
        pk_id(),
        col("email", sa.String(320)),
        col("password_hash", sa.Text()),
        col("display_name", sa.String(80)),
        col("token_version", sa.Integer(), default="0"),
        col("is_active", sa.Boolean(), default="true"),
        *timestamps(),
        sa.PrimaryKeyConstraint("id", name="users_pkey"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        check("ck_users_email_normalized", "email = lower(btrim(email)) AND email <> ''"),
        check("ck_users_display_name", "btrim(display_name) <> ''"),
        check("ck_users_token_version", "token_version >= 0"),
    )


def create_tracks():
    op.create_table(
        "tracks",
        pk_id(),
        col("user_id", sa.Uuid()),
        col("title", sa.String(200)),
        col("original_filename", sa.String(255)),
        col("storage_key", sa.String(512)),
        col("file_format", sa.String(4)),
        col("size_bytes", sa.BigInteger()),
        col("sha256", sa.CHAR(64)),
        col("duration_seconds", FLOAT),
        col("sample_rate_hz", sa.Integer()),
        col("channel_count", sa.SmallInteger()),
        *timestamps(),
        sa.PrimaryKeyConstraint("id", name="tracks_pkey"),
        fk("tracks", ["user_id"], "users", ["id"]),
        sa.UniqueConstraint("storage_key", name="uq_tracks_storage_key"),
        sa.UniqueConstraint("id", "user_id", name="uq_tracks_id_user"),
        check("ck_tracks_title", "btrim(title) <> ''"),
        check("ck_tracks_format", "file_format IN ('mp3', 'wav', 'flac')"),
        check("ck_tracks_size", "size_bytes > 0"),
        check("ck_tracks_sha256", "sha256 ~ '^[0-9a-f]{64}$'"),
        check("ck_tracks_duration", "duration_seconds > 0"),
        check("ck_tracks_sample_rate", "sample_rate_hz BETWEEN 8000 AND 384000"),
        check("ck_tracks_channels", "channel_count BETWEEN 1 AND 8"),
    )
    newest_first("ix_tracks_user_created", "tracks", "user_id")


def create_jobs():
    op.create_table(
        "analysis_jobs",
        pk_id(),
        col("track_id", sa.Uuid()),
        col("status", sa.String(16), default="'queued'"),
        col("attempts", sa.SmallInteger(), default="0"),
        col("error_code", sa.String(64), null=True),
        col("error_message", sa.String(500), null=True),
        col("started_at", sa.DateTime(timezone=True), null=True),
        col("heartbeat_at", sa.DateTime(timezone=True), null=True),
        col("finished_at", sa.DateTime(timezone=True), null=True),
        *timestamps(),
        sa.PrimaryKeyConstraint("id", name="analysis_jobs_pkey"),
        fk("analysis_jobs", ["track_id"], "tracks", ["id"]),
        sa.UniqueConstraint("id", "track_id", name="uq_analysis_jobs_id_track"),
        check("ck_jobs_status", "status IN ('queued', 'running', 'succeeded', 'failed')"),
        check("ck_jobs_attempts", "attempts >= 0"),
        check(
            "ck_jobs_state",
            "(status = 'queued' AND finished_at IS NULL) OR "
            "(status = 'running' AND finished_at IS NULL AND attempts > 0 "
            "AND started_at IS NOT NULL AND heartbeat_at IS NOT NULL) OR "
            "(status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)",
        ),
        check(
            "ck_jobs_error",
            "(status = 'failed' AND error_code IS NOT NULL) OR "
            "(status <> 'failed' AND error_code IS NULL AND error_message IS NULL)",
        ),
    )
    newest_first("ix_jobs_track_created", "analysis_jobs", "track_id")
    partial_index(
        "uq_jobs_one_active_per_track",
        "track_id",
        "status IN ('queued', 'running')",
        unique=True,
    )
    partial_index("ix_jobs_queued", "created_at", "status = 'queued'")
    partial_index("ix_jobs_running_heartbeat", "heartbeat_at", "status = 'running'")


def create_results():
    op.create_table(
        "audio_analysis_results",
        col("job_id", sa.Uuid()),
        col("analyzer_version", sa.String(32)),
        col("parameters", JSON),
        col("rms_amplitude", FLOAT),
        col("sample_peak_amplitude", FLOAT),
        col("true_peak_dbtp", FLOAT, null=True),
        col("integrated_lufs", FLOAT, null=True),
        col("bpm", FLOAT, null=True),
        col("bpm_candidates", JSON, default="'[]'::jsonb"),
        col("key_tonic", sa.SmallInteger(), null=True),
        col("key_mode", sa.String(5), null=True),
        col("key_confidence", FLOAT, null=True),
        col("key_candidates", JSON, default="'[]'::jsonb"),
        col("spectral_centroid_hz", FLOAT, null=True),
        col("spectral_bandwidth_hz", FLOAT, null=True),
        col("zero_crossing_rate", FLOAT),
        col("bass_ratio", FLOAT, null=True),
        col("mid_ratio", FLOAT, null=True),
        col("treble_ratio", FLOAT, null=True),
        col("warnings", JSON, default="'[]'::jsonb"),
        col("artifact_storage_key", sa.String(512)),
        *timestamps(),
        sa.PrimaryKeyConstraint("job_id", name="audio_analysis_results_pkey"),
        fk("audio_analysis_results", ["job_id"], "analysis_jobs", ["id"]),
        sa.UniqueConstraint("artifact_storage_key", name="uq_results_artifact_key"),
        check(
            "ck_results_levels",
            "rms_amplitude >= 0 AND sample_peak_amplitude >= 0 "
            "AND rms_amplitude <= sample_peak_amplitude * 1.000001",
        ),
        check("ck_results_bpm", "bpm > 0"),
        check(
            "ck_results_key",
            "num_nulls(key_tonic, key_mode, key_confidence) IN (0, 3) "
            "AND key_tonic BETWEEN 0 AND 11 "
            "AND key_mode IN ('major', 'minor') "
            "AND key_confidence BETWEEN 0 AND 1",
        ),
        check("ck_results_spectral", "spectral_centroid_hz >= 0 AND spectral_bandwidth_hz >= 0"),
        check("ck_results_zcr", "zero_crossing_rate BETWEEN 0 AND 1"),
        check(
            "ck_results_bands",
            "num_nulls(bass_ratio, mid_ratio, treble_ratio) IN (0, 3) "
            "AND bass_ratio BETWEEN 0 AND 1 "
            "AND mid_ratio BETWEEN 0 AND 1 "
            "AND treble_ratio BETWEEN 0 AND 1 "
            "AND abs(bass_ratio + mid_ratio + treble_ratio - 1) < 0.001",
        ),
        check(
            "ck_results_json",
            "jsonb_typeof(parameters) = 'object' "
            "AND jsonb_typeof(bpm_candidates) = 'array' "
            "AND jsonb_typeof(key_candidates) = 'array' "
            "AND jsonb_typeof(warnings) = 'array'",
        ),
    )


def create_comparisons():
    table = "track_comparisons"
    side_constraints = []
    for side in ("a", "b"):
        track, job = f"track_{side}_id", f"job_{side}_id"
        side_constraints += [
            fk(
                table,
                [track, "user_id"],
                "tracks",
                ["id", "user_id"],
                f"fk_cmp_track_{side}_owner",
            ),
            fk(
                table,
                [job, track],
                "analysis_jobs",
                ["id", "track_id"],
                f"fk_cmp_job_{side}_track",
            ),
            fk(table, [job], "audio_analysis_results", ["job_id"], f"fk_cmp_result_{side}"),
        ]
    op.create_table(
        table,
        pk_id(),
        col("user_id", sa.Uuid()),
        col("track_a_id", sa.Uuid()),
        col("job_a_id", sa.Uuid()),
        col("track_b_id", sa.Uuid()),
        col("job_b_id", sa.Uuid()),
        *timestamps(),
        sa.PrimaryKeyConstraint("id", name="track_comparisons_pkey"),
        fk(table, ["user_id"], "users", ["id"]),
        *side_constraints,
        check("ck_cmp_distinct_tracks", "track_a_id <> track_b_id"),
        sa.UniqueConstraint("job_a_id", "job_b_id", name="uq_cmp_pair"),
    )
    newest_first("ix_cmp_user_created", table, "user_id")
    op.create_index("ix_cmp_track_a", table, ["track_a_id"])
    op.create_index("ix_cmp_track_b", table, ["track_b_id"])
    op.create_index("ix_cmp_job_b", table, ["job_b_id"])


def downgrade() -> None:
    # Dropping a table also drops its indexes and triggers.
    for table in reversed(TRIGGERS):
        op.drop_table(table)
    op.execute("DROP FUNCTION set_updated_at()")
    op.execute("DROP DOMAIN finite_float")
