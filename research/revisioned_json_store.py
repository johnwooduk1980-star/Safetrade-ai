"""Research-only revisioned JSON state store.

This research-only module provides cross-process compare-and-swap persistence
with an OS advisory lock. A stale session is rejected rather than silently
overwriting newer state.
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


class CommitOutcomeUnknown(OSError):
    """Replacement is visible, but parent-directory durability was not confirmed."""

    def __init__(self, path: Path, revision: int):
        self.path = Path(path)
        self.revision = revision
        super().__init__(
            f"State revision {revision} replaced at {self.path}, but syncing "
            "the parent directory failed; reload before deciding whether to retry."
        )


def _fsync_parent_directory(path: Path, revision: int) -> None:
    """Persist a rename on POSIX; report uncertainty if post-replace sync fails."""
    if os.name == "nt":
        # Python/Windows does not expose a portable parent-directory fsync
        # contract equivalent to POSIX. Atomic replacement still applies.
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    try:
        directory_fd = os.open(str(path.parent), flags)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as exc:
        raise CommitOutcomeUnknown(path, revision) from exc


@contextmanager
def _exclusive_file_lock(lock_path: Path) -> Iterator[None]:
    """Hold an OS-level exclusive lock across processes on Windows and POSIX."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as lock_file:
        if os.name == "nt":
            import msvcrt

            # Lock byte zero directly. Do not read or initialise that byte:
            # another process holding the byte-range lock may cause Windows
            # to reject even a read of the locked byte with PermissionError.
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

    The embedded monotonic revision is returned to callers. This prevents stale
    writes, including ABA changes; it does not merge concurrent changes or make
    a multi-step trading operation transactional. Callers must reload and
    reconcile after a conflict.

    The store guarantees an atomic file replacement and rejects stale revisions.
    The dashboard must wrap multi-ticker execution in its own in-memory rollback
    boundary before calling compare_and_swap; this class cannot undo broker
    mutations that occurred before a failed persistence operation.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")

    @staticmethod
    def _decode(raw: bytes | None) -> tuple[dict[str, Any], int | str | None]:
        if raw is None:
            return {}, None
        document = json.loads(raw.decode("utf-8"))
        if not isinstance(document, dict):
            raise ValueError("Persisted state envelope must be a JSON object.")
        # Backward compatibility: a pre-revision store was a plain JSON object.
        # Revision zero is reserved for that legacy representation; its first
        # successful compare-and-swap atomically upgrades it to the envelope.
        if "_store_revision" not in document and "_store_state" not in document:
            return document, "legacy:" + hashlib.sha256(raw).hexdigest()
        revision = document.get("_store_revision")
        state = document.get("_store_state")
        if (
            isinstance(revision, bool)
            or not isinstance(revision, int)
            or revision < 1
            or not isinstance(state, dict)
        ):
            raise ValueError("Persisted state envelope is malformed.")
        return state, revision

    def _remove_orphan_temporary_files(self) -> None:
        """Remove abandoned store temp files while the cross-process lock is held.

        Every live writer uses this same lock, so a matching regular file cannot
        belong to an in-flight compare-and-swap. A process killed before replace
        releases its OS lock automatically; its leftover temp file is then safe
        to remove. Directories and symlinks are deliberately left untouched.
        Cleanup is best-effort: inability to remove an orphan never blocks reads
        of the last committed snapshot or a later valid compare-and-swap.
        """
        if not self.path.parent.exists():
            return
        prefix = f".{self.path.name}."
        try:
            with os.scandir(self.path.parent) as entries:
                for entry in entries:
                    if not entry.name.startswith(prefix) or not entry.name.endswith(".tmp"):
                        continue
                    try:
                        if entry.is_file(follow_symlinks=False):
                            Path(entry.path).unlink()
                    except FileNotFoundError:
                        # Another cleanup pass may have removed it after enumeration.
                        continue
                    except OSError:
                        # Cleanup is best-effort: a locked/read-only orphan must
                        # never make a valid committed snapshot unavailable.
                        continue
        except OSError:
            # Failure to enumerate the directory must not make the committed
            # snapshot unreadable; cleanup can be retried on the next operation.
            return

    def read(self) -> tuple[dict[str, Any], int | str | None]:
        with _exclusive_file_lock(self.lock_path):
            self._remove_orphan_temporary_files()
            raw = self.path.read_bytes() if self.path.exists() else None
            return self._decode(raw)

    def compare_and_swap(
        self, expected_revision: int | str | None, state: dict[str, Any]
    ) -> int:
        if not isinstance(state, dict):
            raise ValueError("State must be a dictionary.")
        # Validate serialisation before acquiring the lock or touching disk.
        json.dumps(state, allow_nan=False, sort_keys=True)
        with _exclusive_file_lock(self.lock_path):
            self._remove_orphan_temporary_files()
            current = self.path.read_bytes() if self.path.exists() else None
            _, actual_revision = self._decode(current)
            if actual_revision != expected_revision:
                raise ConcurrentStateUpdate(
                    "Paper state changed since it was loaded; reload and "
                    "reconcile before retrying the update."
                )
            next_revision = 1 if not isinstance(actual_revision, int) else actual_revision + 1
            payload = json.dumps(
                {"_store_revision": next_revision, "_store_state": state},
                indent=2,
                allow_nan=False,
                sort_keys=True,
            ).encode("utf-8")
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
                # The file contents are fsynced before replacement. On POSIX,
                # also sync the containing directory so the rename is durable.
                # A failure here is post-replace: callers must reload, not retry.
                _fsync_parent_directory(self.path, next_revision)
            finally:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)
            return next_revision
