"""Deletes stored files that no database row refers to.

Run with: python -m app.workers.cleanup [--min-age-hours 24] [--dry-run]
The age limit protects uploads and analyses that are still in progress.
"""

import argparse
import logging
import time

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import build_engine, build_session_factory
from app.core.logging import configure_logging
from app.repositories import tracks
from app.utils.storage import LocalStorage

logger = logging.getLogger("app.cleanup")


def remove_orphans(
    session: Session, storage: LocalStorage, min_age_seconds: float, dry_run: bool = False
) -> list[str]:
    cutoff = time.time() - min_age_seconds
    # List files before reading the database, so a file saved in between is not missed.
    old = [key for key, modified in storage.iter_keys() if modified <= cutoff]
    referenced = tracks.referenced_keys(session)
    orphans = [key for key in old if key not in referenced]
    if not dry_run:
        for key in orphans:
            storage.delete(key)
    return orphans


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--min-age-hours", type=float, default=24.0)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args()
    if options.min_age_hours < 1 and not options.dry_run:
        parser.error("--min-age-hours below 1 could delete files in use")

    settings = get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    with build_session_factory(engine)() as session:
        orphans = remove_orphans(
            session,
            LocalStorage(settings.storage_dir),
            options.min_age_hours * 3600,
            options.dry_run,
        )
    logger.info("%s %d orphaned file(s)", "Found" if options.dry_run else "Removed", len(orphans))
    engine.dispose()


if __name__ == "__main__":
    main()
