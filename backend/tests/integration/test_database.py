"""Runs against a real PostgreSQL. Each test creates and drops its own databases.

Uses the POSTGRES_* settings; the user needs permission to create databases.
"""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import AnalysisJob, Base, Track, User
from tests.integration.conftest import BACKEND, alembic_config

pytestmark = pytest.mark.integration

SCHEMA_SQL = BACKEND.parent / "database" / "schema.sql"

# One row per column, constraint, index, trigger, function and domain rule.
FINGERPRINT = {
    "columns": """
        SELECT table_name, ordinal_position, column_name, udt_name, domain_name,
               character_maximum_length, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name <> 'alembic_version'""",
    "constraints": """
        SELECT coalesce(t.relname, d.typname), c.conname, pg_get_constraintdef(c.oid)
        FROM pg_constraint c
        LEFT JOIN pg_class t ON t.oid = c.conrelid
        LEFT JOIN pg_type d ON d.oid = c.contypid
        JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE n.nspname = 'public' AND coalesce(t.relname, '') <> 'alembic_version'""",
    "indexes": """
        SELECT indexname, indexdef FROM pg_indexes
        WHERE schemaname = 'public' AND tablename <> 'alembic_version'""",
    "triggers": "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal",
    "functions": """
        SELECT proname, btrim(prosrc, E' \\n') FROM pg_proc
        WHERE pronamespace = 'public'::regnamespace""",
}


def migrated(make_database):
    url = make_database()
    command.upgrade(alembic_config(url), "head")
    return url


def run_sql_file(url, path: Path) -> None:
    engine = create_engine(url)
    raw = engine.raw_connection()
    try:
        raw.driver_connection.autocommit = True
        raw.driver_connection.execute(path.read_text(encoding="utf-8"))
    finally:
        raw.close()
        engine.dispose()


def fingerprint(url, sections=tuple(FINGERPRINT)):
    engine = create_engine(url)
    with engine.connect() as connection:
        result = {
            name: sorted(str(tuple(row)) for row in connection.execute(text(FINGERPRINT[name])))
            for name in sections
        }
    engine.dispose()
    return result


def test_migration_matches_reference_schema(make_database):
    """Holds while 0001 is the only migration; revisit when the schema changes."""
    reference = make_database()
    run_sql_file(reference, SCHEMA_SQL)
    expected = fingerprint(reference)
    url = make_database()
    command.upgrade(alembic_config(url), "0001")
    actual = fingerprint(url)
    assert all(expected.values()), "fingerprint queries returned nothing"
    for section in FINGERPRINT:
        assert actual[section] == expected[section], section


def test_models_match_migrations(make_database):
    url = migrated(make_database)
    engine = create_engine(url)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []
    engine.dispose()


def test_model_constraints_match_migrations(make_database):
    """Autogenerate ignores check constraints, so build from the models and compare."""
    from_models = make_database()
    engine = create_engine(from_models)
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE DOMAIN finite_float AS double precision CHECK "
                "(VALUE > '-Infinity'::double precision AND VALUE < 'Infinity'::double precision)"
            )
        )
        Base.metadata.create_all(connection)
    engine.dispose()
    sections = ("columns", "constraints", "indexes")
    assert fingerprint(from_models, sections) == fingerprint(migrated(make_database), sections)


def test_downgrade_removes_everything_and_upgrade_works_again(make_database):
    url = migrated(make_database)
    command.downgrade(alembic_config(url), "base")
    assert not any(fingerprint(url).values())
    command.upgrade(alembic_config(url), "head")


def test_orm_defaults_constraints_and_cascade(make_database):
    engine = create_engine(migrated(make_database))
    with Session(engine) as session:
        user = User(email="a@example.com", password_hash="x", display_name="A")
        track = Track(
            user=user,
            title="T",
            original_filename="t.wav",
            storage_key="k",
            file_format="wav",
            size_bytes=1,
            sha256="a" * 64,
            duration_seconds=1.0,
            sample_rate_hz=44100,
            channel_count=2,
        )
        track.jobs.append(AnalysisJob())
        session.add(user)
        session.commit()
        assert track.jobs[0].status == "queued"

        session.add(AnalysisJob(track_id=track.id))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.delete(session.get(User, user.id))
        session.commit()
        assert session.scalars(select(AnalysisJob)).all() == []
    engine.dispose()


def test_ready_requires_migrations(make_database, base_settings):
    url = make_database()
    app_settings = base_settings.model_copy(update={"postgres_db": url.database})
    with TestClient(create_app(app_settings)) as client:
        assert client.get("/api/v1/health/ready").status_code == 503
        command.upgrade(alembic_config(url), "head")
        assert client.get("/api/v1/health/ready").status_code == 200
