from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

try:
    import boto3
except ImportError:
    boto3 = None


class BackupError(RuntimeError):
    pass


def _client():
    if boto3 is None:
        raise BackupError("Install boto3 to enable S3 backups.")
    return boto3.client("s3", region_name=os.getenv("AWS_DEFAULT_REGION", "eu-north-1"))


def backup_state_file(state_file: Path):
    """Upload persisted JSON plus SHA-256 manifest; verify both S3 objects."""
    bucket = os.getenv("SAFETRADE_S3_BUCKET", "").strip()
    if not bucket:
        return None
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
    s3 = _client()
    try:
        s3.put_object(
            Bucket=bucket, Key=key, Body=raw, ContentType="application/json",
            ServerSideEncryption="AES256",
            Metadata={"sha256": digest, "format": "safetrade-paper-state-v1"},
        )
        head = s3.head_object(Bucket=bucket, Key=key)
        if head.get("ContentLength") != len(raw) or head.get("Metadata", {}).get("sha256") != digest:
            raise BackupError("Backup object verification failed.")
        uploaded_raw = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        if len(uploaded_raw) != len(raw) or hashlib.sha256(uploaded_raw).hexdigest() != digest:
            raise BackupError("Backup object read-back checksum verification failed.")

        manifest = {
            "format": "safetrade-backup-manifest-v1", "object_key": key,
            "sha256": digest, "size_bytes": len(raw), "created_at_utc": stamp,
        }
        mraw = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        manifest_digest = hashlib.sha256(mraw).hexdigest()
        # The manifest is the commit marker: without it, restore refuses this object.
        # The backup identity deliberately has no delete permission, so a failed
        # manifest write may leave an unreferenced object for bucket lifecycle expiry.
        try:
            s3.put_object(
                Bucket=bucket, Key=manifest_key, Body=mraw,
                ContentType="application/json", ServerSideEncryption="AES256",
                Metadata={"sha256": manifest_digest, "format": "safetrade-backup-manifest-v1"},
            )
            manifest_head = s3.head_object(Bucket=bucket, Key=manifest_key)
            if (manifest_head.get("ContentLength") != len(mraw)
                    or manifest_head.get("Metadata", {}).get("sha256") != manifest_digest):
                raise BackupError("Manifest verification failed.")
            uploaded_manifest = s3.get_object(Bucket=bucket, Key=manifest_key)["Body"].read()
            if (len(uploaded_manifest) != len(mraw)
                    or hashlib.sha256(uploaded_manifest).hexdigest() != manifest_digest):
                raise BackupError("Manifest read-back checksum verification failed.")
        except Exception as exc:
            if isinstance(exc, BackupError):
                detail = str(exc)
            else:
                detail = f"{type(exc).__name__}: {exc}"
            raise BackupError(
                f"Backup data object {key} was uploaded but its manifest was not "
                f"verified; restore will reject it as incomplete. Configure S3 "
                f"lifecycle expiry for orphaned objects. Cause: {detail}"
            ) from exc
        return {"bucket": bucket, "key": key, "manifest_key": manifest_key, "sha256": digest}
    except BackupError:
        raise
    except Exception as exc:
        raise BackupError(f"S3 backup failed: {type(exc).__name__}: {exc}") from exc


def restore_to_isolated_directory(bucket: str, key: str, manifest_key: str, destination: Path):
    """Validate and restore into a NEW directory only; never writes live STATE_FILE."""
    # Bind each manifest to exactly one data object. Reject ambiguous or traversal-like
    # keys before making any remote request; callers must use backup-generated keys.
    key_parts = str(key).split("/")
    if (not str(bucket).strip() or any(
            part in ("", ".", "..") for part in key_parts
    ) or str(key).startswith("/") or str(manifest_key) != f"{key}.manifest.json"):
        raise BackupError("Invalid backup bucket, object key, or matching manifest key.")
    target = Path(destination).resolve()
    if target.exists():
        raise BackupError("Restore destination exists; refusing to overwrite.")
    created = False
    try:
        target.mkdir(parents=True, exist_ok=False)
        created = True
        s3 = _client()
        manifest_head = s3.head_object(Bucket=bucket, Key=manifest_key)
        manifest_raw = s3.get_object(Bucket=bucket, Key=manifest_key)["Body"].read()
        manifest_digest = hashlib.sha256(manifest_raw).hexdigest()
        if (manifest_head.get("ContentLength") != len(manifest_raw)
                or manifest_head.get("Metadata", {}).get("sha256") != manifest_digest):
            raise BackupError("Restore manifest integrity verification failed.")
        manifest = json.loads(manifest_raw.decode("utf-8"))
        if manifest.get("format") != "safetrade-backup-manifest-v1" or manifest.get("object_key") != key:
            raise BackupError("Manifest does not match backup object.")
        raw = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        if hashlib.sha256(raw).hexdigest() != manifest.get("sha256") or len(raw) != manifest.get("size_bytes"):
            raise BackupError("Backup checksum or size validation failed.")
        state = json.loads(raw.decode("utf-8"))
        if not isinstance(state, dict):
            raise BackupError("Restored state must be a JSON object.")
        restored = target / "paper_state.json"
        with restored.open("xb") as stream:
            stream.write(raw)
        return restored
    except BackupError:
        if created:
            shutil.rmtree(target, ignore_errors=True)
        raise
    except Exception as exc:
        if created:
            shutil.rmtree(target, ignore_errors=True)
        raise BackupError(f"Isolated restore failed: {type(exc).__name__}: {exc}") from exc
