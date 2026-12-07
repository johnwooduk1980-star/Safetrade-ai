from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

try:
    import boto3
except ImportError:
    boto3 = None

from signed_manifest import (
    ALLOWED_ALGORITHM,
    DOMAIN_SEPARATOR,
    SignatureVerificationError,
    create_signature_envelope,
    ecdsa_sha256_verifier,
    verify_signed_manifest,
)


class BackupError(RuntimeError):
    pass


def _client():
    if boto3 is None:
        raise BackupError("Install boto3 to enable S3 backups.")
    return boto3.client("s3", region_name=os.getenv("AWS_DEFAULT_REGION", "eu-north-1"))


def _read_body(response) -> bytes:
    body = response.get("Body")
    if body is None or not callable(getattr(body, "read", None)):
        raise BackupError("S3 returned an invalid object body.")
    raw = body.read()
    if not isinstance(raw, bytes):
        raise BackupError("S3 object body did not return bytes.")
    return raw


def _put_and_verify(s3, bucket: str, key: str, raw: bytes, content_format: str) -> None:
    digest = hashlib.sha256(raw).hexdigest()
    s3.put_object(
        Bucket=bucket, Key=key, Body=raw, ContentType="application/json",
        ServerSideEncryption="AES256",
        Metadata={"sha256": digest, "format": content_format},
    )
    head = s3.head_object(Bucket=bucket, Key=key)
    if head.get("ContentLength") != len(raw) or head.get("Metadata", {}).get("sha256") != digest:
        raise BackupError(f"Backup read-back metadata verification failed for {key}.")
    uploaded = _read_body(s3.get_object(Bucket=bucket, Key=key))
    if len(uploaded) != len(raw) or hashlib.sha256(uploaded).hexdigest() != digest:
        raise BackupError(f"Backup read-back checksum verification failed for {key}.")


def backup_state_file(
    state_file: Path,
    *,
    signing_key_id: str | None = None,
    sign_message: Callable[[bytes, str], bytes] | None = None,
    trusted_public_keys: Mapping[str, object] | None = None,
):
    """Upload a signed backup; refuse to create restorable unsigned backups.

    sign_message is an adapter for an independently protected signer/KMS broker.
    The Streamlit app must not load private signing-key material.
    """
    bucket = os.getenv("SAFETRADE_S3_BUCKET", "").strip()
    if not bucket:
        return None
    if not signing_key_id or not callable(sign_message):
        raise BackupError("No independent ECDSA signing service is configured; refusing unsigned backup.")
    if not isinstance(trusted_public_keys, Mapping) or signing_key_id not in trusted_public_keys:
        raise BackupError("The signing key is not present in the independently trusted key set.")
    path = Path(state_file)
    if not path.is_file():
        raise BackupError("Paper state file is missing.")
    raw = path.read_bytes()
    try:
        state = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError("Paper state is not valid UTF-8 JSON.") from exc
    if not isinstance(state, dict):
        raise BackupError("Paper state root must be a JSON object.")

    digest = hashlib.sha256(raw).hexdigest()
    prefix = os.getenv("SAFETRADE_S3_PREFIX", "safetrade/backups").strip("/") or "safetrade/backups"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    key = f"{prefix}/{stamp}-{digest[:12]}.json"
    manifest_key = key + ".manifest.json"
    signature_key = manifest_key + ".sig.json"
    manifest = {
        "format": "safetrade-backup-manifest-v1",
        "object_key": key,
        "sha256": digest,
        "size_bytes": len(raw),
        "created_at_utc": stamp,
    }
    manifest_raw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    try:
        signature = sign_message(DOMAIN_SEPARATOR + manifest_raw, ALLOWED_ALGORITHM)
        envelope_raw = create_signature_envelope(manifest_raw, signing_key_id, signature)
        verify_signed_manifest(manifest_raw, envelope_raw, trusted_public_keys=trusted_public_keys)
    except Exception as exc:
        raise BackupError(f"Backup manifest signing/verification failed: {type(exc).__name__}: {exc}") from exc

    s3 = _client()
    try:
        _put_and_verify(s3, bucket, key, raw, "safetrade-paper-state-v1")
        _put_and_verify(s3, bucket, manifest_key, manifest_raw, "safetrade-backup-manifest-v1")
        # Signature is written last and acts as the authenticated commit marker.
        _put_and_verify(s3, bucket, signature_key, envelope_raw, "safetrade-backup-signature-v1")
        return {
            "bucket": bucket, "key": key, "manifest_key": manifest_key,
            "signature_key": signature_key, "sha256": digest,
            "signing_key_id": signing_key_id,
        }
    except BackupError:
        raise
    except Exception as exc:
        raise BackupError(f"S3 backup failed: {type(exc).__name__}: {exc}") from exc


