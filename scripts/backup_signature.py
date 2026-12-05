"""Verify detached Ed25519 signatures on recovery manifests using an external trust anchor.

The public key must be supplied from outside the backup artifact (for example, from
separately administered read-only configuration). Never trust a public key bundled
beside the manifest it is meant to authenticate.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def verify_manifest_signature(artifact_dir: Path, public_key: Path) -> None:
    manifest = artifact_dir / "manifest.json"
    signature = artifact_dir / "manifest.sig"
    if not manifest.is_file() or not signature.is_file():
        raise ValueError("Signed recovery artifact requires manifest.json and manifest.sig.")
    if not public_key.is_file():
        raise ValueError("External verification public key is unavailable.")
    command = [
        "openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(public_key),
        "-rawin", "-in", str(manifest), "-sigfile", str(signature),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError("OpenSSL is required to verify detached Ed25519 signatures.") from exc
    if result.returncode != 0:
        raise ValueError("Detached manifest signature verification failed.")
    print("DETACHED_MANIFEST_SIGNATURE_VERIFIED")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path)
    parser.add_argument("external_public_key", type=Path)
    args = parser.parse_args()
    verify_manifest_signature(args.artifact_dir, args.external_public_key)


if __name__ == "__main__":
    main()
