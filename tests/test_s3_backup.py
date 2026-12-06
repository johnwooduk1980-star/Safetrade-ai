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

    def put_object(self, Bucket, Key, Body, **kwargs):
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


def test_backup_is_opt_in(monkeypatch, tmp_path):
    monkeypatch.delenv("SAFETRADE_S3_BUCKET", raising=False)
    assert s3_backup.backup_state_file(tmp_path / "missing.json") is None


def test_backup_rejects_invalid_json(monkeypatch, tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text("not-json")
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test")
    with pytest.raises(s3_backup.BackupError):
        s3_backup.backup_state_file(path)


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
