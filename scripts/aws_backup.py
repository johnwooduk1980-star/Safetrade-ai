"""Fail-closed S3 backup, KMS signing, and verified restore for paper_state.json.

All AWS clients are injected for tests. No live broker or order APIs are used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Make the repository package importable when invoked as `python scripts/aws_backup.py`.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from research.revisioned_json_store import _exclusive_file_lock

BUCKET_DEFAULT = ""  # Deliberately unset: S3 bucket names are globally unique.
REGION_DEFAULT = "eu-north-1"
RETENTION_DAYS = 30
SIGNING_ALGORITHM = "RSASSA_PSS_SHA_256"


class BackupConfigurationError(RuntimeError):
    pass


def _canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _state_revision(document: dict[str, Any]) -> int | None:
    if "_store_revision" not in document and "_store_state" not in document:
        return None
    revision = document.get("_store_revision")
    payload = document.get("_store_state")
    if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
        raise ValueError("Paper-state revision envelope has an invalid revision.")
    if not isinstance(payload, dict):
        raise ValueError("Paper-state revision envelope has an invalid state payload.")
    return revision


def _bucket_location(s3, bucket: str) -> str:
    location = s3.get_bucket_location(Bucket=bucket).get("LocationConstraint")
    return location or "us-east-1"



def diagnose_s3(sts, s3, bucket: str) -> dict[str, Any]:
    """Collect read-only S3 diagnostics, preserving per-operation AWS errors."""
    identity = sts.get_caller_identity()
    account = str(identity.get("Account", ""))
    try:
        names = [item["Name"] for item in s3.list_buckets().get("Buckets", [])]
        list_result: dict[str, Any] = {"ok": True, "bucket_visible": bucket in names, "bucket_names": names}
    except Exception as exc:
        names = []
        list_result = {"ok": False, "error": _aws_error(exc)}
    result: dict[str, Any] = {
        "account": account,
        "caller_arn": identity.get("Arn"),
        "bucket": bucket,
        "client_region": getattr(getattr(s3, "meta", None), "region_name", None),
        "endpoint_url": getattr(getattr(s3, "meta", None), "endpoint_url", None),
        "list_buckets": list_result,
        "operations": {},
        "read_only": True,
    }
    operations = (
        ("get_bucket_location", lambda: s3.get_bucket_location(Bucket=bucket)),
        ("head_bucket", lambda: s3.head_bucket(Bucket=bucket, ExpectedBucketOwner=account)),
        ("get_bucket_versioning", lambda: s3.get_bucket_versioning(Bucket=bucket)),
        ("get_object_lock_configuration", lambda: s3.get_object_lock_configuration(Bucket=bucket)),
        ("get_public_access_block", lambda: s3.get_public_access_block(Bucket=bucket)),
        ("get_bucket_encryption", lambda: s3.get_bucket_encryption(Bucket=bucket)),
    )
    for name, operation in operations:
        try:
            value = operation()
            if name == "get_bucket_location":
                location = value.get("LocationConstraint") or "us-east-1"
                value = {"location": location}
            result["operations"][name] = {"ok": True, "result": value}
        except Exception as exc:
            result["operations"][name] = {"ok": False, "error": _aws_error(exc)}
    return result


def _aws_error(exc: Exception) -> dict[str, Any]:
    response = getattr(exc, "response", None)
    if isinstance(response, dict):
        error = response.get("Error", {})
        metadata = response.get("ResponseMetadata", {})
        return {
            "code": error.get("Code"),
            "message": error.get("Message"),
            "http_status": metadata.get("HTTPStatusCode"),
        }
    return {"type": type(exc).__name__, "message": str(exc)[:500]}


def preflight(sts, s3, bucket: str, region: str, expected_account: str | None = None) -> dict[str, Any]:
    """Read-only identity and bucket discovery; never changes AWS resources."""
    identity = sts.get_caller_identity()
    account = str(identity.get("Account", ""))
    if not account:
        raise BackupConfigurationError("AWS caller identity did not return an account ID.")
    if expected_account and account != expected_account:
        raise BackupConfigurationError(
            f"AWS account mismatch: active account {account}; expected {expected_account}. "
            "No bucket configuration or backup operation was attempted."
        )
    try:
        names = [item["Name"] for item in s3.list_buckets().get("Buckets", [])]
    except Exception as exc:
        raise BackupConfigurationError(
            "Could not list S3 buckets with the active AWS identity. Check role permissions."
        ) from exc
    if bucket not in names:
        raise BackupConfigurationError(
            f"Bucket {bucket!r} is not visible in AWS account {account}. "
            f"Visible buckets: {', '.join(names) if names else '(none)'}. "
            "Check the console account, CloudShell role, and region before proceeding."
        )
    actual_region = _bucket_location(s3, bucket)
    if actual_region != region:
        raise BackupConfigurationError(
            f"Bucket region mismatch: bucket is in {actual_region}, configured region is {region}."
        )
    return {
        "account": account,
        "arn": identity.get("Arn"),
        "bucket": bucket,
        "region": actual_region,
        "visible_buckets": names,
    }


def configure_bucket(s3, bucket: str, region: str) -> None:
    """Apply approved baseline controls to an existing Object-Lock-enabled bucket."""
    actual_region = _bucket_location(s3, bucket)
    if actual_region != region:
        raise BackupConfigurationError(
            f"Refusing configuration: bucket region is {actual_region}, not {region}."
        )
    lock = s3.get_object_lock_configuration(Bucket=bucket).get("ObjectLockConfiguration", {})
    if lock.get("ObjectLockEnabled") != "Enabled":
        raise BackupConfigurationError(
            "Object Lock is not enabled on this bucket. Refusing to imply immutable backups."
        )
    s3.put_bucket_versioning(
        Bucket=bucket, VersioningConfiguration={"Status": "Enabled"}
    )
    s3.put_object_lock_configuration(
        Bucket=bucket,
        ObjectLockConfiguration={
            "ObjectLockEnabled": "Enabled",
            "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": RETENTION_DAYS}},
        },
    )
    s3.put_bucket_encryption(
        Bucket=bucket,
        ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
        },
    )
    s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )


def verify_bucket(s3, bucket: str, region: str) -> dict[str, Any]:
    actual_region = _bucket_location(s3, bucket)
    if actual_region != region:
        raise BackupConfigurationError(f"Bucket region is {actual_region}, not {region}.")
    lock = s3.get_object_lock_configuration(Bucket=bucket).get("ObjectLockConfiguration", {})
    versioning = s3.get_bucket_versioning(Bucket=bucket)
    encryption = s3.get_bucket_encryption(Bucket=bucket)["ServerSideEncryptionConfiguration"]
    public = s3.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"]
    rules = encryption.get("Rules", [])
    algorithms = {
        rule.get("ApplyServerSideEncryptionByDefault", {}).get("SSEAlgorithm")
        for rule in rules
    }
    retention = lock.get("Rule", {}).get("DefaultRetention", {})
    checks = {
        "object_lock_enabled": lock.get("ObjectLockEnabled") == "Enabled",
        "governance_30_day_default": retention.get("Mode") == "GOVERNANCE"
            and retention.get("Days") == RETENTION_DAYS,
        "versioning_enabled": versioning.get("Status") == "Enabled",
        "encryption_enabled": bool(algorithms.intersection({"AES256", "aws:kms"})),
        "all_public_access_blocked": all(public.get(key) is True for key in (
            "BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"
        )),
    }
    if not all(checks.values()):
        failed = [key for key, value in checks.items() if not value]
        raise BackupConfigurationError("Bucket security verification failed: " + ", ".join(failed))
    return checks


def backup_state(
    s3, kms, state_path: str | Path, bucket: str, region: str,
    key_id: str, account_id: str,
) -> dict[str, Any]:
    """Upload state, canonical manifest and KMS signature; read back and verify."""
    verify_bucket(s3, bucket, region)
    source = Path(state_path)
    # Match the application store lock so the uploaded bytes are one committed
    # paper-account snapshot, never a concurrent writer intermediate.
    with _exclusive_file_lock(source.with_name(source.name + ".lock")):
        raw = source.read_bytes()
    document = json.loads(raw.decode("utf-8"))
    if not isinstance(document, dict):
        raise ValueError("Paper-state root must be a JSON object.")
    revision = _state_revision(document)
    digest = hashlib.sha256(raw).hexdigest()
    created = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    prefix = f"paper-state/{created}-{digest[:16]}"
    state_key = f"{prefix}/paper_state.json"
    manifest_key = f"{prefix}/manifest.json"
    signature_key = f"{prefix}/manifest.sig"
    manifest = {
        "schema": "safetrade-paper-backup-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "account_id": account_id,
        "bucket": bucket,
        "region": region,
        "state_key": state_key,
        "state_sha256": digest,
        "state_size": len(raw),
        "store_revision": revision,
        "source_file": source.name,
        "paper_only": True,
    }
    manifest_bytes = _canonical_json(manifest)
    signed = kms.sign(
        KeyId=key_id,
        Message=manifest_bytes,
        MessageType="RAW",
        SigningAlgorithm=SIGNING_ALGORITHM,
    )
    signature = signed["Signature"]
    for key, body, content_type in (
        (state_key, raw, "application/json"),
        (manifest_key, manifest_bytes, "application/json"),
        (signature_key, signature, "application/octet-stream"),
    ):
        s3.put_object(
            Bucket=bucket, Key=key, Body=body, ContentType=content_type,
            ServerSideEncryption="AES256",
        )
    # Read-after-write verification checks the exact bytes stored by S3.
    stored_manifest = s3.get_object(Bucket=bucket, Key=manifest_key)["Body"].read()
    stored_signature = s3.get_object(Bucket=bucket, Key=signature_key)["Body"].read()
    stored_state = s3.get_object(Bucket=bucket, Key=state_key)["Body"].read()
    if stored_manifest != manifest_bytes or stored_signature != signature:
        raise BackupConfigurationError("S3 manifest/signature read-back differs from uploaded bytes.")
    verified = kms.verify(
        KeyId=key_id,
        Message=stored_manifest,
        MessageType="RAW",
        Signature=stored_signature,
        SigningAlgorithm=SIGNING_ALGORITHM,
    )
    if not verified.get("SignatureValid"):
        raise BackupConfigurationError("KMS rejected the uploaded backup manifest signature.")
    if hashlib.sha256(stored_state).hexdigest() != digest:
        raise BackupConfigurationError("S3 state read-back SHA-256 does not match the source.")
    return {
        "manifest_key": manifest_key,
        "signature_key": signature_key,
        "state_key": state_key,
        "state_sha256": digest,
        "store_revision": revision,
        "signature_valid": True,
        "readback_valid": True,
    }


def restore_state(
    s3, kms, bucket: str, region: str, manifest_key: str, key_id: str,
    target_path: str | Path, expected_before_sha256: str | None = None,
) -> dict[str, Any]:
    """Verify KMS signature before parsing manifest or mutating restore target."""
    verify_bucket(s3, bucket, region)
    prefix = manifest_key.rsplit("/", 1)[0]
    signature_key = f"{prefix}/manifest.sig"
    signature = s3.get_object(Bucket=bucket, Key=signature_key)["Body"].read()
    manifest_bytes = s3.get_object(Bucket=bucket, Key=manifest_key)["Body"].read()
    result = kms.verify(
        KeyId=key_id,
        Message=manifest_bytes,
        MessageType="RAW",
        Signature=signature,
        SigningAlgorithm=SIGNING_ALGORITHM,
    )
    if not result.get("SignatureValid"):
        raise BackupConfigurationError("Backup manifest signature is invalid; restore refused.")
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if (
        manifest.get("schema") != "safetrade-paper-backup-v1"
        or manifest.get("paper_only") is not True
        or manifest.get("bucket") != bucket
        or manifest.get("region") != region
    ):
        raise BackupConfigurationError("Backup manifest identity or schema mismatch.")
    state_key = manifest.get("state_key")
    if not isinstance(state_key, str) or not state_key.startswith(prefix + "/"):
        raise BackupConfigurationError("Backup state key is invalid.")
    raw = s3.get_object(Bucket=bucket, Key=state_key)["Body"].read()
    if len(raw) != manifest.get("state_size"):
        raise BackupConfigurationError("Backup state size does not match signed manifest.")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != manifest.get("state_sha256"):
        raise BackupConfigurationError("Backup state digest does not match signed manifest.")
    document = json.loads(raw.decode("utf-8"))
    if not isinstance(document, dict):
        raise BackupConfigurationError("Restored paper state is not a JSON object.")
    _state_revision(document)
    target = Path(target_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    current_digest = hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else None
    if target.exists() and expected_before_sha256 is None:
        raise BackupConfigurationError(
            "Restore target already exists; supply its expected-before SHA-256 to authorise replacement."
        )
    if expected_before_sha256 is not None and current_digest != expected_before_sha256:
        raise BackupConfigurationError("Restore target changed; expected-before hash mismatch.")
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=str(target.parent), prefix=f".{target.name}.",
            suffix=".restore.tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    restored_digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if restored_digest != digest:
        raise BackupConfigurationError("Post-restore digest mismatch.")
    return {"restored_sha256": restored_digest, "store_revision": _state_revision(document)}


def _clients(region: str):
    try:
        import boto3
    except ImportError as exc:
        raise SystemExit("Install boto3 before running AWS backup commands.") from exc
    return boto3.client("sts", region_name=region), boto3.client("s3", region_name=region), boto3.client("kms", region_name=region)


def main() -> None:
    parser = argparse.ArgumentParser(description="SAFETRADE paper-state S3 backup utility")
    parser.add_argument("command", choices=("diagnose", "preflight", "configure", "verify", "backup", "restore"))
    parser.add_argument("--state-file", default="paper_state.json")
    parser.add_argument("--manifest-key")
    parser.add_argument("--target-file", default="paper_state.restored.json")
    parser.add_argument("--expected-before-sha256")
    args = parser.parse_args()
    bucket = os.environ.get("SAFETRADE_S3_BUCKET", BUCKET_DEFAULT).strip()
    if not bucket:
        raise SystemExit(
            "Set SAFETRADE_S3_BUCKET to the exact bucket name confirmed in your AWS account; "
            "no default bucket name is assumed."
        )
    region = os.environ.get("SAFETRADE_AWS_REGION", REGION_DEFAULT)
    expected_account = os.environ.get("SAFETRADE_AWS_ACCOUNT_ID")
    sts, s3, kms = _clients(region)
    if args.command == "diagnose":
        print(json.dumps(diagnose_s3(sts, s3, bucket), indent=2))
        return
    identity = preflight(sts, s3, bucket, region, expected_account)
    print(json.dumps(identity, indent=2))
    if args.command == "preflight":
        return
    if args.command == "configure":
        configure_bucket(s3, bucket, region)
        print(json.dumps(verify_bucket(s3, bucket, region), indent=2))
        return
    if args.command == "verify":
        print(json.dumps(verify_bucket(s3, bucket, region), indent=2))
        return
    key_id = os.environ.get("SAFETRADE_KMS_KEY_ID")
    if not key_id:
        raise SystemExit("Set SAFETRADE_KMS_KEY_ID to the independently administered KMS signing key ARN.")
    if args.command == "backup":
        print(json.dumps(backup_state(s3, kms, args.state_file, bucket, region, key_id, identity["account"]), indent=2))
        return
    if not args.manifest_key:
        raise SystemExit("--manifest-key is required for restore.")
    print(json.dumps(restore_state(
        s3, kms, bucket, region, args.manifest_key, key_id,
        args.target_file, args.expected_before_sha256,
    ), indent=2))


if __name__ == "__main__":
    main()
