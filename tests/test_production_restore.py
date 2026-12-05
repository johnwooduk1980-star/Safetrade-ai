from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.production_restore import restore_signed_backup
from transaction_store import atomic_write_json, create_state_backup, load_transactional_state, state_digest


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

    def test_end_to_end_signed_restore_checks_manifest_bundle_and_target_revision(self):
        source = self.root / "source.json"
        target = self.root / "target.json"
        atomic_write_json(source, {"cash": 50.0, "positions": {}, "trades": [], "marker": "backup"})
        atomic_write_json(target, {"cash": 7.0, "positions": {}, "trades": [], "marker": "old"})
        expected_target = state_digest(load_transactional_state(target))
        backup = self.artifact / "paper_state.backup.json"
        snapshot_hash = create_state_backup(source, backup)

        kit = self.artifact / "recovery-kit"
        wheel_dir = kit / "wheels"
        wheel_dir.mkdir(parents=True)
        components = {
            "transaction_store.py": b"trusted transaction store fixture",
            "hosted_restore_drill.py": b"restore drill fixture",
            "backup_signature.py": b"signature verifier fixture",
            "production_restore.py": b"production restore fixture",
        }
        component_hashes = {}
        for filename, payload in components.items():
            (kit / filename).write_bytes(payload)
            component_hashes[filename] = hashlib.sha256(payload).hexdigest()
        wheel_name = "filelock-test.whl"
        (wheel_dir / wheel_name).write_bytes(b"offline wheel fixture")
        manifest = {
            "format": "SAFETRADE_V51_CROSS_RUNNER_RESTORE",
            "state_hash": snapshot_hash,
            "backup_file_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
            "transaction_store_sha256": component_hashes["transaction_store.py"],
            "restore_tool_sha256": component_hashes["hosted_restore_drill.py"],
            "signature_verifier_sha256": component_hashes["backup_signature.py"],
            "production_restore_sha256": component_hashes["production_restore.py"],
            "dependency_wheels_sha256": {
                wheel_name: hashlib.sha256((wheel_dir / wheel_name).read_bytes()).hexdigest()
            },
        }
        self.manifest.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
        self._sign()

        result = restore_signed_backup(self.artifact, self.public, target, expected_target)
        restored = load_transactional_state(target)
        self.assertEqual(result, snapshot_hash)
        self.assertEqual(restored["marker"], "backup")
        self.assertEqual(restored["cash"], 50.0)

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
