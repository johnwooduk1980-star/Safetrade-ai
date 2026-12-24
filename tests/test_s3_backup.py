import hashlib
import json

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

import s3_backup


class Body:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data


class FakeS3:
    def __init__(self):
        self.data = {}
        self.fail_get_key = None
        self.fail_put_key = None

    def put_object(self, Bucket, Key, Body, **kwargs):
        if self.fail_put_key == Key:
            raise OSError("simulated partial upload")
        self.data[(Bucket, Key)] = {"body": bytes(Body), "meta": kwargs.get("Metadata", {})}

    def head_object(self, Bucket, Key):
        obj = self.data[(Bucket, Key)]
        return {"ContentLength": len(obj["body"]), "Metadata": obj["meta"]}

    def get_object(self, Bucket, Key):
        if self.fail_get_key == Key:
            raise OSError("simulated read-back failure")
        return {"Body": Body(self.data[(Bucket, Key)]["body"])}


@pytest.fixture
def signing(monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1())

    def sign_message(message, algorithm):
        assert algorithm == "ECDSA_SHA_256"
        return private.sign(message, ec.ECDSA(hashes.SHA256()))

    trusted = {"test-key-1": private.public_key()}
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test-bucket")
    fake = FakeS3()
    monkeypatch.setattr(s3_backup, "_client", lambda: fake)
    return trusted, sign_message, fake


def make_backup(tmp_path, signing):
    trusted, sign_message, _ = signing
    source = tmp_path / "fixture-source.json"
    raw = json.dumps({"cash": 50, "positions": {}, "trades": []}, sort_keys=True).encode()
    source.write_bytes(raw)
    result = s3_backup.backup_state_file(
        source, signing_key_id="test-key-1",
        sign_message=sign_message, trusted_public_keys=trusted,
    )
    return source, raw, result


def restore(signing, result, destination):
    return s3_backup.restore_to_isolated_directory(
        "test-bucket", result["key"], result["manifest_key"], destination,
        trusted_public_keys=signing[0],
    )


def test_backup_uploads_data_manifest_and_signature(tmp_path, signing):
    _, raw, result = make_backup(tmp_path, signing)
    fake = signing[2]
    assert fake.data[("test-bucket", result["key"])]["body"] == raw
    assert result["signature_key"] == result["manifest_key"] + ".sig.json"
    assert ("test-bucket", result["signature_key"]) in fake.data


def test_restore_authenticates_and_writes_only_isolated_destination(tmp_path, signing):
    _, raw, result = make_backup(tmp_path, signing)
    restored = restore(signing, result, tmp_path / "restore-only")
    assert restored.read_bytes() == raw
    assert restored.parent == tmp_path / "restore-only"
    assert (tmp_path / "fixture-source.json").read_bytes() == raw


