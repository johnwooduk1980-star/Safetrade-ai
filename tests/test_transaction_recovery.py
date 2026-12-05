from __future__ import annotations

import copy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import bot
from transaction_store import (
    ConcurrentStateError,
    StateIntegrityError,
    atomic_write_json,
    commit_state,
    load_transactional_state,
    recover_state,
    state_digest,
)


class TransactionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper_state.json"
        self.before = {
            "starting_cash": 50.0,
            "cash": 50.0,
            "positions": {},
            "trades": [],
            "day_start_equity": 50.0,
            "day": "2026-12-05",
            "peak_equity": 50.0,
            "locked": False,
            "watchlist": ["AAPL"],
        }
        atomic_write_json(self.path, self.before)

    def tearDown(self):
        self.temp.cleanup()

    def test_buy_or_sell_snapshot_is_committed_as_one_complete_state(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 39.95
        after["positions"]["AAPL"] = {
            "quantity": 0.1, "entry": 100.0, "cost": 10.01,
            "stop": 95.0, "high_water": 100.0, "opened": "2026-12-05",
        }
        commit_state(
            self.path, after, operation="BUY:AAPL",
            expected_before_hash=state_digest(self.before),
        )
        saved = load_transactional_state(self.path)
        self.assertEqual(saved, after)
        self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_recovery_discards_prepared_intent_when_state_is_still_before(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "before-replace",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        self.assertEqual(recover_state(self.path), "rolled_back")
        self.assertEqual(load_transactional_state(self.path), self.before)

    def test_recovery_completes_cleanup_when_state_replacement_already_happened(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        atomic_write_json(self.path, after)
        journal = {
            "tx_id": "after-replace",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        self.assertEqual(recover_state(self.path), "completed")
        self.assertEqual(load_transactional_state(self.path), after)

    def test_recovery_runs_successfully_in_a_fresh_process(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "restart-check",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path, after)
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        script = (
            "from transaction_store import load_transactional_state; "
            f"state=load_transactional_state({str(self.path)!r}); "
            "assert state['cash'] == 40.0"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_unknown_intermediate_state_fails_closed(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "uncertain",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        unknown = copy.deepcopy(self.before)
        unknown["cash"] = 42.0
        atomic_write_json(self.path, unknown)
        with self.assertRaisesRegex(StateIntegrityError, "matches neither side"):
            load_transactional_state(self.path)

    def test_concurrent_stale_commit_is_rejected(self):
        first = copy.deepcopy(self.before)
        first["cash"] = 45.0
        commit_state(
            self.path, first, operation="BUY:AAPL",
            expected_before_hash=state_digest(self.before),
        )
        stale = copy.deepcopy(self.before)
        stale["cash"] = 40.0
        with self.assertRaises(ConcurrentStateError):
            commit_state(
                self.path, stale, operation="BUY:MSFT",
                expected_before_hash=state_digest(self.before),
            )

    def test_corrupt_journal_fails_closed(self):
        atomic_write_json(
            self.path.with_name(self.path.name + ".transaction.json"),
            {"tx_id": "bad", "operation": "BUY:AAPL"},
        )
        with self.assertRaisesRegex(StateIntegrityError, "incomplete"):
            load_transactional_state(self.path)


class PaperBrokerTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper_state.json"
        self.state = {
            "starting_cash": 50.0,
            "cash": 50.0,
            "positions": {},
            "trades": [],
            "watchlist": ["AAPL"],
            "day_start_equity": 50.0,
            "day": str(bot.date.today()),
            "peak_equity": 50.0,
            "locked": False,
        }
        atomic_write_json(self.path, self.state)
        self.original_path = bot.STATE_FILE
        bot.STATE_FILE = self.path

    def tearDown(self):
        bot.STATE_FILE = self.original_path
        self.temp.cleanup()

    def test_buy_and_sell_keep_cash_positions_and_trade_ledger_consistent(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.05))
        saved_buy = load_transactional_state(self.path)
        self.assertIn("AAPL", saved_buy["positions"])
        self.assertAlmostEqual(saved_buy["cash"], broker.cash)
        self.assertEqual(saved_buy["trades"], [])

        quantity = saved_buy["positions"]["AAPL"]["quantity"]
        exit_price = 110.0
        self.assertTrue(broker.sell("AAPL", exit_price, "test exit"))
        saved_sell = load_transactional_state(self.path)
        self.assertNotIn("AAPL", saved_sell["positions"])
        self.assertEqual(len(saved_sell["trades"]), 1)
        self.assertAlmostEqual(saved_sell["cash"], broker.cash)
        self.assertAlmostEqual(saved_sell["trades"][0]["quantity"], round(quantity, 6))

    def test_trailing_stop_and_high_water_are_durably_committed(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.10))
        stop = broker.update_trailing_stop("AAPL", 120.0, 0.02)
        saved = load_transactional_state(self.path)
        position = saved["positions"]["AAPL"]
        self.assertEqual(position["high_water"], 120.0)
        self.assertAlmostEqual(position["stop"], stop)
        self.assertGreaterEqual(stop, 100.0 * (1 - 0.10))

    def test_dashboard_metadata_save_cannot_overwrite_newer_financial_ledger(self):
        stale = copy.deepcopy(self.state)
        newer = copy.deepcopy(self.state)
        newer["cash"] = 45.0
        commit_state(self.path, newer, operation="BUY:AAPL")
        original = bot.STATE_FILE
        bot.STATE_FILE = self.path
        try:
            with self.assertRaises(ConcurrentStateError):
                bot.save_state(stale)
        finally:
            bot.STATE_FILE = original
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["cash"], 45.0)

    def test_dashboard_metadata_save_preserves_current_financial_ledger(self):
        current = copy.deepcopy(self.state)
        current["cash"] = 45.0
        commit_state(self.path, current, operation="BUY:AAPL")
        metadata = copy.deepcopy(current)
        metadata["last_scan_date"] = "05 Dec 2026, 13:00"
        original = bot.STATE_FILE
        bot.STATE_FILE = self.path
        try:
            bot.save_state(metadata)
        finally:
            bot.STATE_FILE = original
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["cash"], 45.0)
        self.assertEqual(saved["last_scan_date"], "05 Dec 2026, 13:00")

    def test_two_broker_sessions_cannot_both_commit_from_same_snapshot(self):
        first = bot.PaperBroker(copy.deepcopy(self.state))
        second = bot.PaperBroker(copy.deepcopy(self.state))
        with unittest.mock.patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(first.buy("AAPL", 100.0, 0.05))
            with self.assertRaises(ConcurrentStateError):
                second.buy("MSFT", 100.0, 0.05)
        saved = load_transactional_state(self.path)
        self.assertEqual(set(saved["positions"]), {"AAPL"})
        self.assertAlmostEqual(saved["cash"], first.cash)


if __name__ == "__main__":
    unittest.main()
