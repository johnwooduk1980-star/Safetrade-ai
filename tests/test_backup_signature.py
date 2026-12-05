from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.backup_signature import verify_manifest_signature


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required for Ed25519 tests")
class DetachedBackupSignatureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.artifact = self.root / "artifact"
        self.artifact.mkdir()
        self.private = self.root / "signing-private.pem"
        self.public = self.root / "verification-public.pem"
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(self.private)],
            check=True, capture_output=True,
        )
        subprocess.run(
            ["openssl", "pkey", "-in", str(self.private), "-pubout", "-out", str(self.public)],
            check=True, capture_output=True,
        )
        self.manifest = self.artifact / "manifest.json"
        self.signature = self.artifact / "manifest.sig"
        self.manifest.write_text('{"format":"SAFETRADE_V51_CROSS_RUNNER_RESTORE","revision":1}', encoding="utf-8")
        subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", str(self.private), "-rawin",
             "-in", str(self.manifest), "-out", str(self.signature)],
            check=True, capture_output=True,
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_detached_signature_verifies_with_external_public_key(self):
        verify_manifest_signature(self.artifact, self.public)

    def test_tampered_manifest_is_rejected(self):
        self.manifest.write_text('{"format":"SAFETRADE_V51_CROSS_RUNNER_RESTORE","revision":2}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "signature verification failed"):
            verify_manifest_signature(self.artifact, self.public)

    def test_missing_signature_is_rejected(self):
        self.signature.unlink()
        with self.assertRaisesRegex(ValueError, "requires manifest.json and manifest.sig"):
            verify_manifest_signature(self.artifact, self.public)

    def test_missing_external_trust_anchor_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "External verification public key is unavailable"):
            verify_manifest_signature(self.artifact, self.root / "missing-public.pem")

    def test_signature_from_different_key_is_rejected(self):
        other_private = self.root / "other-private.pem"
        other_public = self.root / "other-public.pem"
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(other_private)],
            check=True, capture_output=True,
        )
        subprocess.run(
            ["openssl", "pkey", "-in", str(other_private), "-pubout", "-out", str(other_public)],
            check=True, capture_output=True,
        )
        with self.assertRaisesRegex(ValueError, "signature verification failed"):
            verify_manifest_signature(self.artifact, other_public)

    def test_tampered_signature_is_rejected(self):
        raw = self.signature.read_bytes()
        self.signature.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "signature verification failed"):
            verify_manifest_signature(self.artifact, self.public)


if __name__ == "__main__":
    unittest.main()
