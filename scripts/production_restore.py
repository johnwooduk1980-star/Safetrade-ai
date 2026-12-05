"""Fail-closed production restore entry point for signed SAFETRADE backups.

The verifier key is supplied independently of the artifact. This command never
installs or executes recovery code bundled inside the artifact.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Support both repository execution and a self-contained recovery-kit directory.
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(1, str(_HERE.parent))
from backup_signature import verify_manifest_signature
from hosted_restore_drill import read_manifest
from transaction_store import restore_state_backup


def restore_signed_backup(
    artifact_dir: Path,
    external_public_key: Path,
    target_path: Path,
    expected_before_hash: str,
) -> str:
    # This must remain the first artifact-dependent operation: do not parse the
    # manifest, inspect bundled code, or mutate the target before authentication.
    verify_manifest_signature(artifact_dir, external_public_key)
    backup_path, manifest = read_manifest(artifact_dir)
    return restore_state_backup(
        backup_path,
        target_path,
        expected_before_hash=expected_before_hash,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("external_public_key", type=Path)
    parser.add_argument("target_path", type=Path)
    parser.add_argument("expected_before_hash", help="SHA-256 digest of the current target revision")
    args = parser.parse_args()
    digest = restore_signed_backup(
        args.artifact_dir, args.external_public_key, args.target_path, args.expected_before_hash
    )
    print(f"SIGNED_BACKUP_RESTORED state_sha256={digest}")


if __name__ == "__main__":
    main()
