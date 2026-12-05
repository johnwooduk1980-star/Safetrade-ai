"""V51 deployment controls; all backup drills use isolated temporary files."""
import hashlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path


class DeploymentControls(unittest.TestCase):
    def test_backup_restore_round_trip_and_checksum_in_temporary_directory(self):
        with tempfile.TemporaryDirectory(prefix="safetrade-v51-drill-") as root:
            root = Path(root)
            source = root / "fixture-paper-state.json"
            backup_dir = root / "backup"
            backup_dir.mkdir(mode=0o700)
            backup = backup_dir / "fixture-paper-state.json"
            restored = root / "restored-fixture.json"
            original = b'{"cash":50.0,"positions":{},"trades":[]}'
            source.write_bytes(original)

            shutil.copy2(source, backup)
            digest = hashlib.sha256(backup.read_bytes()).hexdigest()
            self.assertEqual(digest, hashlib.sha256(original).hexdigest())

            restored.write_bytes(backup.read_bytes())
            self.assertEqual(restored.read_bytes(), original)
            self.assertEqual(hashlib.sha256(restored.read_bytes()).hexdigest(), digest)
            self.assertNotEqual(source, restored)
            if os.name == "posix":
                os.chmod(backup_dir, 0o700)
                os.chmod(backup, 0o600)
                self.assertEqual(backup.stat().st_mode & 0o777, 0o600)

    def test_repository_has_no_hosted_live_deployment_workflow(self):
        root = Path(__file__).resolve().parents[1]
        workflows = root / ".github" / "workflows"
        names = [path.name for path in workflows.glob("*.yml")]
        joined = "\n".join(path.read_text(encoding="utf-8") for path in workflows.glob("*.yml")).lower()
        self.assertTrue(names)
        self.assertNotIn("live.trading212.com", joined)
        self.assertNotIn("trading212api", joined)


if __name__ == "__main__":
    unittest.main(verbosity=2)
