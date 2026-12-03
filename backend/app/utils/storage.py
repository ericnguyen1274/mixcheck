"""File storage. Keys are relative paths built from server-generated IDs."""

import os
import re
import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Protocol

SAFE_KEY = re.compile(r"[a-z0-9_-]+(/[a-z0-9_-]+)*(\.[a-z0-9]+)*")


class Storage(Protocol):
    """An S3-compatible backend would implement these methods."""

    def save(self, key: str, source: Path) -> None: ...
    def write_bytes(self, key: str, data: bytes) -> None: ...
    def local_path(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...
    def iter_keys(self) -> Iterator[tuple[str, float]]: ...


class LocalStorage:
    STAGING = "tmp"

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()

    def local_path(self, key: str) -> Path:
        if not SAFE_KEY.fullmatch(key):
            raise ValueError("Invalid storage key")
        return self.root / key

    def staging_path(self, suffix: str = "") -> Path:
        """A temporary path on the same filesystem, so the final move is atomic."""
        directory = self.root / self.STAGING
        directory.mkdir(parents=True, exist_ok=True)
        return directory / f"{uuid.uuid4().hex}{suffix}"

    def save(self, key: str, source: Path) -> None:
        target = self.local_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)

    def write_bytes(self, key: str, data: bytes) -> None:
        staged = self.staging_path()
        staged.write_bytes(data)
        self.save(key, staged)

    def delete(self, key: str) -> None:
        path = self.local_path(key)
        path.unlink(missing_ok=True)
        # Remove directories that are now empty.
        parent = path.parent
        while parent != self.root:
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent

    def iter_keys(self) -> Iterator[tuple[str, float]]:
        """Yield (key, modification time) for every stored file, staging files included."""
        for directory, _, names in os.walk(self.root):
            for name in names:
                path = Path(directory) / name
                try:
                    modified = path.stat().st_mtime
                except FileNotFoundError:
                    continue
                yield path.relative_to(self.root).as_posix(), modified
