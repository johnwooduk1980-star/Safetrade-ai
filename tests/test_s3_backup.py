import hashlib
import json
import pytest

import s3_backup


class Body:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data


class FakeS3:
    def __init__(self):
        self.data = {}
        self.fail_put_key = None

    def put_object(self, Bucket, Key, Body, **kwargs):
        if self.fail_put_key == Key:
            raise OSError("simulated S3 write failure")
        self.data[(Bucket, Key)] = {
            "body": bytes(Body),
            "meta": kwargs.get("Metadata", {}),
        }

    def head_object(self, Bucket, Key):
        obj = self.data[(Bucket, Key)]
        return {"ContentLength": len(obj["body"]), "Metadata": obj["meta"]}

    def get_object(self, Bucket, Key):
        return {"Body": Body(self.data[(Bucket, Key)]["body"])}


def sample_state(path):
    raw = json.dumps({"cash": 50, "positions": {}, "trades": []}).encode()
    path.write_bytes(raw)
    return raw


def test_backup_creates_verified_object_and_manifest(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    raw = sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    result = s3_backup.backup_state_file(path)

    assert result["sha256"] == hashlib.sha256(raw).hexdigest()
    assert fake.data[("test", result["key"])]["body"] == raw
    manifest = json.loads(fake.data[("test", result["manifest_key"])]["body"])
    assert manifest["object_key"] == result["key"]
    assert manifest["sha256"] == result["sha256"]


def test_blank_prefix_uses_safe_default(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setenv("SAFETRADE_S3_PREFIX", "///")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    result = s3_backup.backup_state_file(path)

    assert result["key"].startswith("safetrade/backups/")
    assert not result["key"].startswith("/")


def test_backup_is_opt_in(monkeypatch, tmp_path):
    monkeypatch.delenv("SAFETRADE_S3_BUCKET", raising=False)
    assert s3_backup.backup_state_file(tmp_path / "missing.json") is None


def test_backup_rejects_invalid_json(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text("not-json")
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    with pytest.raises(s3_backup.BackupError):
        s3_backup.backup_state_file(path)


def test_backup_rejects_non_object_json(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text("[]")
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    with pytest.raises(s3_backup.BackupError, match="JSON object"):
        s3_backup.backup_state_file(path)


def test_backup_object_write_failure_is_reported(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    fake.fail_put_key = "safetrade/backups/object.json"
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)
    # Replace the datetime class rather than mutating its immutable C-level method.
    class FixedDateTime:
        @staticmethod
        def now(tz):
            class FixedStamp:
                @staticmethod
                def strftime(fmt):
                    return "20261206T000000000000Z"
            return FixedStamp()

    monkeypatch.setattr(s3_backup, "datetime", FixedDateTime)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    fake.fail_put_key = f"safetrade/backups/20261206T000000000000Z-{digest[:12]}.json"

    with pytest.raises(s3_backup.BackupError, match="S3 backup failed"):
        s3_backup.backup_state_file(path)


def test_manifest_write_failure_is_reported(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    original_put = fake.put_object
    calls = {"count": 0}

    def fail_manifest(Bucket, Key, Body, **kwargs):
        calls["count"] += 1
        if Key.endswith(".manifest.json"):
            raise OSError("simulated manifest failure")
        return original_put(Bucket, Key, Body, **kwargs)

    fake.put_object = fail_manifest
    with pytest.raises(s3_backup.BackupError, match="uploaded but its manifest was not verified"):
        s3_backup.backup_state_file(path)
    # Backup identity cannot delete objects; orphan remains uncommitted without a manifest.
    assert len(fake.data) == 1


def test_restore_successfully_writes_only_to_isolated_directory(monkeypatch, tmp_path):
    state_path = tmp_path / "source.json"
    raw = sample_state(state_path)
    fake = FakeS3()
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    backup = s3_backup.backup_state_file(state_path)

    destination = tmp_path / "isolated-restore"
    restored = s3_backup.restore_to_isolated_directory(
        "test", backup["key"], backup["manifest_key"], destination
    )

    assert restored == destination / "paper_state.json"
    assert restored.read_bytes() == raw
    assert state_path.read_bytes() == raw


def test_restore_rejects_corrupt_backup_and_cleans_empty_destination(monkeypatch, tmp_path):
    state_path = tmp_path / "source.json"
    sample_state(state_path)
    fake = FakeS3()
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    backup = s3_backup.backup_state_file(state_path)
    fake.data[("test", backup["key"])]["body"] = b'{"cash":0}'

    destination = tmp_path / "failed-restore"
    with pytest.raises(s3_backup.BackupError, match="checksum"):
        s3_backup.restore_to_isolated_directory(
            "test", backup["key"], backup["manifest_key"], destination
        )
    assert not destination.exists()


def test_restore_refuses_existing_destination(monkeypatch, tmp_path):
    destination = tmp_path / "exists"
    destination.mkdir()
    with pytest.raises(s3_backup.BackupError):
        s3_backup.restore_to_isolated_directory("b", "k", "m", destination)
    assert list(destination.iterdir()) == []

@pytest.mark.parametrize(
    "key,manifest_key",
    [
        ("../outside/state.json", "../outside/state.json.manifest.json"),
        ("/absolute/state.json", "/absolute/state.json.manifest.json"),
        ("safe/state.json", "other/state.json.manifest.json"),
        ("safe//state.json", "safe//state.json.manifest.json"),
    ],
)
def test_restore_rejects_unsafe_or_unmatched_object_keys(
    monkeypatch, tmp_path, key, manifest_key
):
    calls = []
    monkeypatch.setattr(s3_backup, "_client", lambda: calls.append("client"))
    destination = tmp_path / "must-not-be-created"
    with pytest.raises(s3_backup.BackupError, match="Invalid backup"):
        s3_backup.restore_to_isolated_directory(
            "test", key, manifest_key, destination
        )
    assert calls == []
    assert not destination.exists()




def test_manifest_verification_rejects_missing_checksum_metadata(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    original_head = fake.head_object

    def head_without_manifest_digest(Bucket, Key):
        result = original_head(Bucket, Key)
        if Key.endswith(".manifest.json"):
            result["Metadata"] = {}
        return result

    fake.head_object = head_without_manifest_digest
    with pytest.raises(s3_backup.BackupError, match="Manifest verification failed"):
        s3_backup.backup_state_file(path)



def test_backup_rejects_object_size_mismatch(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    original_head = fake.head_object

    def head_with_wrong_object_size(Bucket, Key):
        result = original_head(Bucket, Key)
        if not Key.endswith(".manifest.json"):
            result["ContentLength"] += 1
        return result

    fake.head_object = head_with_wrong_object_size
    with pytest.raises(s3_backup.BackupError, match="Backup object verification failed"):
        s3_backup.backup_state_file(path)


def test_restore_rejects_tampered_manifest_body(monkeypatch, tmp_path):
    state_path = tmp_path / "source.json"
    sample_state(state_path)
    fake = FakeS3()
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    backup = s3_backup.backup_state_file(state_path)

    manifest_record = fake.data[("test", backup["manifest_key"])]
    manifest_record["body"] = b'{"format":"safetrade-backup-manifest-v1","object_key":"attacker.json"}'

    with pytest.raises(s3_backup.BackupError, match="manifest integrity"):
        s3_backup.restore_to_isolated_directory(
            "test", backup["key"], backup["manifest_key"], tmp_path / "tampered-restore"
        )
    assert not (tmp_path / "tampered-restore").exists()



def test_backup_rejects_object_readback_checksum_mismatch(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    original_get = fake.get_object

    def get_corrupt_object(Bucket, Key):
        result = original_get(Bucket, Key)
        if not Key.endswith(".manifest.json"):
            return {"Body": Body(b'{"cash":0}')}
        return result

    fake.get_object = get_corrupt_object
    with pytest.raises(s3_backup.BackupError, match="read-back checksum"):
        s3_backup.backup_state_file(path)


def test_backup_rejects_manifest_readback_checksum_mismatch(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    sample_state(path)
    fake = FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)

    original_get = fake.get_object

    def get_corrupt_manifest(Bucket, Key):
        result = original_get(Bucket, Key)
        if Key.endswith(".manifest.json"):
            return {"Body": Body(b'{"tampered":true}')}
        return result

    fake.get_object = get_corrupt_manifest
    with pytest.raises(s3_backup.BackupError, match="Manifest read-back checksum"):
        s3_backup.backup_state_file(path)


def test_save_state_reports_local_success_when_backup_is_unavailable(monkeypatch, tmp_path):
    import bot

    state_file = tmp_path / "paper_state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "")
    result = bot.save_state({"cash": 50, "positions": {}, "trades": []})

    assert result["local_saved"] is True
    assert result["backup"] is None
    assert result["backup_error"] is None
    assert json.loads(state_file.read_text())["cash"] == 50


def test_save_state_reports_backup_failure_without_losing_local_save(monkeypatch, tmp_path):
    import bot

    state_file = tmp_path / "paper_state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")

    def fail_backup(_path):
        raise s3_backup.BackupError("simulated remote outage")

    monkeypatch.setattr(s3_backup, "backup_state_file", fail_backup)
    result = bot.save_state({"cash": 42, "positions": {}, "trades": []})

    assert result["local_saved"] is True
    assert result["backup"] is None
    assert "simulated remote outage" in result["backup_error"]
    assert json.loads(state_file.read_text())["cash"] == 42


def test_save_state_reports_verified_backup_separately(monkeypatch, tmp_path):
    import bot

    state_file = tmp_path / "paper_state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    verified = {"bucket": "test", "key": "backups/state.json", "sha256": "abc"}
    monkeypatch.setattr(s3_backup, "backup_state_file", lambda _path: verified)

    result = bot.save_state({"cash": 25, "positions": {}, "trades": []})

    assert result == {
        "local_saved": True,
        "backup": verified,
        "backup_error": None,
    }
    assert json.loads(state_file.read_text())["cash"] == 25