def test_restore_rejects_coordinated_backup_and_manifest_substitution(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    fake = signing[2]
    attacker_raw = b'{"cash":0,"positions":{},"trades":[]}'
    manifest_record = fake.data[("test-bucket", result["manifest_key"])]
    manifest = json.loads(manifest_record["body"])
    manifest["sha256"] = hashlib.sha256(attacker_raw).hexdigest()
    manifest["size_bytes"] = len(attacker_raw)
    forged = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    fake.data[("test-bucket", result["key"])]["body"] = attacker_raw
    manifest_record["body"] = forged
    manifest_record["meta"]["sha256"] = hashlib.sha256(forged).hexdigest()
    destination = tmp_path / "must-not-exist"
    with pytest.raises(s3_backup.BackupError, match="Authenticated restore validation failed"):
        restore(signing, result, destination)
    assert not destination.exists()


def test_restore_rejects_replaced_signature_object(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    signing[2].data[("test-bucket", result["signature_key"])]["body"] = b'{"signature":"attacker"}'
    destination = tmp_path / "bad-signature"
    with pytest.raises(s3_backup.BackupError):
        restore(signing, result, destination)
    assert not destination.exists()


def test_restore_rejects_corrupt_data_object(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    signing[2].data[("test-bucket", result["key"])]["body"] = b'{"cash":0}'
    destination = tmp_path / "corrupt-data"
    with pytest.raises(s3_backup.BackupError, match="checksum"):
        restore(signing, result, destination)
    assert not destination.exists()


def test_restore_rejects_unknown_or_revoked_trust_key(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    destination = tmp_path / "revoked-key"
    with pytest.raises(s3_backup.BackupError):
        s3_backup.restore_to_isolated_directory(
            "test-bucket", result["key"], result["manifest_key"], destination,
            trusted_public_keys={},
        )
    assert not destination.exists()


def test_restore_rejects_unsafe_object_keys_before_remote_access(monkeypatch, tmp_path, signing):
    calls = []
    monkeypatch.setattr(s3_backup, "_client", lambda: calls.append("client"))
    unsafe = [
        ("../outside/state.json", "../outside/state.json.manifest.json"),
        ("/absolute/state.json", "/absolute/state.json.manifest.json"),
        ("safe//state.json", "safe//state.json.manifest.json"),
        ("safe\\outside.json", "safe\\outside.json.manifest.json"),
        ("safe/\x00bad.json", "safe/\x00bad.json.manifest.json"),
    ]
    for key, manifest in unsafe:
        with pytest.raises(s3_backup.BackupError, match="Invalid backup"):
            s3_backup.restore_to_isolated_directory(
                "test-bucket", key, manifest, tmp_path / "never-created",
                trusted_public_keys=signing[0],
            )
    assert calls == []
    assert not (tmp_path / "never-created").exists()


def test_restore_refuses_existing_destination_without_modification(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    destination = tmp_path / "existing"
    destination.mkdir()
    sentinel = destination / "keep.txt"
    sentinel.write_text("do not overwrite")
    with pytest.raises(s3_backup.BackupError, match="exists"):
        restore(signing, result, destination)
    assert sentinel.read_text() == "do not overwrite"


def test_restore_readback_failure_creates_no_destination(tmp_path, signing):
    _, _, result = make_backup(tmp_path, signing)
    signing[2].fail_get_key = result["key"]
    destination = tmp_path / "read-failure"
    with pytest.raises(s3_backup.BackupError, match="validation failed"):
        restore(signing, result, destination)
    assert not destination.exists()


def test_backup_refuses_unsigned_upload_before_contacting_s3(monkeypatch, tmp_path):
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test-bucket")
    calls = []
    monkeypatch.setattr(s3_backup, "_client", lambda: calls.append("client"))
    source = tmp_path / "fixture.json"
    source.write_text('{"cash":50}')
    with pytest.raises(s3_backup.BackupError, match="refusing unsigned backup"):
        s3_backup.backup_state_file(source)
    assert calls == []


def test_backup_signature_readback_failure_is_reported(tmp_path, signing):
    trusted, sign_message, fake = signing
    source = tmp_path / "fixture.json"
    source.write_text('{"cash":50}')
    original_get = fake.get_object

    def fail_signature_readback(Bucket, Key):
        if Key.endswith(".sig.json"):
            raise OSError("signature read-back failure")
        return original_get(Bucket, Key)

    fake.get_object = fail_signature_readback
    with pytest.raises(s3_backup.BackupError, match="S3 backup failed"):
        s3_backup.backup_state_file(
            source, signing_key_id="test-key-1",
            sign_message=sign_message, trusted_public_keys=trusted,
        )


def test_backup_rejects_non_object_json_before_upload(tmp_path, signing):
    source = tmp_path / "invalid.json"
    source.write_text("[]")
    with pytest.raises(s3_backup.BackupError, match="JSON object"):
        s3_backup.backup_state_file(
            source, signing_key_id="test-key-1",
            sign_message=signing[1], trusted_public_keys=signing[0],
        )



def test_partial_signature_upload_leaves_backup_unrestorable(tmp_path, signing):
    trusted, sign_message, fake = signing
    source = tmp_path / "partial.json"
    source.write_text('{"cash":50}')
    original_put = fake.put_object

    def fail_signature_put(Bucket, Key, Body, **kwargs):
        if Key.endswith(".sig.json"):
            raise OSError("simulated interrupted signature upload")
        return original_put(Bucket, Key, Body, **kwargs)

    fake.put_object = fail_signature_put
    with pytest.raises(s3_backup.BackupError, match="S3 backup failed"):
        s3_backup.backup_state_file(
            source, signing_key_id="test-key-1",
            sign_message=sign_message, trusted_public_keys=trusted,
        )
    object_key = next(key for bucket, key in fake.data if not key.endswith(".manifest.json"))
    manifest_key = object_key + ".manifest.json"
    destination = tmp_path / "orphaned-backup"
    with pytest.raises(s3_backup.BackupError, match="validation failed"):
        s3_backup.restore_to_isolated_directory(
            "test-bucket", object_key, manifest_key, destination,
            trusted_public_keys=trusted,
        )
    assert not destination.exists()


def test_restore_cleans_new_directory_when_local_write_fails(tmp_path, signing, monkeypatch):
    from pathlib import Path

    _, _, result = make_backup(tmp_path, signing)
    destination = tmp_path / "write-failure"
    original_open = Path.open

    def fail_restored_state_open(path, *args, **kwargs):
        if path == destination / "paper_state.json":
            raise OSError("simulated local disk write failure")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fail_restored_state_open)
    with pytest.raises(s3_backup.BackupError, match="Isolated restore write failed"):
        restore(signing, result, destination)
    assert not destination.exists()
