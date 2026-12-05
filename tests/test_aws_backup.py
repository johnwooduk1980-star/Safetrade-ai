"""Offline tests for S3 backup, KMS signature and fail-closed restore."""
import hashlib
import io
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import scripts.aws_backup as aws_backup_module

from scripts.aws_backup import (
    BackupConfigurationError,
    backup_state,
    configure_bucket,
    diagnose_s3,
    preflight,
    restore_state,
    verify_bucket,
)


class FakeKms:
    def sign(self, **kwargs):
        return {"Signature": hashlib.sha256(kwargs["Message"]).digest()}

    def verify(self, **kwargs):
        return {"SignatureValid": kwargs["Signature"] == hashlib.sha256(kwargs["Message"]).digest()}


class FakeBody(io.BytesIO):
    pass


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.calls = []
        self.location = "eu-north-1"
        self.lock = {"ObjectLockEnabled": "Enabled", "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 30}}}
        self.versioning = {"Status": "Enabled"}
        self.encryption = {"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}
        self.public = {
            "BlockPublicAcls": True, "IgnorePublicAcls": True,
            "BlockPublicPolicy": True, "RestrictPublicBuckets": True,
        }

    def get_bucket_location(self, **kwargs):
        return {"LocationConstraint": self.location}

    def head_bucket(self, **kwargs):
        return {}

    def list_buckets(self):
        return {"Buckets": [{"Name": "safetrade-ai-independent-backups"}]}

    def get_object_lock_configuration(self, **kwargs):
        return {"ObjectLockConfiguration": self.lock}

    def get_bucket_versioning(self, **kwargs):
        return self.versioning

    def get_bucket_encryption(self, **kwargs):
        return {"ServerSideEncryptionConfiguration": self.encryption}

    def get_public_access_block(self, **kwargs):
        return {"PublicAccessBlockConfiguration": self.public}

    def put_bucket_versioning(self, **kwargs):
        self.calls.append(("versioning", kwargs))
        self.versioning = kwargs["VersioningConfiguration"]

    def put_object_lock_configuration(self, **kwargs):
        self.calls.append(("lock", kwargs))
        self.lock = kwargs["ObjectLockConfiguration"]

    def put_bucket_encryption(self, **kwargs):
        self.calls.append(("encryption", kwargs))
        self.encryption = kwargs["ServerSideEncryptionConfiguration"]

    def put_public_access_block(self, **kwargs):
        self.calls.append(("public", kwargs))
        self.public = kwargs["PublicAccessBlockConfiguration"]

    def put_object(self, **kwargs):
        self.calls.append(("put_object", kwargs))
        self.objects[kwargs["Key"]] = bytes(kwargs["Body"])

    def get_object(self, **kwargs):
        return {"Body": FakeBody(self.objects[kwargs["Key"]])}


class FakeSts:
    def __init__(self, account="930307946704"):
        self.account = account

    def get_caller_identity(self):
        return {"Account": self.account, "Arn": f"arn:aws:sts::{self.account}:assumed-role/test/session"}


class AwsBackupTests(unittest.TestCase):
    def setUp(self):
        self.s3 = FakeS3()
        self.kms = FakeKms()
        self.sts = FakeSts()


    def test_diagnose_reports_successful_read_only_bucket_checks(self):
        result = diagnose_s3(self.sts, self.s3, "safetrade-ai-independent-backups")
        self.assertEqual(result["account"], "930307946704")
        self.assertTrue(result["read_only"])
        self.assertTrue(result["list_buckets"]["bucket_visible"])
        self.assertTrue(result["operations"]["head_bucket"]["ok"])
        self.assertEqual(result["operations"]["get_bucket_location"]["result"]["location"], "eu-north-1")
        self.assertEqual(self.s3.calls, [])

    def test_diagnose_preserves_no_such_bucket_after_successful_list(self):
        class NoSuchBucketError(Exception):
            response = {
                "Error": {"Code": "NoSuchBucket", "Message": "The specified bucket does not exist"},
                "ResponseMetadata": {"HTTPStatusCode": 404},
            }

        class InconsistentS3(FakeS3):
            def get_bucket_location(self, **kwargs):
                raise NoSuchBucketError("not found")

            def head_bucket(self, **kwargs):
                raise NoSuchBucketError("not found")

            def get_bucket_versioning(self, **kwargs):
                raise NoSuchBucketError("not found")

            def get_object_lock_configuration(self, **kwargs):
                raise NoSuchBucketError("not found")

            def get_public_access_block(self, **kwargs):
                raise NoSuchBucketError("not found")

            def get_bucket_encryption(self, **kwargs):
                raise NoSuchBucketError("not found")

        s3 = InconsistentS3()
        result = diagnose_s3(self.sts, s3, "safetrade-ai-independent-backups")
        self.assertTrue(result["list_buckets"]["bucket_visible"])
        for operation in result["operations"].values():
            self.assertFalse(operation["ok"])
            self.assertEqual(operation["error"]["code"], "NoSuchBucket")
            self.assertEqual(operation["error"]["http_status"], 404)
        self.assertEqual(s3.calls, [])

    def test_preflight_reports_account_and_bucket(self):
        result = preflight(
            self.sts, self.s3, "safetrade-ai-independent-backups",
            "eu-north-1", "930307946704",
        )
        self.assertEqual(result["account"], "930307946704")
        self.assertEqual(result["region"], "eu-north-1")

    def test_preflight_rejects_wrong_account_before_bucket_access(self):
        with self.assertRaisesRegex(BackupConfigurationError, "account mismatch"):
            preflight(self.sts, self.s3, "safetrade-ai-independent-backups",
                      "eu-north-1", "111111111111")

    def test_preflight_exposes_bucket_not_visible(self):
        self.s3.list_buckets = lambda: {"Buckets": []}
        with self.assertRaisesRegex(BackupConfigurationError, "not visible"):
            preflight(self.sts, self.s3, "safetrade-ai-independent-backups", "eu-north-1")

    def test_preflight_rejects_region_mismatch(self):
        self.s3.location = "eu-west-2"
        with self.assertRaisesRegex(BackupConfigurationError, "region mismatch"):
            preflight(self.sts, self.s3, "safetrade-ai-independent-backups", "eu-north-1")

    def test_configure_sets_governance_retention_versioning_encryption_and_public_block(self):
        self.s3.lock = {"ObjectLockEnabled": "Enabled"}
        configure_bucket(self.s3, "safetrade-ai-independent-backups", "eu-north-1")
        checks = verify_bucket(self.s3, "safetrade-ai-independent-backups", "eu-north-1")
        self.assertTrue(all(checks.values()))
        self.assertEqual(self.s3.lock["Rule"]["DefaultRetention"], {"Mode": "GOVERNANCE", "Days": 30})

    def test_configure_refuses_bucket_without_object_lock(self):
        self.s3.lock = {}
        with self.assertRaisesRegex(BackupConfigurationError, "Object Lock is not enabled"):
            configure_bucket(self.s3, "safetrade-ai-independent-backups", "eu-north-1")
        self.assertEqual(self.s3.calls, [])

    def test_verify_fails_if_public_access_block_missing(self):
        self.s3.public["BlockPublicPolicy"] = False
        with self.assertRaisesRegex(BackupConfigurationError, "all_public_access_blocked"):
            verify_bucket(self.s3, "safetrade-ai-independent-backups", "eu-north-1")

    def test_backup_signs_manifest_and_reads_back_all_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            source.write_text(json.dumps({
                "_store_revision": 4,
                "_store_state": {"cash": 50.0, "positions": {}, "trades": []},
            }), encoding="utf-8")
            result = backup_state(
                self.s3, self.kms, source, "safetrade-ai-independent-backups",
                "eu-north-1", "arn:aws:kms:eu-north-1:930307946704:key/test",
                "930307946704",
            )
            self.assertTrue(result["signature_valid"])
            self.assertTrue(result["readback_valid"])
            self.assertEqual(result["store_revision"], 4)
            self.assertEqual(len(self.s3.objects), 3)

    def test_backup_reads_state_under_the_shared_paper_store_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            source.write_text('{"cash":50}', encoding="utf-8")
            original_lock = aws_backup_module._exclusive_file_lock
            with patch(
                "scripts.aws_backup._exclusive_file_lock",
                wraps=original_lock,
            ) as lock:
                backup_state(
                    self.s3, self.kms, source, "safetrade-ai-independent-backups",
                    "eu-north-1", "kms-key", "930307946704",
                )
            lock.assert_called_once_with(source.with_name("paper_state.json.lock"))


    def test_backup_rejects_malformed_json_before_any_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            source.write_text('{"cash":', encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                backup_state(
                    self.s3, self.kms, source, "safetrade-ai-independent-backups",
                    "eu-north-1", "kms-key", "930307946704",
                )
            self.assertFalse(any(call[0] == "put_object" for call in self.s3.calls))

    def test_backup_rejects_malformed_revision_envelope_before_any_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            source.write_text(json.dumps({
                "_store_revision": 0,
                "_store_state": {"cash": 50.0},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid revision"):
                backup_state(
                    self.s3, self.kms, source, "safetrade-ai-independent-backups",
                    "eu-north-1", "kms-key", "930307946704",
                )
            self.assertFalse(any(call[0] == "put_object" for call in self.s3.calls))

    def test_restore_rejects_signed_manifest_for_different_bucket_before_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            target = Path(tmp) / "restored.json"
            source.write_text('{"cash":50}', encoding="utf-8")
            backup = backup_state(
                self.s3, self.kms, source, "safetrade-ai-independent-backups",
                "eu-north-1", "kms-key", "930307946704",
            )
            manifest_key = backup["manifest_key"]
            manifest = json.loads(self.s3.objects[manifest_key].decode("utf-8"))
            manifest["bucket"] = "different-bucket"
            manifest_bytes = aws_backup_module._canonical_json(manifest)
            self.s3.objects[manifest_key] = manifest_bytes
            self.s3.objects[backup["signature_key"]] = hashlib.sha256(manifest_bytes).digest()
            with self.assertRaisesRegex(BackupConfigurationError, "identity or schema mismatch"):
                restore_state(
                    self.s3, self.kms, "safetrade-ai-independent-backups", "eu-north-1",
                    manifest_key, "kms-key", target,
                )
            self.assertFalse(target.exists())

    def test_restore_verifies_signature_and_exact_state_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            target = Path(tmp) / "restored.json"
            state_bytes = json.dumps({"cash": 50.0, "positions": {}, "trades": []}).encode()
            source.write_bytes(state_bytes)
            backup = backup_state(
                self.s3, self.kms, source, "safetrade-ai-independent-backups",
                "eu-north-1", "kms-key", "930307946704",
            )
            result = restore_state(
                self.s3, self.kms, "safetrade-ai-independent-backups", "eu-north-1",
                backup["manifest_key"], "kms-key", target,
            )
            self.assertEqual(target.read_bytes(), state_bytes)
            self.assertEqual(result["restored_sha256"], hashlib.sha256(state_bytes).hexdigest())

    def test_invalid_signature_does_not_mutate_restore_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            target = Path(tmp) / "restored.json"
            source.write_text('{"cash":50}', encoding="utf-8")
            backup = backup_state(
                self.s3, self.kms, source, "safetrade-ai-independent-backups",
                "eu-north-1", "kms-key", "930307946704",
            )
            self.s3.objects[backup["signature_key"]] = b"bad-signature"
            target.write_text("preserve-me", encoding="utf-8")
            with self.assertRaisesRegex(BackupConfigurationError, "signature is invalid"):
                restore_state(
                    self.s3, self.kms, "safetrade-ai-independent-backups", "eu-north-1",
                    backup["manifest_key"], "kms-key", target,
                )
            self.assertEqual(target.read_text(encoding="utf-8"), "preserve-me")

    def test_restore_refuses_changed_target_before_replace(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "paper_state.json"
            target = Path(tmp) / "restored.json"
            source.write_text('{"cash":50}', encoding="utf-8")
            backup = backup_state(
                self.s3, self.kms, source, "safetrade-ai-independent-backups",
                "eu-north-1", "kms-key", "930307946704",
            )
            target.write_text("existing", encoding="utf-8")
            with self.assertRaisesRegex(BackupConfigurationError, "expected-before hash mismatch"):
                restore_state(
                    self.s3, self.kms, "safetrade-ai-independent-backups", "eu-north-1",
                    backup["manifest_key"], "kms-key", target, "wrong-hash",
                )
            self.assertEqual(target.read_text(encoding="utf-8"), "existing")


if __name__ == "__main__":
    unittest.main()