def restore_to_isolated_directory(
    bucket: str,
    key: str,
    manifest_key: str,
    destination: Path,
    *,
    trusted_public_keys: Mapping[str, object],
    verify_signature: Callable[[object, bytes, bytes, str], bool] = ecdsa_sha256_verifier,
):
    """Authenticate and validate before writing into a NEW isolated directory.

    Signature verification precedes manifest parsing and destination creation.
    This function never targets the live STATE_FILE.
    """
    key_parts = str(key).split("/")
    if (
        not isinstance(bucket, str) or not bucket.strip()
        or not isinstance(key, str) or not key or "\\\\" in key or "\\x00" in key
        or any(part in ("", ".", "..") for part in key_parts)
        or key.startswith("/")
        or not isinstance(manifest_key, str)
        or manifest_key != f"{key}.manifest.json"
    ):
        raise BackupError("Invalid backup bucket, object key, or matching manifest key.")
    if not isinstance(trusted_public_keys, Mapping) or not trusted_public_keys:
        raise BackupError("No independently trusted signing keys are configured.")

    target = Path(destination).resolve()
    if target.exists():
        raise BackupError("Restore destination exists; refusing to overwrite.")

    try:
        s3 = _client()
        manifest_head = s3.head_object(Bucket=bucket, Key=manifest_key)
        manifest_raw = _read_body(s3.get_object(Bucket=bucket, Key=manifest_key))
        signature_raw = _read_body(s3.get_object(Bucket=bucket, Key=manifest_key + ".sig.json"))
        manifest = verify_signed_manifest(
            manifest_raw, signature_raw,
            trusted_public_keys=trusted_public_keys,
            verify_signature=verify_signature,
        )
        manifest_digest = hashlib.sha256(manifest_raw).hexdigest()
        if (
            manifest_head.get("ContentLength") != len(manifest_raw)
            or manifest_head.get("Metadata", {}).get("sha256") != manifest_digest
        ):
            raise BackupError("Restore manifest integrity verification failed.")
        if manifest.get("format") != "safetrade-backup-manifest-v1" or manifest.get("object_key") != key:
            raise BackupError("Authenticated manifest does not match requested backup object.")
        expected_digest = manifest.get("sha256")
        expected_size = manifest.get("size_bytes")
        if (
            not isinstance(expected_digest, str) or len(expected_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in expected_digest)
            or isinstance(expected_size, bool) or not isinstance(expected_size, int)
            or expected_size < 0
        ):
            raise BackupError("Authenticated manifest has invalid checksum or size fields.")
        raw = _read_body(s3.get_object(Bucket=bucket, Key=key))
        if len(raw) != expected_size or hashlib.sha256(raw).hexdigest() != expected_digest:
            raise BackupError("Backup checksum or size validation failed.")
        state = json.loads(raw.decode("utf-8"))
        if not isinstance(state, dict):
            raise BackupError("Restored state must be a JSON object.")
    except (SignatureVerificationError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError(f"Authenticated restore validation failed: {type(exc).__name__}: {exc}") from exc
    except BackupError:
        raise
    except Exception as exc:
        raise BackupError(f"Isolated restore validation failed: {type(exc).__name__}: {exc}") from exc

    created = False
    try:
        target.mkdir(parents=True, exist_ok=False)
        created = True
        restored = target / "paper_state.json"
        with restored.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return restored
    except Exception as exc:
        if created:
            shutil.rmtree(target, ignore_errors=True)
        if isinstance(exc, BackupError):
            raise
        raise BackupError(f"Isolated restore write failed: {type(exc).__name__}: {exc}") from exc
