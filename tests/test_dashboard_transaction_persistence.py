"""Integration tests for the real paper-account JSON format and transaction recovery."""
import json
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

import bot
import pytest
from research.revisioned_json_store import (
    CommitOutcomeUnknown, ConcurrentStateUpdate, RevisionedJsonStore,
)


def legacy_account():
    return {
        "starting_cash": 50.0,
        "cash": 50.0,
        "positions": {},
        "trades": [],
        "watchlist": ["VUSA.L", "VUAG.L", "MSFT", "AAPL"],
        "day_start_equity": 50.0,
        "day": str(date.today()),
        "peak_equity": 50.0,
        "locked": False,
    }


def configure_store(path):
    bot.STATE_FILE = Path(path)


def test_legacy_paper_account_buy_sell_and_restart_preserves_all_ledgers(tmp_path):
    path = tmp_path / "paper_state.json"
    original = legacy_account()
    path.write_text(json.dumps(original), encoding="utf-8")
    configure_store(path)

    state = bot.load_state()
    assert state["cash"] == 50.0
    assert state["positions"] == {}
    assert state["trades"] == []

    broker = bot.PaperBroker(state)
    with patch.object(broker, "equity", return_value=50.0):
        assert broker.buy("MSFT", 10.0, 0.10)
    buy_cash = state["cash"]
    buy_position = dict(state["positions"]["MSFT"])
    saved_buy = bot.save_state(state)
    assert saved_buy["local_saved"] is True
    assert saved_buy["transaction_status"] == "committed"

    # Simulate a new application process: it must read the persisted account,
    # not the previous process's in-memory broker or revision token.
    configure_store(path)
    restarted = bot.load_state()
    assert restarted["cash"] == buy_cash
    assert restarted["positions"]["MSFT"] == buy_position
    assert restarted["trades"] == []

    restarted_broker = bot.PaperBroker(restarted)
    assert restarted_broker.sell("MSFT", 12.0, "integration test exit")
    sell_cash = restarted["cash"]
    expected_trade = dict(restarted["trades"][0])
    saved_sell = bot.save_state(restarted)
    assert saved_sell["transaction_status"] == "committed"

    # A second process restart must preserve cash, closed position and trade.
    configure_store(path)
    final_state = bot.load_state()
    assert final_state["cash"] == sell_cash
    assert final_state["positions"] == {}
    assert final_state["trades"] == [expected_trade]

    # Re-saving the identical snapshot is an idempotent replay, not a second
    # application of the buy/sell or an extra history entry.
    retry = bot.save_state(final_state)
    assert retry["transaction_status"] == "already_committed"
    configure_store(path)
    after_retry = bot.load_state()
    assert after_retry["cash"] == sell_cash
    assert after_retry["positions"] == {}
    assert after_retry["trades"] == [expected_trade]


def test_uncertain_post_replace_commit_is_recovered_from_real_account_file(tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text(json.dumps(legacy_account()), encoding="utf-8")
    configure_store(path)
    state = bot.load_state()
    state["cash"] = 41.25
    state["positions"]["AAPL"] = {
        "quantity": 0.25, "entry": 35.0, "cost": 8.76,
        "stop": 32.0, "high_water": 35.0, "opened": str(date.today()),
    }
    state["trades"].append({
        "date": str(date.today()), "ticker": "MSFT", "entry": 10.0,
        "exit": 11.0, "quantity": 0.5, "pnl": 0.48, "reason": "test",
    })

    real_cas = RevisionedJsonStore.compare_and_swap

    def replace_then_report_uncertain(store, expected_revision, new_state):
        revision = real_cas(store, expected_revision, new_state)
        raise CommitOutcomeUnknown(store.path, revision)

    with patch.object(RevisionedJsonStore, "compare_and_swap",
                      new=replace_then_report_uncertain):
        result = bot.save_state(state)

    assert result["transaction_status"] == "committed_recovered"
    configure_store(path)
    recovered = bot.load_state()
    assert recovered["cash"] == 41.25
    assert recovered["positions"]["AAPL"]["quantity"] == 0.25
    assert len(recovered["trades"]) == 1
    assert recovered["trades"][0]["ticker"] == "MSFT"

    # The on-disk revisioned envelope contains the complete account payload.
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["_store_revision"] == 1
    assert document["_store_state"]["cash"] == 41.25
    assert len(document["_store_state"]["trades"]) == 1


def test_same_transaction_id_retry_after_process_restart_does_not_duplicate_trade(tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text(json.dumps(legacy_account()), encoding="utf-8")
    configure_store(path)
    state = bot.load_state()
    state["cash"] = 45.0
    state["trades"].append({
        "date": str(date.today()), "ticker": "MSFT", "entry": 10.0,
        "exit": 10.0, "quantity": 0.5, "pnl": -0.01, "reason": "restart",
    })
    first = bot.save_state(state)
    assert first["transaction_status"] == "committed"

    configure_store(path)
    loaded = bot.load_state()
    second = bot.save_state(loaded)
    assert second["transaction_status"] == "already_committed"
    configure_store(path)
    final = bot.load_state()
    assert final["cash"] == 45.0
    assert len(final["trades"]) == 1


def test_returning_to_an_earlier_snapshot_is_not_mistaken_for_old_commit(tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text(json.dumps(legacy_account()), encoding="utf-8")
    configure_store(path)
    state = bot.load_state()

    state["cash"] = 45.0
    assert bot.save_state(state)["transaction_status"] == "committed"
    state["cash"] = 50.0
    assert bot.save_state(state)["transaction_status"] == "committed"
    state["cash"] = 45.0
    assert bot.save_state(state)["transaction_status"] == "committed"

    configure_store(path)
    final = bot.load_state()
    assert final["cash"] == 45.0
    assert final.store_revision == 3



def test_concurrent_dashboard_sessions_reject_stale_snapshot(tmp_path):
    path = tmp_path / "paper_state.json"
    path.write_text(json.dumps(legacy_account()), encoding="utf-8")
    configure_store(path)

    # Two independent Streamlit sessions load the same initial revision.
    first_session = bot.load_state()
    second_session = bot.load_state()
    assert first_session.store_revision == second_session.store_revision

    first_session["cash"] = 49.0
    assert bot.save_state(first_session)["transaction_status"] == "committed"

    # The second session must not inherit the first session's newer revision
    # and overwrite its changes with a stale account snapshot.
    second_session["cash"] = 48.0
    with pytest.raises(ConcurrentStateUpdate, match="changed after this session loaded"):
        bot.save_state(second_session)

    latest = bot.load_state()
    assert latest["cash"] == 49.0
