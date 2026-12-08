import base64
import json

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from signed_manifest import (
    ALLOWED_ALGORITHM, DOMAIN_SEPARATOR, SignatureVerificationError,
    create_signature_envelope, ecdsa_sha256_verifier, verify_signed_manifest,
)


@pytest.fixture
def signing_material():
    private = ec.generate_private_key(ec.SECP256R1())
    return private, {"test-key-1": private.public_key()}


def signed(manifest, private, key_id="test-key-1"):
    signature = private.sign(DOMAIN_SEPARATOR + manifest, ec.ECDSA(hashes.SHA256()))
    return create_signature_envelope(manifest, key_id, signature)


def test_real_ecdsa_accepts_exact_manifest(signing_material):
    private, trusted = signing_material
    manifest = b'{"format":"safetrade-backup-manifest-v1","object_key":"safe/state.json"}'
    parsed = verify_signed_manifest(manifest, signed(manifest, private), trusted_public_keys=trusted)
    assert parsed["object_key"] == "safe/state.json"


def test_rejects_coordinated_manifest_replacement(signing_material):
    private, trusted = signing_material
    original = b'{"object_key":"safe/state.json","sha256":"' + b"a" * 64 + b'"}'
    attacker = b'{"object_key":"attacker/state.json","sha256":"' + b"b" * 64 + b'"}'
    with pytest.raises(SignatureVerificationError, match="digest"):
        verify_signed_manifest(attacker, signed(original, private), trusted_public_keys=trusted)


def test_rejects_wrong_key(signing_material):
    private, _ = signing_material
    attacker = ec.generate_private_key(ec.SECP256R1())
    manifest = b'{"cash":50}'
    with pytest.raises(SignatureVerificationError, match="verification"):
        verify_signed_manifest(manifest, signed(manifest, private),
                               trusted_public_keys={"test-key-1": attacker.public_key()})


def test_rejects_unknown_or_revoked_key(signing_material):
    private, _ = signing_material
    manifest = b'{"cash":50}'
    with pytest.raises(SignatureVerificationError, match="No independently trusted"):
        verify_signed_manifest(manifest, signed(manifest, private), trusted_public_keys={})


def test_rejects_signature_byte_tampering(signing_material):
    private, trusted = signing_material
    manifest = b'{"cash":50}'
    envelope = json.loads(signed(manifest, private))
    raw = bytearray(base64.b64decode(envelope["signature"]))
    raw[-1] ^= 1
    envelope["signature"] = base64.b64encode(raw).decode("ascii")
    with pytest.raises(SignatureVerificationError, match="verification"):
        verify_signed_manifest(manifest, json.dumps(envelope).encode(), trusted_public_keys=trusted)


def test_rejects_non_p256_public_key():
    key = ec.generate_private_key(ec.SECP384R1())
    with pytest.raises(SignatureVerificationError, match="P-256"):
        ecdsa_sha256_verifier(key.public_key(), b"not-used", b"message", ALLOWED_ALGORITHM)


def test_rejects_unsigned_or_malformed_envelope(signing_material):
    _, trusted = signing_material
    with pytest.raises(SignatureVerificationError):
        verify_signed_manifest(b'{"cash":50}', b"", trusted_public_keys=trusted)


def test_rejects_non_object_manifest_after_valid_signature(signing_material):
    private, trusted = signing_material
    manifest = b"[]"
    with pytest.raises(SignatureVerificationError, match="must be a JSON object"):
        verify_signed_manifest(manifest, signed(manifest, private), trusted_public_keys=trusted)


def test_accepts_independently_pinned_pem_public_key(signing_material):
    private, trusted = signing_material
    manifest = b'{"cash":50}'
    pem = trusted["test-key-1"].public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    parsed = verify_signed_manifest(manifest, signed(manifest, private),
                                    trusted_public_keys={"test-key-1": pem})
    assert parsed["cash"] == 50
