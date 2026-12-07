import json

import bot
import s3_backup
from research.revisioned_json_store import RevisionedJsonStore


def test_save_state_atomically_persists_then_backs_up_exact_file(monkeypatch, tmp_path):
    state_file = tmp_path / "paper_state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    observed = []

    def fake_backup(path):
        observed.append((path.read_bytes(), RevisionedJsonStore(path).read()[0]))

    monkeypatch.setattr(s3_backup, "backup_state_file", fake_backup)
    state = {"cash": 47.5, "positions": {}, "trades": []}

    result = bot.save_state(state)

    assert result["local_saved"] is True
    assert result["transaction_status"] == "committed"
    persisted, revision = RevisionedJsonStore(state_file).read()
    assert revision == result["revision"]
    assert {key: value for key, value in persisted.items() if key != "applied_transactions"} == {
        "cash": 47.5, "positions": {}, "trades": []
    }
    assert len(persisted["applied_transactions"]) == 1
    assert observed == [(state_file.read_bytes(), persisted)]
    assert not list(tmp_path.glob(".paper_state.json.*.tmp"))


def test_backup_failure_keeps_complete_local_state_and_reports_failure(monkeypatch, tmp_path):
    state_file = tmp_path / "paper_state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)

    def failed_backup(path):
        raise s3_backup.BackupError("simulated S3 outage")

    monkeypatch.setattr(s3_backup, "backup_state_file", failed_backup)
    state = {"cash": 49.0, "positions": {"VUSA.L": {"quantity": 1}}, "trades": []}

    result = bot.save_state(state)

    assert result["local_saved"] is True
    assert result["backup"] is None
    assert "simulated S3 outage" in result["backup_error"]
    persisted, _ = RevisionedJsonStore(state_file).read()
    assert {key: value for key, value in persisted.items() if key != "applied_transactions"} == {
        "cash": 49.0, "positions": {"VUSA.L": {"quantity": 1}}, "trades": []
    }
    assert not list(tmp_path.glob(".paper_state.json.*.tmp"))
