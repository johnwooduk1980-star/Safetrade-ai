import json
from pathlib import Path
import s3_backup

class Body:
    def __init__(self, data): self.data=data
    def read(self): return self.data

class FakeS3:
    def __init__(self): self.data={}
    def put_object(self, Bucket, Key, Body, **kw):
        self.data[(Bucket,Key)]={"body":bytes(Body),"meta":kw.get("Metadata",{})}
    def head_object(self, Bucket, Key):
        o=self.data[(Bucket,Key)]
        return {"ContentLength":len(o["body"]),"Metadata":o["meta"]}
    def get_object(self, Bucket, Key):
        return {"Body":Body(self.data[(Bucket,Key)]["body"])}

def test_backup_creates_verified_object_and_manifest(monkeypatch,tmp_path):
    p=tmp_path/"paper_state.json"
    p.write_text(json.dumps({"cash":50,"positions":{},"trades":[]}))
    fake=FakeS3()
    monkeypatch.setenv("SAFETRADE_S3_BUCKET","test")
    monkeypatch.setattr(s3_backup,"_client",lambda:fake)
    result=s3_backup.backup_state_file(p)
    assert result["sha256"]
    assert ("test",result["key"]) in fake.data
    assert ("test",result["manifest_key"]) in fake.data

def test_backup_is_opt_in(monkeypatch,tmp_path):
    monkeypatch.delenv("SAFETRADE_S3_BUCKET",raising=False)
    assert s3_backup.backup_state_file(tmp_path/"missing.json") is None

def test_restore_refuses_existing_destination(tmp_path):
    p=tmp_path/"exists"; p.mkdir()
    import pytest
    with pytest.raises(s3_backup.BackupError):
        s3_backup.restore_to_isolated_directory("b","k","m",p)
