from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

from filelock import FileLock, Timeout


class StateIntegrityError(RuntimeError):
    """Persisted state or transaction journal cannot be safely reconciled."""


class ConcurrentStateError(StateIntegrityError):
    """Another dashboard session changed the account since it was loaded."""


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(_json_safe(value), sort_keys=True, separators=(",", ":"), allow_nan=False)


def state_digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


_FINANCIAL_KEYS = (
    "starting_cash", "cash", "positions", "trades",
    "day_start_equity", "day", "peak_equity", "locked",
)


def financial_state_digest(value: dict) -> str:
    projection = {key: value.get(key) for key in _FINANCIAL_KEYS}
    return state_digest(projection)


def validate_account_ledger(state: dict) -> None:
    """Reject structurally inconsistent or non-finite financial ledger snapshots."""
    if not isinstance(state, dict):
        raise StateIntegrityError("Paper account must be a JSON object.")
    if "cash" not in state:
        return  # Permit an empty legacy account before defaults are applied.
    try:
        cash = float(state["cash"])
    except (TypeError, ValueError) as exc:
        raise StateIntegrityError("Paper account cash is not numeric.") from exc
    if not math.isfinite(cash) or cash < -1e-8:
        raise StateIntegrityError("Paper account cash is negative or non-finite.")
    positions = state.get("positions", {})
    trades = state.get("trades", [])
    if not isinstance(positions, dict) or not isinstance(trades, list):
        raise StateIntegrityError("Positions or closed-trade ledger has an invalid structure.")
    for ticker, position in positions.items():
        if not isinstance(position, dict):
            raise StateIntegrityError(f"Open position {ticker} is not an object.")
        try:
            quantity = float(position["quantity"])
            entry = float(position["entry"])
            cost = float(position["cost"])
            stop = float(position["stop"])
        except (KeyError, TypeError, ValueError) as exc:
            raise StateIntegrityError(f"Open position {ticker} is missing valid financial fields.") from exc
        if not all(math.isfinite(v) for v in (quantity, entry, cost, stop)):
            raise StateIntegrityError(f"Open position {ticker} contains non-finite financial values.")
        if quantity <= 0 or entry <= 0 or cost <= 0 or stop <= 0:
            raise StateIntegrityError(f"Open position {ticker} contains non-positive financial values.")
    for index, trade in enumerate(trades):
        if not isinstance(trade, dict):
            raise StateIntegrityError(f"Closed trade {index} is not an object.")
        try:
            values = (float(trade["entry"]), float(trade["exit"]),
                      float(trade["quantity"]), float(trade["pnl"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise StateIntegrityError(f"Closed trade {index} is missing valid financial fields.") from exc
        if not all(math.isfinite(v) for v in values) or min(values[:3]) <= 0:
            raise StateIntegrityError(f"Closed trade {index} contains invalid financial values.")


def _fsync_directory(directory: Path) -> None:
    # Directory fsync is supported on POSIX; Windows does not expose it this way.
    if os.name == "nt":
        return
    fd = os.open(str(directory), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write_json(path: str | Path, value: Any, *, fault_hook=None) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(_json_safe(value), indent=2, sort_keys=True, allow_nan=False) + "\n"
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if fault_hook:
            fault_hook("backup_temp_durable")
        os.replace(temporary, target)
        _fsync_directory(target.parent)
        if fault_hook:
            fault_hook("backup_replaced_durable")
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return copy.deepcopy(default)
    try:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise StateIntegrityError(f"Persisted state is unreadable: {path.name}") from exc


def _paths(path: str | Path) -> tuple[Path, Path, Path]:
    target = Path(path)
    return target, target.with_name(target.name + ".transaction.json"), target.with_name(target.name + ".lock")


def _recover_locked(path: Path, journal_path: Path) -> str:
    if not journal_path.exists():
        validate_account_ledger(_read_json(path, default={}))
        return "clean"
    journal = _read_json(journal_path)
    required = {"tx_id", "operation", "before_hash", "after_hash", "after_state"}
    if not isinstance(journal, dict) or not required.issubset(journal):
        raise StateIntegrityError("Transaction journal is incomplete; manual recovery required.")
    if state_digest(journal["after_state"]) != journal["after_hash"]:
        raise StateIntegrityError("Transaction journal checksum failed; manual recovery required.")
    current = _read_json(path, default={})
    validate_account_ledger(current)
    current_hash = state_digest(current)
    if current_hash == journal["after_hash"]:
        journal_path.unlink()
        _fsync_directory(path.parent)
        return "completed"
    if current_hash == journal["before_hash"]:
        journal_path.unlink()
        _fsync_directory(path.parent)
        return "rolled_back"
    raise StateIntegrityError(
        f"Uncertain transaction {journal['tx_id']}: persisted state matches neither side of the commit. "
        "Account locked pending manual reconciliation."
    )


def recover_state(path: str | Path) -> str:
    target, journal, lock_path = _paths(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(lock_path), timeout=10):
            return _recover_locked(target, journal)
    except Timeout as exc:
        raise StateIntegrityError("Timed out waiting for the paper-account state lock.") from exc


def load_transactional_state(path: str | Path, default: Any = None) -> Any:
    target, journal, lock_path = _paths(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(lock_path), timeout=10):
            _recover_locked(target, journal)
            state = _read_json(target, default=default)
            validate_account_ledger(state)
            return state
    except Timeout as exc:
        raise StateIntegrityError("Timed out waiting for the paper-account state lock.") from exc


def commit_state(
    path: str | Path,
    next_state: dict,
    *,
    operation: str,
    expected_before_hash: str | None = None,
    expected_financial_hash: str | None = None,
    replace_financial: bool = False,
    fault_hook=None,
) -> str:
    """Commit a complete account snapshot using a recoverable write-ahead journal."""
    target, journal_path, lock_path = _paths(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(lock_path), timeout=10):
            _recover_locked(target, journal_path)
            before = _read_json(target, default={})
            before_hash = state_digest(before)
            if expected_before_hash is not None and before_hash != expected_before_hash:
                raise ConcurrentStateError(
                    "Paper account changed in another session. Reload and reconcile before retrying."
                )
            if expected_financial_hash is not None:
                if financial_state_digest(before) != expected_financial_hash:
                    raise ConcurrentStateError(
                        "Paper account balances, positions or trades changed in another session. "
                        "Reload and reconcile before retrying."
                    )
                # Preserve the current side of the account that this writer does not own.
                after = copy.deepcopy(before)
                if replace_financial:
                    for key in _FINANCIAL_KEYS:
                        if key in next_state:
                            after[key] = copy.deepcopy(next_state[key])
                else:
                    for key, value in next_state.items():
                        if key not in _FINANCIAL_KEYS:
                            after[key] = copy.deepcopy(value)
            else:
                after = copy.deepcopy(next_state)
            validate_account_ledger(after)
            after_hash = state_digest(after)
            journal = {
                "tx_id": str(uuid.uuid4()),
                "operation": str(operation),
                "before_hash": before_hash,
                "after_hash": after_hash,
                "after_state": after,
            }
            atomic_write_json(journal_path, journal)
            if fault_hook:
                fault_hook("journal_durable")
            atomic_write_json(target, after)
            if fault_hook:
                fault_hook("state_durable")
            # The state replacement is the commit point. Recovery can safely
            # distinguish a committed replacement from an uncommitted intent.
            if fault_hook:
                fault_hook("before_journal_cleanup")
            journal_path.unlink()
            _fsync_directory(target.parent)
            return after_hash
    except Timeout as exc:
        raise StateIntegrityError("Timed out waiting for the paper-account state lock.") from exc


_BACKUP_FORMAT_VERSION = 1


def create_state_backup(source_path: str | Path, backup_path: str | Path, *, fault_hook=None) -> str:
    """Create a checksummed, atomically replaced snapshot of a recovered paper account."""
    source, journal, lock_path = _paths(source_path)
    destination = Path(backup_path)
    if source.resolve() == destination.resolve():
        raise ValueError("Backup destination must differ from the live account file.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(lock_path), timeout=10):
            _recover_locked(source, journal)
            snapshot = _read_json(source, default={})
            validate_account_ledger(snapshot)
            digest = state_digest(snapshot)
            envelope = {
                "format_version": _BACKUP_FORMAT_VERSION,
                "state_hash": digest,
                "state": snapshot,
            }
            atomic_write_json(destination, envelope, fault_hook=fault_hook)
            return digest
    except Timeout as exc:
        raise StateIntegrityError("Timed out waiting to create a consistent account backup.") from exc


def restore_state_backup(
    backup_path: str | Path,
    target_path: str | Path,
    *,
    expected_before_hash: str,
    fault_hook=None,
) -> str:
    """Restore a verified snapshot only if the caller's target revision still matches."""
    backup = _read_json(Path(backup_path))
    required = {"format_version", "state_hash", "state"}
    if not isinstance(backup, dict) or not required.issubset(backup):
        raise StateIntegrityError("Backup file is incomplete or has an unsupported format.")
    if backup["format_version"] != _BACKUP_FORMAT_VERSION:
        raise StateIntegrityError("Backup format version is not supported.")
    snapshot = backup["state"]
    validate_account_ledger(snapshot)
    if state_digest(snapshot) != backup["state_hash"]:
        raise StateIntegrityError("Backup checksum failed; restore refused.")
    if not expected_before_hash:
        raise ValueError("An expected target revision hash is required for safe restore.")
    return commit_state(
        target_path,
        snapshot,
        operation="BACKUP_RESTORE",
        expected_before_hash=expected_before_hash,
        fault_hook=fault_hook,
    )
