"""Scheduled, signed SAFETRADE paper-state snapshot worker."""
import hashlib
import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["STATE_TABLE"])
S3 = boto3.client("s3")
KMS = boto3.client("kms")
BUCKET = os.environ["BACKUP_BUCKET"]
KEY_ARN = os.environ["SIGNING_KEY_ARN"]
PREFIX = os.environ.get("BACKUP_PREFIX", "paper-state/")


def _normal(value):
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _normal(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normal(v) for v in value]
    return value


def handler(event, context):
    result = TABLE.get_item(Key={"account_id": "paper"}, ConsistentRead=True)
    item = result.get("Item")
    if not item:
        raise RuntimeError("No authoritative paper account exists; refusing empty backup.")
    state = _normal(item["state"])
    revision = int(item["revision"])
    if not isinstance(state, dict):
        raise RuntimeError("Paper state must be an object.")
    state_bytes = json.dumps({"_store_revision": revision, "_store_state": state},
                             sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(state_bytes).hexdigest()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    state_key = f"{PREFIX}{stamp}/paper_state.json"
    manifest_key = f"{PREFIX}{stamp}/manifest.json"
    signature_key = f"{PREFIX}{stamp}/manifest.sig"
    manifest = {"schema": 1, "paper_only": True, "account": os.environ["AWS_ACCOUNT_ID"],
                "bucket": BUCKET, "region": os.environ["AWS_REGION"],
                "revision": revision, "state_key": state_key,
                "state_size": len(state_bytes), "state_sha256": digest,
                "created_at": stamp}
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    signed = KMS.sign(KeyId=KEY_ARN, Message=manifest_bytes, MessageType="RAW",
                      SigningAlgorithm="RSASSA_PSS_SHA_256")
    for key, body in ((state_key, state_bytes), (manifest_key, manifest_bytes),
                      (signature_key, signed["Signature"])):
        S3.put_object(Bucket=BUCKET, Key=key, Body=body, ServerSideEncryption="AES256")
    # Read-after-write verification of all uploaded bytes and detached signature.
    downloaded_state = S3.get_object(Bucket=BUCKET, Key=state_key)["Body"].read()
    downloaded_manifest = S3.get_object(Bucket=BUCKET, Key=manifest_key)["Body"].read()
    downloaded_sig = S3.get_object(Bucket=BUCKET, Key=signature_key)["Body"].read()
    verified = KMS.verify(KeyId=KEY_ARN, Message=downloaded_manifest, MessageType="RAW",
                          Signature=downloaded_sig, SigningAlgorithm="RSASSA_PSS_SHA_256")
    if not verified.get("SignatureValid") or hashlib.sha256(downloaded_state).hexdigest() != digest:
        raise RuntimeError("Backup read-back verification failed.")
    return {"revision": revision, "state_key": state_key, "manifest_key": manifest_key,
            "signature_key": signature_key, "sha256": digest, "verified": True}
