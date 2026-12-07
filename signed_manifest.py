"""Fail-closed ECDSA-SHA256 verification for detached backup manifests."""
from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Callable, Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

DOMAIN_SEPARATOR = b"SAFETRADE-BACKUP-MANIFEST-V1\x00"
ENVELOPE_FORMAT = "safetrade-detached-signature-v1"
ALLOWED_ALGORITHM = "ECDSA_SHA_256"


class SignatureVerificationError(ValueError):
    """Raised whenever a signed manifest cannot be authenticated."""


def create_signature_envelope(manifest_bytes: bytes, key_id: str, signature: bytes) -> bytes:
    if not isinstance(manifest_bytes, bytes) or not manifest_bytes:
        raise SignatureVerificationError("Manifest bytes are missing or invalid.")
    if not isinstance(key_id, str) or not key_id or len(key_id) > 128:
        raise SignatureVerificationError("Signing key ID is invalid.")
    if not isinstance(signature, bytes) or not 8 <= len(signature) <= 512:
        raise SignatureVerificationError("Signature length is outside accepted bounds.")
    envelope = {
        "format": ENVELOPE_FORMAT,
        "algorithm": ALLOWED_ALGORITHM,
        "key_id": key_id,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    return json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")


def ecdsa_sha256_verifier(public_key: object, signature: bytes, message: bytes, algorithm: str) -> bool:
    """Verify P-256 ECDSA/SHA-256 using a trusted public key or PEM bytes."""
    if algorithm != ALLOWED_ALGORITHM:
        raise SignatureVerificationError("Unsupported signature algorithm.")
    if isinstance(public_key, str):
        public_key = public_key.encode("ascii")
    if isinstance(public_key, bytes):
        try:
            public_key = serialization.load_pem_public_key(public_key)
        except (ValueError, TypeError) as exc:
            raise SignatureVerificationError("Trusted public key is not valid PEM.") from exc
    if not isinstance(public_key, ec.EllipticCurvePublicKey):
        raise SignatureVerificationError("Trusted key is not an elliptic-curve public key.")
    if not isinstance(public_key.curve, ec.SECP256R1):
        raise SignatureVerificationError("Trusted ECDSA key must use the P-256 curve.")
    try:
        public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True


def verify_signed_manifest(
    manifest_bytes: bytes,
    envelope_bytes: bytes,
    *,
    trusted_public_keys: Mapping[str, object],
    verify_signature: Callable[[object, bytes, bytes, str], bool] = ecdsa_sha256_verifier,
) -> dict:
    """Authenticate exact manifest bytes before parsing or trusting any fields."""
    if not isinstance(manifest_bytes, bytes) or not manifest_bytes:
        raise SignatureVerificationError("Manifest bytes are missing or invalid.")
    if not isinstance(envelope_bytes, bytes) or not envelope_bytes or len(envelope_bytes) > 16_384:
        raise SignatureVerificationError("Signature envelope is missing or too large.")
    if not isinstance(trusted_public_keys, Mapping) or not trusted_public_keys:
        raise SignatureVerificationError("No independently trusted signing keys are configured.")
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
    if envelope["manifest_sha256"] != hashlib.sha256(manifest_bytes).hexdigest():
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
    try:
        valid = verify_signature(
            trusted_public_keys[key_id], signature,
            DOMAIN_SEPARATOR + manifest_bytes, ALLOWED_ALGORITHM,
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
