"""The analysis worker. Run with: python -m app.workers.runner

It polls the job table, runs each analysis in a child process with a time limit, and
saves the outcome. A hang or crash in audio code cannot take the worker down.
"""

import argparse
import logging
import multiprocessing
import signal
import threading
import time
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.analyzers.pipeline import analyze_file
from app.analyzers.types import AnalysisOutput
from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory
from app.core.logging import configure_logging
from app.lyrics.pipeline import process_lyrics
from app.lyrics.types import LyricsError
from app.services import analyses, lyrics
from app.utils.ffmpeg import MediaError
from app.utils.storage import LocalStorage

logger = logging.getLogger("app.worker")
Analyze = Callable[[Path, str], AnalysisOutput]
QUEUES = ("analysis", "lyrics")


def _child(pipe: Connection, task: Callable, args: tuple, failure_code: str, level: str) -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # the parent handles shutdown
    configure_logging(level)
    try:
        pipe.send(("ok", task(*args)))
    except MediaError:
        logger.exception("Decoding failed")
        pipe.send(("error", "decode_failed"))
    except LyricsError as error:
        pipe.send(("error", error.code))
    except Exception:
        logger.exception("Job process failed")
        pipe.send(("error", failure_code))
    finally:
        pipe.close()


class Worker:
    def __init__(
        self,
        settings: Settings,
        sessions: sessionmaker[Session],
        analyze: Analyze = analyze_file,
        lyrics_task: Callable[..., dict] = process_lyrics,
        queues: tuple[str, ...] = QUEUES,
    ) -> None:
        self.settings = settings
        self.sessions = sessions
        self.storage = LocalStorage(settings.storage_dir)
        self.analyze = analyze
        self.lyrics_task = lyrics_task
        self.queues = queues
        self.stopping = threading.Event()
        self.context = multiprocessing.get_context("forkserver")
        # Import the audio libraries once, not for every job.
        self.context.set_forkserver_preload(["app.analyzers.pipeline"])

    def run_forever(self) -> None:
        logger.info("Worker started")
        next_recovery = 0.0
        while not self.stopping.is_set():
            try:
                if time.monotonic() >= next_recovery:
                    self.recover()
                    next_recovery = time.monotonic() + self.settings.job_stale_seconds / 2
                if self.run_once():
                    continue
            except SQLAlchemyError:
                logger.exception("Database error; retrying")
            except Exception:
                logger.exception("Unexpected worker error; retrying")
            self.stopping.wait(self.settings.worker_poll_seconds)
        logger.info("Worker stopped")

    def recover(self) -> None:
        with self.sessions() as session:
            for service in (analyses, lyrics):
                service.recover_stale(
                    session, self.settings.job_stale_seconds, self.settings.job_max_attempts
                )

    def run_once(self) -> bool:
        """Process one job. Returns False if this worker's queues are empty."""
        # Analyses come first: they take seconds, lyrics can take minutes.
        runners = {"analysis": self._run_analysis, "lyrics": self._run_lyrics}
        return any(runners[name]() for name in QUEUES if name in self.queues)

    def _run_analysis(self) -> bool:
        with self.sessions() as session:
            claimed = analyses.claim(session)
        if not claimed:
            return False
        job_id, attempt, key, file_format = claimed
        extra = {"job_id": str(job_id)}
        logger.info("Job started", extra=extra)

        path = self.storage.local_path(key)
        if not path.is_file():
            outcome = ("error", "file_missing")
        else:
            outcome = self._execute(
                job_id,
                attempt,
                (self.analyze, (path, file_format), "analysis_failed"),
                analyses.heartbeat,
                self.settings.job_timeout_seconds,
            )

        with self.sessions() as session:
            if outcome[0] == "ok":
                try:
                    saved = analyses.complete(session, self.storage, job_id, attempt, outcome[1])
                    logger.info("Job %s", "succeeded" if saved else "discarded", extra=extra)
                except Exception:
                    logger.exception("Could not save the result", extra=extra)
                    session.rollback()
                    analyses.fail(session, job_id, attempt, "analysis_failed")
            elif outcome[0] == "error":
                analyses.fail(session, job_id, attempt, outcome[1])
                logger.warning("Job failed: %s", outcome[1], extra=extra)
            elif outcome[0] == "stopped":
                analyses.release(session, job_id, attempt)
            else:
                logger.info("Job abandoned: deleted or taken over", extra=extra)
        return True

    def _run_lyrics(self) -> bool:
        with self.sessions() as session:
            claimed = lyrics.claim(session)
        if not claimed:
            return False
        job_id, attempt, key, file_format, language, supplied = claimed
        extra = {"job_id": str(job_id)}
        logger.info("Lyrics job started", extra=extra)

        path = self.storage.local_path(key)
        if not path.is_file():
            outcome = ("error", "file_missing")
        else:
            arguments = (path, file_format, language, supplied, self.settings.lyrics_options)
            outcome = self._execute(
                job_id,
                attempt,
                (self.lyrics_task, arguments, "lyrics_failed"),
                lyrics.heartbeat,
                self.settings.lyrics_timeout_seconds,
            )

        with self.sessions() as session:
            if outcome[0] == "ok":
                try:
                    lyrics.complete(session, job_id, attempt, outcome[1])
                    logger.info("Lyrics job succeeded", extra=extra)
                except Exception:
                    logger.exception("Could not save the lyrics", extra=extra)
                    session.rollback()
                    lyrics.fail(session, job_id, attempt, "lyrics_failed")
            elif outcome[0] == "error":
                lyrics.fail(session, job_id, attempt, outcome[1])
                logger.warning("Lyrics job failed: %s", outcome[1], extra=extra)
            elif outcome[0] == "stopped":
                lyrics.release(session, job_id, attempt)
        return True

    def _execute(self, job_id, attempt: int, work: tuple, heartbeat: Callable, timeout: float):
        receiver, sender = self.context.Pipe(duplex=False)
        process = self.context.Process(
            target=_child,
            args=(sender, *work, self.settings.log_level),
            daemon=True,
        )
        process.start()
        sender.close()
        deadline = time.monotonic() + timeout
        next_beat = time.monotonic() + self.settings.worker_heartbeat_seconds
        try:
            while True:
                if receiver.poll(0.2):
                    try:
                        return receiver.recv()
                    except EOFError:
                        return ("error", "worker_crashed")
                if self.stopping.is_set():
                    return ("stopped", None)
                if time.monotonic() >= deadline:
                    return ("error", "timeout")
                if time.monotonic() >= next_beat:
                    next_beat = time.monotonic() + self.settings.worker_heartbeat_seconds
                    with self.sessions() as session:
                        if not heartbeat(session, job_id, attempt):
                            return ("superseded", None)
        finally:
            process.join(timeout=2)
            if process.is_alive():
                process.kill()
                process.join()
            receiver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Process queued jobs.")
    parser.add_argument("--only", choices=QUEUES, help="serve one queue (default: both)")
    only = parser.parse_args().only
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = build_engine(settings)
    queues = (only,) if only else QUEUES
    worker = Worker(settings, build_session_factory(engine), queues=queues)
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: worker.stopping.set())
    try:
        worker.run_forever()
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
