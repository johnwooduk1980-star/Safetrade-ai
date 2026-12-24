import json

import bot
import s3_backup


def test_local_paper_save_succeeds_when_signed_backup_service_is_unavailable(monkeypatch, tmp_path):
    state_file = tmp_path / "isolated-paper-state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    monkeypatch.setenv("SAFETRADE_S3_BUCKET", "test-bucket")
    calls = []

    def unexpected_s3_client():
        calls.append("called")
        raise AssertionError("S3 must not be contacted without a signing service")

    monkeypatch.setattr(s3_backup, "_client", unexpected_s3_client)
    state = {"cash": 50.0, "positions": {}, "trades": []}

    result = bot.save_state(state)

    assert result["local_saved"] is True
    assert result["backup"] is None
    assert "No independent ECDSA signing service" in result["backup_error"]
    assert json.loads(state_file.read_text(encoding="utf-8")) == state
    assert calls == []


def test_local_paper_save_without_bucket_does_not_require_signer(monkeypatch, tmp_path):
    state_file = tmp_path / "isolated-paper-state.json"
    monkeypatch.setattr(bot, "STATE_FILE", state_file)
    monkeypatch.delenv("SAFETRADE_S3_BUCKET", raising=False)

    result = bot.save_state({"cash": 50.0, "positions": {}, "trades": []})

    assert result == {"local_saved": True, "backup": None, "backup_error": None}
    assert json.loads(state_file.read_text(encoding="utf-8"))["cash"] == 50.0
