from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.production_restore import restore_signed_backup


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required for Ed25519 tests")
class ProductionRestoreSignatureGateTests(unittest.TestCase):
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
        self._sign()
        self.target = self.root / "paper_state.json"
        self.target.write_text('{"cash":7.0,"marker":"untouched"}', encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def _sign(self):
        subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", str(self.private), "-rawin",
             "-in", str(self.manifest), "-out", str(self.signature)],
            check=True, capture_output=True,
        )

    def test_unsigned_artifact_fails_before_manifest_read_or_target_mutation(self):
        self.signature.unlink()
        before = self.target.read_bytes()
        with patch("scripts.production_restore.read_manifest") as read_manifest:
            with patch("scripts.production_restore.restore_state_backup") as restore:
                with self.assertRaisesRegex(ValueError, "requires manifest.json and manifest.sig"):
                    restore_signed_backup(self.artifact, self.public, self.target, "expected")
            read_manifest.assert_not_called()
            restore.assert_not_called()
        self.assertEqual(self.target.read_bytes(), before)

    def test_wrong_key_fails_before_manifest_read_or_target_mutation(self):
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
        before = self.target.read_bytes()
        with patch("scripts.production_restore.read_manifest") as read_manifest:
            with patch("scripts.production_restore.restore_state_backup") as restore:
                with self.assertRaisesRegex(ValueError, "signature verification failed"):
                    restore_signed_backup(self.artifact, other_public, self.target, "expected")
            read_manifest.assert_not_called()
            restore.assert_not_called()
        self.assertEqual(self.target.read_bytes(), before)

    def test_tampered_manifest_fails_before_manifest_read_or_target_mutation(self):
        self.manifest.write_text('{"format":"SAFETRADE_V51_CROSS_RUNNER_RESTORE","revision":2}', encoding="utf-8")
        before = self.target.read_bytes()
        with patch("scripts.production_restore.read_manifest") as read_manifest:
            with patch("scripts.production_restore.restore_state_backup") as restore:
                with self.assertRaisesRegex(ValueError, "signature verification failed"):
                    restore_signed_backup(self.artifact, self.public, self.target, "expected")
            read_manifest.assert_not_called()
            restore.assert_not_called()
        self.assertEqual(self.target.read_bytes(), before)

    def test_missing_external_key_fails_before_manifest_read_or_target_mutation(self):
        before = self.target.read_bytes()
        with patch("scripts.production_restore.read_manifest") as read_manifest:
            with patch("scripts.production_restore.restore_state_backup") as restore:
                with self.assertRaisesRegex(ValueError, "External verification public key is unavailable"):
                    restore_signed_backup(self.artifact, self.root / "absent.pem", self.target, "expected")
            read_manifest.assert_not_called()
            restore.assert_not_called()
        self.assertEqual(self.target.read_bytes(), before)

    def test_valid_signature_gates_manifest_validation_and_restore(self):
        backup = self.artifact / "paper_state.backup.json"
        backup.write_text("{}", encoding="utf-8")
        with patch("scripts.production_restore.read_manifest", return_value=(backup, {"format": "expected"})) as read_manifest:
            with patch("scripts.production_restore.restore_state_backup", return_value="restored-digest") as restore:
                result = restore_signed_backup(self.artifact, self.public, self.target, "before-digest")
        self.assertEqual(result, "restored-digest")
        read_manifest.assert_called_once_with(self.artifact)
        restore.assert_called_once_with(backup, self.target, expected_before_hash="before-digest")


if __name__ == "__main__":
    unittest.main()
