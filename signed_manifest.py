"""Fail-closed signed-manifest verification boundary.

Cryptographic primitives are deliberately injected. Production callers must
supply a verifier backed by an independently managed asymmetric public key;
this module does not implement KMS access or trust caller-provided keys.
"""
from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable, Mapping

DOMAIN_SEPARATOR = b"SAFETRADE-BACKUP-MANIFEST-V1\x00"
ENVELOPE_FORMAT = "safetrade-detached-signature-v1"
ALLOWED_ALGORITHM = "ECDSA_SHA_256"


class SignatureVerificationError(ValueError):
    """Raised whenever a signed manifest cannot be authenticated."""


def verify_signed_manifest(
    manifest_bytes: bytes,
    envelope_bytes: bytes,
    *,
    trusted_public_keys: Mapping[str, object],
    verify_signature: Callable[[object, bytes, bytes, str], bool],
) -> dict:
    """Authenticate exact manifest bytes before parsing/trusting their fields.

    `verify_signature` receives (trusted_key, signature, signed_message,
    algorithm). It must perform real asymmetric verification and return True
    only for a valid signature. The key map must be provisioned independently
    of the backup writer. No unsigned or unknown-key fallback is permitted.
    """
    if not isinstance(manifest_bytes, bytes) or not manifest_bytes:
        raise SignatureVerificationError("Manifest bytes are missing or invalid.")
    if not isinstance(envelope_bytes, bytes) or not envelope_bytes or len(envelope_bytes) > 16_384:
        raise SignatureVerificationError("Signature envelope is missing or too large.")
    try:
        envelope = json.loads(envelope_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SignatureVerificationError("Signature envelope is not valid UTF-8 JSON.") from exc
    if not isinstance(envelope, dict):
        raise SignatureVerificationError("Signature envelope must be a JSON object.")
    if set(envelope) != {"format", "algorithm", "key_id", "manifest_sha256", "signature"}:
        raise SignatureVerificationError("Signature envelope has missing or unexpected fields.")
    if envelope["format"] != ENVELOPE_FORMAT:
        raise SignatureVerificationError("Unsupported signature envelope format.")
    if envelope["algorithm"] != ALLOWED_ALGORITHM:
        raise SignatureVerificationError("Unsupported signature algorithm.")
    key_id = envelope["key_id"]
    if not isinstance(key_id, str) or not key_id or key_id not in trusted_public_keys:
        raise SignatureVerificationError("Signing key is not trusted.")
    expected_digest = hashlib.sha256(manifest_bytes).hexdigest()
    if envelope["manifest_sha256"] != expected_digest:
        raise SignatureVerificationError("Signed manifest digest does not match exact bytes.")
    encoded_signature = envelope["signature"]
    if not isinstance(encoded_signature, str) or not encoded_signature:
        raise SignatureVerificationError("Signature is missing.")
    try:
        signature = base64.b64decode(encoded_signature, validate=True)
    except (ValueError, TypeError) as exc:
        raise SignatureVerificationError("Signature encoding is invalid.") from exc
    if not 8 <= len(signature) <= 512:
        raise SignatureVerificationError("Signature length is outside accepted bounds.")
    signed_message = DOMAIN_SEPARATOR + manifest_bytes
    try:
        valid = verify_signature(
            trusted_public_keys[key_id], signature, signed_message, ALLOWED_ALGORITHM
        )
    except Exception as exc:
        raise SignatureVerificationError("Signature verifier failed.") from exc
    if valid is not True:
        raise SignatureVerificationError("Manifest signature verification failed.")
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SignatureVerificationError("Authenticated manifest is not valid UTF-8 JSON.") from exc
    if not isinstance(manifest, dict):
        raise SignatureVerificationError("Authenticated manifest must be a JSON object.")
    return manifest
