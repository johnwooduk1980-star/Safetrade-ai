"""Cross-runner backup/restore and artifact fault-injection drill."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Prefer the bundled module beside this file; fall back to the repository root on runner one.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from transaction_store import (
    ConcurrentStateError,
    StateIntegrityError,
    atomic_write_json,
    create_state_backup,
    load_transactional_state,
    restore_state_backup,
    state_digest,
)


def seed_state(cash: float, marker: str) -> dict:
    return {
        "starting_cash": cash, "cash": cash, "positions": {}, "trades": [],
        "watchlist": ["AAPL", "MSFT"], "day_start_equity": cash,
        "day": "2026-12-05", "peak_equity": cash, "locked": False,
        "recovery_marker": marker,
    }


def read_manifest(artifact_dir: Path) -> tuple[Path, dict]:
    backup, manifest_path = artifact_dir / "paper_state.backup.json", artifact_dir / "manifest.json"
    if not backup.is_file() or not manifest_path.is_file():
        raise StateIntegrityError("Cross-runner artifact is incomplete.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != "SAFETRADE_V51_CROSS_RUNNER_RESTORE":
        raise StateIntegrityError("Unexpected cross-runner manifest format.")
    if hashlib.sha256(backup.read_bytes()).hexdigest() != manifest.get("backup_file_sha256"):
        raise StateIntegrityError("Raw backup file SHA-256 verification failed.")
    envelope = json.loads(backup.read_text(encoding="utf-8"))
    if envelope.get("state_hash") != manifest.get("state_hash"):
        raise StateIntegrityError("Artifact manifest and state checksum disagree.")
    kit = artifact_dir / "recovery-kit"
    for filename, key in (("transaction_store.py", "transaction_store_sha256"),
                          ("hosted_restore_drill.py", "restore_tool_sha256"),
                          ("backup_signature.py", "signature_verifier_sha256"),
                          ("production_restore.py", "production_restore_sha256")):
        candidate = kit / filename
        if not candidate.is_file() or hashlib.sha256(candidate.read_bytes()).hexdigest() != manifest.get(key):
            raise StateIntegrityError(f"Recovery kit integrity check failed: {filename}")
    wheel_dir = kit / "wheels"
    wheel_hashes = manifest.get("dependency_wheels_sha256")
    if not isinstance(wheel_hashes, dict) or not wheel_hashes:
        raise StateIntegrityError("Recovery kit dependency-wheel manifest is missing.")
    for filename, expected_hash in wheel_hashes.items():
        candidate = wheel_dir / filename
        if not candidate.is_file() or hashlib.sha256(candidate.read_bytes()).hexdigest() != expected_hash:
            raise StateIntegrityError(f"Recovery kit dependency integrity check failed: {filename}")
    actual_wheels = {item.name for item in wheel_dir.glob("*.whl")}
    if actual_wheels != set(wheel_hashes):
        raise StateIntegrityError("Recovery kit contains missing or unmanifested dependency wheels.")
    return backup, manifest


def create(artifact_dir: Path) -> None:
    artifact_dir.mkdir(parents=True, exist_ok=True)
    source = artifact_dir.parent / "source-environment" / "paper_state.json"
    source.parent.mkdir(parents=True, exist_ok=True)
    original = seed_state(50.0, "created-on-runner-one")
    atomic_write_json(source, original)
    backup = artifact_dir / "paper_state.backup.json"
    digest = create_state_backup(source, backup)
    # Bundle the restore implementation so recovery does not need a checkout.
    kit = artifact_dir / "recovery-kit"
    kit.mkdir(exist_ok=True)
    store_file = kit / "transaction_store.py"
    tool_file = kit / "hosted_restore_drill.py"
    signature_file = kit / "backup_signature.py"
    production_restore_file = kit / "production_restore.py"
    shutil.copy2(Path(__file__).resolve().parents[1] / "transaction_store.py", store_file)
    shutil.copy2(Path(__file__), tool_file)
    shutil.copy2(Path(__file__).with_name("backup_signature.py"), signature_file)
    shutil.copy2(Path(__file__).with_name("production_restore.py"), production_restore_file)
    (kit / "README.txt").write_text(
        "Offline SAFETRADE PAPER-ONLY recovery bundle. Do not execute bundled code until "
        "its digest is checked against a recovery-tool digest obtained independently. "
        "Install filelock from wheels with pip --no-index --find-links wheels filelock. "
        "Use a separately trusted copy of production_restore.py and backup_signature.py; "
        "restore requires an external Ed25519 public key, this artifact directory, target "
        "path and expected current target SHA-256. Never use an artifact-bundled key. "
        "This bundle does not provide independent storage or signing-key custody.\n",
        encoding="utf-8",
    )
    wheels = sorted((kit / "wheels").glob("*.whl"))
    if not wheels:
        raise StateIntegrityError("Recovery kit must contain its offline dependency wheel.")
    manifest = {
        "format": "SAFETRADE_V51_CROSS_RUNNER_RESTORE",
        "state_hash": digest,
        "source_state_hash": state_digest(original),
        "backup_size": backup.stat().st_size,
        "backup_file_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
        "transaction_store_sha256": hashlib.sha256(store_file.read_bytes()).hexdigest(),
        "restore_tool_sha256": hashlib.sha256(tool_file.read_bytes()).hexdigest(),
        "signature_verifier_sha256": hashlib.sha256(signature_file.read_bytes()).hexdigest(),
        "production_restore_sha256": hashlib.sha256(production_restore_file.read_bytes()).hexdigest(),
        "dependency_wheels_sha256": {
            wheel.name: hashlib.sha256(wheel.read_bytes()).hexdigest() for wheel in wheels
        },
    }
    (artifact_dir / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True), encoding="utf-8"
    )
    # Publish a deliberately incomplete payload as a separate test artifact.
    # It must never be confused with the valid backup artifact.
    partial = artifact_dir.parent / "v51-incomplete-upload-fixture"
    partial.mkdir(exist_ok=True)
    (partial / "paper_state.backup.json").write_bytes(b'{"format_version":')
    print(f"BACKUP_CREATED sha256={digest} bytes={backup.stat().st_size}")


def expect_rejected(directory: Path, label: str) -> None:
    target = directory / "untouched-target.json"
    initial = seed_state(7.0, "must-remain-untouched")
    atomic_write_json(target, initial)
    before = state_digest(initial)
    try:
        backup, manifest = read_manifest(directory)
        restore_state_backup(backup, target, expected_before_hash=before)
    except (StateIntegrityError, json.JSONDecodeError, OSError):
        if state_digest(load_transactional_state(target)) != before:
            raise AssertionError(f"{label}: rejected artifact mutated target")
        print(f"REJECTED_SAFELY {label}")
        return
    raise AssertionError(f"{label}: invalid artifact was accepted")


def verify_failures(artifact_dir: Path) -> None:
    read_manifest(artifact_dir)
    with tempfile.TemporaryDirectory(prefix="v51-corrupt-") as temp:
        root = Path(temp)
        corrupt = root / "corrupt"
        shutil.copytree(artifact_dir, corrupt)
        backup = corrupt / "paper_state.backup.json"
        raw = backup.read_bytes()
        backup.write_bytes(raw[:-8] + b"CORRUPT!")
        expect_rejected(corrupt, "corrupted-backup")
        incomplete = root / "incomplete"
        shutil.copytree(artifact_dir, incomplete)
        (incomplete / "manifest.json").unlink()
        expect_rejected(incomplete, "missing-manifest")
        truncated = root / "truncated"
        shutil.copytree(artifact_dir, truncated)
        (truncated / "paper_state.backup.json").write_bytes(b'{"format_version":')
        expect_rejected(truncated, "truncated-backup")
    print("ARTIFACT_NEGATIVE_TESTS_PASSED")



def _copy_atomically_with_fault(source: Path, destination: Path, *, interrupt: bool) -> None:
    """Model a transfer into a staging file; publish only after full verification."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".partial")
    payload = source.read_bytes()
    try:
        with temporary.open("wb") as stream:
            if interrupt:
                stream.write(payload[: max(1, len(payload) // 2)])
                stream.flush()
                os.fsync(stream.fileno())
                raise OSError("Injected transfer interruption")
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if hashlib.sha256(temporary.read_bytes()).digest() != hashlib.sha256(payload).digest():
            raise StateIntegrityError("Transferred file failed SHA-256 verification.")
        os.replace(temporary, destination)
    except Exception:
        # An incomplete staging object must never be published as the final file.
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def verify_interrupted_transfers(artifact_dir: Path) -> None:
    backup, manifest = read_manifest(artifact_dir)
    expected = manifest["backup_file_sha256"]
    with tempfile.TemporaryDirectory(prefix="v51-transfer-faults-") as temp:
        root = Path(temp)
        # Upload side: interruption must not create a final object in staging.
        upload_final = root / "remote-object" / "paper_state.backup.json"
        try:
            _copy_atomically_with_fault(backup, upload_final, interrupt=True)
        except OSError:
            pass
        else:
            raise AssertionError("Injected upload interruption did not interrupt.")
        if upload_final.exists() or upload_final.with_name(upload_final.name + ".partial").exists():
            raise AssertionError("Interrupted upload exposed a partial final/staging object.")
        _copy_atomically_with_fault(backup, upload_final, interrupt=False)
        if hashlib.sha256(upload_final.read_bytes()).hexdigest() != expected:
            raise AssertionError("Upload retry checksum mismatch.")

        # Download side: a half-written local file must not be visible as final.
        download_final = root / "restore-host" / "paper_state.backup.json"
        try:
            _copy_atomically_with_fault(upload_final, download_final, interrupt=True)
        except OSError:
            pass
        else:
            raise AssertionError("Injected download interruption did not interrupt.")
        if download_final.exists() or download_final.with_name(download_final.name + ".partial").exists():
            raise AssertionError("Interrupted download exposed a partial final/staging object.")
        _copy_atomically_with_fault(upload_final, download_final, interrupt=False)
        if hashlib.sha256(download_final.read_bytes()).hexdigest() != expected:
            raise AssertionError("Download retry checksum mismatch.")
    print("INTERRUPTED_UPLOAD_RETRY_PASSED")
    print("INTERRUPTED_DOWNLOAD_RETRY_PASSED")

def restore(artifact_dir: Path) -> None:
    backup, manifest = read_manifest(artifact_dir)
    target_root = artifact_dir.parent / "fresh-runner-environment"
    target = target_root / "accounts" / "paper_state.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    initial = seed_state(7.0, "fresh-runner-target")
    atomic_write_json(target, initial)
    before_hash = state_digest(initial)
    restored_hash = restore_state_backup(backup, target, expected_before_hash=before_hash)
    recovered = load_transactional_state(target)
    if restored_hash != manifest["state_hash"] or state_digest(recovered) != manifest["source_state_hash"]:
        raise SystemExit("Restored account does not match runner-one source digest.")
    if recovered.get("recovery_marker") != "created-on-runner-one":
        raise SystemExit("Recovered account marker is incorrect.")
    journal = target.with_name(target.name + ".transaction.json")
    if journal.exists():
        raise SystemExit("Restore left a transaction journal behind.")

    # Repeat restores into independent fresh targets, proving idempotent snapshot
    # recovery without repeatedly overwriting an already-restored account.
    for index in range(10):
        repeated = target_root / f"repeat-{index}" / "paper_state.json"
        state = seed_state(3.0 + index, f"repeat-target-{index}")
        atomic_write_json(repeated, state)
        result = restore_state_backup(backup, repeated, expected_before_hash=state_digest(state))
        if result != manifest["state_hash"] or state_digest(load_transactional_state(repeated)) != manifest["source_state_hash"]:
            raise AssertionError(f"Repeated restore {index} did not reconcile.")
    print("REPEATED_RESTORE_PASSED attempts=10")

    # Race independent restore processes/threads against the same target revision.
    concurrent_target = target_root / "concurrent" / "paper_state.json"
    concurrent_target.parent.mkdir(parents=True, exist_ok=True)
    concurrent_initial = seed_state(9.0, "concurrent-target")
    atomic_write_json(concurrent_target, concurrent_initial)
    concurrent_hash = state_digest(concurrent_initial)
    def contender(_: int) -> str:
        try:
            restore_state_backup(backup, concurrent_target, expected_before_hash=concurrent_hash)
            return "committed"
        except ConcurrentStateError:
            return "stale"
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(contender, range(8)))
    if outcomes.count("committed") != 1 or outcomes.count("stale") != 7:
        raise AssertionError(f"Unexpected concurrent restore outcomes: {outcomes}")
    if state_digest(load_transactional_state(concurrent_target)) != manifest["source_state_hash"]:
        raise AssertionError("Concurrent restore final state does not match source.")
    print("CONCURRENT_RESTORE_PASSED committed=1 stale=7")
    print(f"CROSS_RUNNER_RESTORE_PASSED sha256={restored_hash} target={target}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"create", "restore", "verify-failures", "verify-transfers"}:
        raise SystemExit("Usage: hosted_restore_drill.py create|restore|verify-failures|verify-transfers ARTIFACT_DIR")
    action, directory = sys.argv[1], Path(sys.argv[2])
    {"create": create, "restore": restore, "verify-failures": verify_failures,
     "verify-transfers": verify_interrupted_transfers}[action](directory)
