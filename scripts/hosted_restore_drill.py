"""Cross-runner backup/restore drill used by the V51 GitHub Actions workflow."""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Running a script by path puts scripts/, not the repository root, on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from transaction_store import (
    atomic_write_json,
    create_state_backup,
    load_transactional_state,
    restore_state_backup,
    state_digest,
)

def seed_state(cash: float, marker: str) -> dict:
    return {
        "starting_cash": cash,
        "cash": cash,
        "positions": {},
        "trades": [],
        "watchlist": ["AAPL", "MSFT"],
        "day_start_equity": cash,
        "day": "2026-12-05",
        "peak_equity": cash,
        "locked": False,
        "recovery_marker": marker,
    }

def create(artifact_dir: Path) -> None:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    source = artifact_dir.parent / "source-environment" / "paper_state.json"
    source.parent.mkdir(parents=True, exist_ok=True)
    original = seed_state(50.0, "created-on-runner-one")
    atomic_write_json(source, original)
    backup = artifact_dir / "paper_state.backup.json"
    digest = create_state_backup(source, backup)
    manifest = {
        "format": "SAFETRADE_V51_CROSS_RUNNER_RESTORE",
        "state_hash": digest,
        "source_state_hash": state_digest(original),
    }
    (artifact_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True), encoding="utf-8"
    )
    print(f"BACKUP_CREATED sha256={digest} bytes={backup.stat().st_size}")

def restore(artifact_dir: Path) -> None:
    backup = artifact_dir / "paper_state.backup.json"
    manifest_path = artifact_dir / "manifest.json"
    if not backup.is_file() or not manifest_path.is_file():
        raise SystemExit("Cross-runner artifact is incomplete.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != "SAFETRADE_V51_CROSS_RUNNER_RESTORE":
        raise SystemExit("Unexpected cross-runner manifest format.")
    envelope = json.loads(backup.read_text(encoding="utf-8"))
    if envelope.get("state_hash") != manifest.get("state_hash"):
        raise SystemExit("Artifact manifest and backup checksum disagree.")

    target_root = artifact_dir.parent / "fresh-runner-environment"
    target = target_root / "accounts" / "paper_state.json"
    target_root.mkdir(parents=True, exist_ok=True)
    initial = seed_state(7.0, "fresh-runner-target")
    atomic_write_json(target, initial)
    before_hash = state_digest(initial)

    restored_hash = restore_state_backup(
        backup, target, expected_before_hash=before_hash
    )
    recovered = load_transactional_state(target)
    if restored_hash != manifest["state_hash"]:
        raise SystemExit("Restored digest differs from the runner-one manifest.")
    if state_digest(recovered) != manifest["source_state_hash"]:
        raise SystemExit("Recovered state does not match runner-one source state.")
    if recovered.get("recovery_marker") != "created-on-runner-one":
        raise SystemExit("Recovered account marker is incorrect.")
    if target.resolve() == backup.resolve():
        raise SystemExit("Backup and restore target unexpectedly share a path.")
    journal = target.with_name(target.name + ".transaction.json")
    if journal.exists():
        raise SystemExit("Restore left a transaction journal behind.")
    print(
        "CROSS_RUNNER_RESTORE_PASSED "
        f"sha256={restored_hash} target={target}"
    )

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"create", "restore"}:
        raise SystemExit("Usage: hosted_restore_drill.py create|restore ARTIFACT_DIR")
    action, directory = sys.argv[1], Path(sys.argv[2])
    create(directory) if action == "create" else restore(directory)
