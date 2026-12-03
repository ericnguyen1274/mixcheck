"""Lyrics jobs: transcription and translation.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)


def col(name, type_, *, null=False, default=None):
    server_default = sa.text(default) if default is not None else None
    return sa.Column(name, type_, nullable=null, server_default=server_default)


def index(name, columns, where=None, unique=False):
    condition = sa.text(where) if where else None
    op.create_index(name, "lyrics_jobs", columns, unique=unique, postgresql_where=condition)


def upgrade() -> None:
    op.create_table(
        "lyrics_jobs",
        col("id", sa.Uuid(), default="gen_random_uuid()"),
        col("track_id", sa.Uuid()),
        col("target_language", sa.String(8)),
        col("status", sa.String(16), default="'queued'"),
        col("attempts", sa.SmallInteger(), default="0"),
        col("error_code", sa.String(64), null=True),
        col("error_message", sa.String(500), null=True),
        col("supplied", postgresql.JSONB(), null=True),
        col("result", postgresql.JSONB(), null=True),
        col("started_at", TIME, null=True),
        col("heartbeat_at", TIME, null=True),
        col("finished_at", TIME, null=True),
        col("created_at", TIME, default="now()"),
        col("updated_at", TIME, default="now()"),
        sa.PrimaryKeyConstraint("id", name="lyrics_jobs_pkey"),
        sa.ForeignKeyConstraint(
            ["track_id"], ["tracks.id"], name="lyrics_jobs_track_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ck_lyrics_jobs_status",
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_lyrics_jobs_attempts"),
        sa.CheckConstraint(
            "(status = 'queued' AND finished_at IS NULL) OR "
            "(status = 'running' AND finished_at IS NULL AND attempts > 0 "
            "AND started_at IS NOT NULL AND heartbeat_at IS NOT NULL) OR "
            "(status IN ('succeeded', 'failed') AND finished_at IS NOT NULL)",
            name="ck_lyrics_jobs_state",
        ),
        sa.CheckConstraint(
            "(status = 'failed' AND error_code IS NOT NULL) OR "
            "(status <> 'failed' AND error_code IS NULL AND error_message IS NULL)",
            name="ck_lyrics_jobs_error",
        ),
        sa.CheckConstraint(
            "(status = 'succeeded') = (result IS NOT NULL)", name="ck_lyrics_jobs_result"
        ),
    )
    index("ix_lyrics_jobs_track_created", ["track_id", sa.text("created_at DESC")])
    index(
        "uq_lyrics_jobs_one_active_per_track",
        ["track_id"],
        where="status IN ('queued', 'running')",
        unique=True,
    )
    index("ix_lyrics_jobs_queued", ["created_at"], where="status = 'queued'")
    index("ix_lyrics_jobs_running_heartbeat", ["heartbeat_at"], where="status = 'running'")
    op.execute(
        "CREATE TRIGGER trg_lyrics_jobs_updated_at BEFORE UPDATE ON lyrics_jobs "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def downgrade() -> None:
    op.drop_table("lyrics_jobs")
