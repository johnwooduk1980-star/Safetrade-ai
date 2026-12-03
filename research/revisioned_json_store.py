"""Research-only revisioned JSON state store.

This module is deliberately not integrated into the Streamlit app or PaperBroker.
It demonstrates cross-process compare-and-swap persistence with an OS advisory
lock. A stale session is rejected rather than silently overwriting newer state.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class ConcurrentStateUpdate(RuntimeError):
    """Raised when a caller attempts to save a stale state snapshot."""


@contextmanager
def _exclusive_file_lock(lock_path: Path) -> Iterator[None]:
    """Hold an OS-level exclusive lock across processes on Windows and POSIX."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        if os.name == "nt":
            import msvcrt

            lock_file.seek(0)
            if lock_file.read(1) == b"":
                lock_file.seek(0)
                lock_file.write(b"0")
                lock_file.flush()
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


class RevisionedJsonStore:
    """Small JSON store with atomic writes and stale-snapshot rejection.

    The revision is a SHA-256 digest of the exact bytes read. Callers must pass
    that revision back when saving. This prevents lost updates; it does not
    merge concurrent changes or make an entire multi-step trading operation
    transactional. Callers must reload and reconcile after a conflict.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")

    @staticmethod
    def _revision(raw: bytes | None) -> str | None:
        return hashlib.sha256(raw).hexdigest() if raw is not None else None

    def read(self) -> tuple[dict[str, Any], str | None]:
        with _exclusive_file_lock(self.lock_path):
            raw = self.path.read_bytes() if self.path.exists() else None
            state = json.loads(raw.decode("utf-8")) if raw is not None else {}
            if not isinstance(state, dict):
                raise ValueError("Persisted state must be a JSON object.")
            return state, self._revision(raw)

    def compare_and_swap(
        self, expected_revision: str | None, state: dict[str, Any]
    ) -> str:
        if not isinstance(state, dict):
            raise ValueError("State must be a dictionary.")
        # Validate serialisation before acquiring the lock or touching disk.
        payload = json.dumps(
            state, indent=2, allow_nan=False, sort_keys=True
        ).encode("utf-8")
        with _exclusive_file_lock(self.lock_path):
            current = self.path.read_bytes() if self.path.exists() else None
            actual_revision = self._revision(current)
            if actual_revision != expected_revision:
                raise ConcurrentStateUpdate(
                    "Paper state changed since it was loaded; reload and "
                    "reconcile before retrying the update."
                )
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    dir=str(self.path.parent),
                    prefix=f".{self.path.name}.",
                    suffix=".tmp",
                    delete=False,
                ) as handle:
                    temporary_path = Path(handle.name)
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary_path, self.path)
                temporary_path = None
            finally:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)
            return self._revision(payload)  # type: ignore[return-value]
