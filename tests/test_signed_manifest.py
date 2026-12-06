import base64
import hashlib
import json

import pytest

from signed_manifest import (
    ALLOWED_ALGORITHM,
    DOMAIN_SEPARATOR,
    ENVELOPE_FORMAT,
    SignatureVerificationError,
    verify_signed_manifest,
)


def make_envelope(manifest_bytes, signature, **overrides):
    envelope = {
        "format": ENVELOPE_FORMAT,
        "algorithm": ALLOWED_ALGORITHM,
        "key_id": "test-key-1",
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "signature": base64.b64encode(signature).decode("ascii"),
    }
    envelope.update(overrides)
    return json.dumps(envelope, separators=(",", ":")).encode()


def fake_signature(message):
    return hashlib.sha256(b"fake-test-key:" + message).digest()


def fake_verifier(key, signature, message, algorithm):
    return (
        key == b"trusted-test-key"
        and algorithm == ALLOWED_ALGORITHM
        and signature == fake_signature(message)
    )


def test_verifies_exact_manifest_bytes_before_returning_parsed_data():
    manifest = b'{"format":"safetrade-backup-manifest-v1","object_key":"safe/state.json"}'
    signature = fake_signature(DOMAIN_SEPARATOR + manifest)
    parsed = verify_signed_manifest(
        manifest,
        make_envelope(manifest, signature),
        trusted_public_keys={"test-key-1": b"trusted-test-key"},
        verify_signature=fake_verifier,
    )
    assert parsed["object_key"] == "safe/state.json"


def test_rejects_missing_signature_envelope():
    with pytest.raises(SignatureVerificationError, match="missing or too large"):
        verify_signed_manifest(
            b'{"cash":50}', b"",
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_unknown_key_id_before_calling_verifier():
    manifest = b'{"cash":50}'
    envelope = make_envelope(manifest, fake_signature(DOMAIN_SEPARATOR + manifest),
                             key_id="attacker-key")
    called = []
    with pytest.raises(SignatureVerificationError, match="not trusted"):
        verify_signed_manifest(
            manifest, envelope,
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=lambda *args: called.append(args),
        )
    assert called == []


def test_rejects_algorithm_downgrade():
    manifest = b'{"cash":50}'
    signature = fake_signature(DOMAIN_SEPARATOR + manifest)
    envelope = make_envelope(manifest, signature, algorithm="NONE")
    with pytest.raises(SignatureVerificationError, match="algorithm"):
        verify_signed_manifest(
            manifest, envelope,
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_manifest_tampering_even_if_envelope_digest_is_old():
    original = b'{"object_key":"safe/state.json"}'
    changed = b'{"object_key":"attacker/state.json"}'
    signature = fake_signature(DOMAIN_SEPARATOR + original)
    with pytest.raises(SignatureVerificationError, match="digest"):
        verify_signed_manifest(
            changed, make_envelope(original, signature),
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_wrong_signing_key():
    manifest = b'{"cash":50}'
    signature = fake_signature(DOMAIN_SEPARATOR + manifest)
    with pytest.raises(SignatureVerificationError, match="signature verification"):
        verify_signed_manifest(
            manifest, make_envelope(manifest, signature),
            trusted_public_keys={"test-key-1": b"wrong-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_invalid_signature_encoding_and_length():
    manifest = b'{"cash":50}'
    envelope = make_envelope(manifest, b"too-short")
    with pytest.raises(SignatureVerificationError, match="length"):
        verify_signed_manifest(
            manifest, envelope,
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_unexpected_envelope_fields():
    manifest = b'{"cash":50}'
    signature = fake_signature(DOMAIN_SEPARATOR + manifest)
    envelope = make_envelope(manifest, signature, unsigned_override=True)
    with pytest.raises(SignatureVerificationError, match="unexpected fields"):
        verify_signed_manifest(
            manifest, envelope,
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )


def test_rejects_non_object_authenticated_manifest():
    manifest = b"[]"
    signature = fake_signature(DOMAIN_SEPARATOR + manifest)
    with pytest.raises(SignatureVerificationError, match="must be a JSON object"):
        verify_signed_manifest(
            manifest, make_envelope(manifest, signature),
            trusted_public_keys={"test-key-1": b"trusted-test-key"},
            verify_signature=fake_verifier,
        )
