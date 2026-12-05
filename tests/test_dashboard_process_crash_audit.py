"""Hard process-termination audit for multi-ticker dashboard scan commits.

Every account and market value is synthetic and lives in a temporary directory.
The child process is terminated with os._exit so Python rollback/finally handlers
cannot run. No production paper-state file or broker is accessed.
"""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bot
from bot import PaperBroker
from research.revisioned_json_store import RevisionedJsonStore


DEFAULTS = {
    "starting_cash": 1000.0,
    "cash": 1000.0,
    "positions": {},
    "trades": [],
    "watchlist": ["MSFT", "AAPL", "NVDA", "TSLA"],
    "day_start_equity": 1000.0,
    "day": str(date.today()),
    "peak_equity": 1000.0,
    "locked": False,
    "last_scan": [],
    "last_scan_date": "Not scanned yet",
    "processed_candles": {},
}

TICKERS = ("MSFT", "AAPL", "NVDA", "TSLA")
SESSION_DATE = "2026-12-04"

CHILD = r'''
import os
import sys
from pathlib import Path

import pandas as pd
import bot
from research.dashboard_execution import process_dashboard_session
from research.dashboard_scan_commit import (
    capture_dashboard_scan_state,
    commit_dashboard_scan,
    dashboard_scan_guard,
)
from research.revisioned_json_store import RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

path, crash_stage = sys.argv[1], sys.argv[2]
defaults = {
    "starting_cash": 1000.0, "cash": 1000.0, "positions": {},
    "trades": [], "watchlist": ["MSFT", "AAPL", "NVDA", "TSLA"],
    "day_start_equity": 1000.0, "day": "2026-12-05",
    "peak_equity": 1000.0, "locked": False, "last_scan": [],
    "last_scan_date": "Not scanned yet", "processed_candles": {},
}
bot.load_prices = lambda ticker: pd.DataFrame({"Close": [10.0]})
bot.price_in_gbp = lambda ticker, price: float(price)

store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = bot.PaperBroker(state)
snapshot = capture_dashboard_scan_state(state, broker)
rows = []

scenarios = (
    ("MSFT", {"signal": "SELL", "stop_pct": 0.10, "atr_pct": 0.02},
     {"open": 9.5, "high": 10.0, "low": 9.2, "close": 9.7}),
    ("AAPL", {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02},
     {"open": 10.0, "high": 10.2, "low": 8.8, "close": 9.5}),
    ("NVDA", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02},
     {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2}),
    ("TSLA", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02},
     {"open": 10.0, "high": 10.6, "low": 9.5, "close": 10.3}),
)

if crash_stage == "before_first":
    os._exit(70)

with dashboard_scan_guard(state, broker, snapshot):
    for index, (ticker, signal, ohlc) in enumerate(scenarios, start=1):
        result = process_dashboard_session(
            broker, state, ticker, "2026-12-04", ohlc, signal
        )
        rows.append({"Ticker": ticker, "Action": result["action"], "Reason": result["reason"]})
        if crash_stage == f"after_{index}":
            os._exit(70 + index)

if crash_stage == "before_commit":
    os._exit(75)

if crash_stage == "during_temp_write":
    import research.revisioned_json_store as store_module
    store_module.os.fsync = lambda fd: os._exit(76)

if crash_stage == "after_replace":
    import research.revisioned_json_store as store_module
    real_replace = os.replace
    def replace_then_terminate(source, destination):
        real_replace(source, destination)
        os._exit(77)
    store_module.os.replace = replace_then_terminate

commit_dashboard_scan(
    state, broker, rows, list(defaults["watchlist"]), "05 Dec 2026, 04:00",
    lambda value: save_session_state(store, session, value),
    before_snapshot=snapshot,
)
'''


class DashboardProcessCrashAuditTests(unittest.TestCase):
    def _seed_account(self, path):
        state = {
            **DEFAULTS,
            "positions": {},
            "trades": [],
            "processed_candles": {},
            "last_scan": [],
        }
        broker = PaperBroker(state)
        with patch.object(bot, "load_prices", return_value=bot.pd.DataFrame({"Close": [10.0]})), patch.object(
            bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)
        ):
            self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
            self.assertTrue(broker.buy("AAPL", 10.0, 0.10))
        state["cash"] = broker.cash
        store = RevisionedJsonStore(path)
        revision = store.compare_and_swap(None, state)
        self.assertEqual(revision, 1)
        return state

    def _crash_child(self, path, stage, expected_code):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(CHILD), str(path), stage],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            expected_code,
            msg=f"child stage={stage}, stdout={result.stdout}, stderr={result.stderr}",
        )

    def _assert_old_snapshot(self, path, initial):
        store = RevisionedJsonStore(path)
        recovered, revision = store.read()
        self.assertEqual(revision, 1)
        self.assertEqual(recovered, initial)
        self.assertEqual(recovered["cash"], initial["cash"])
        self.assertEqual(recovered["positions"], initial["positions"])
        self.assertEqual(recovered["trades"], [])
        self.assertEqual(recovered["processed_candles"], {})
        self.assertEqual(recovered["last_scan"], [])
        self.assertEqual(recovered["last_scan_date"], "Not scanned yet")
        # read() must clean up an orphaned temp file left by a killed writer.
        self.assertEqual(list(path.parent.glob(f".{path.name}.*.tmp")), [])

    def _assert_complete_snapshot(self, recovered, revision, initial):
        self.assertEqual(revision, 2)
        self.assertAlmostEqual(recovered["cash"], recovered["cash"], places=12)
        self.assertEqual(recovered["watchlist"], list(TICKERS))
        self.assertEqual(
            set(recovered["processed_candles"]),
            {f"{ticker}|{SESSION_DATE}" for ticker in TICKERS},
        )
        self.assertTrue(all(value is True for value in recovered["processed_candles"].values()))
        self.assertEqual([row["Ticker"] for row in recovered["last_scan"]], list(TICKERS))
        self.assertEqual([trade["ticker"] for trade in recovered["trades"]], ["MSFT", "AAPL"])
        self.assertEqual(
            [trade["reason"] for trade in recovered["trades"]],
            ["prior_close_strategy_exit", "intraday_stop"],
        )
        self.assertAlmostEqual(recovered["trades"][0]["exit"], 9.5, places=8)
        self.assertAlmostEqual(recovered["trades"][1]["exit"], 9.0, places=8)
        self.assertEqual(set(recovered["positions"]), {"NVDA", "TSLA"})
        self.assertTrue(all(float(p["quantity"]) > 0 for p in recovered["positions"].values()))
        self.assertTrue(all(float(p["cost"]) > 0 for p in recovered["positions"].values()))

        # Reconcile the final cash ledger independently:
        # prior cash + net proceeds from the two exits - costs of two new entries.
        fee = float(bot.CONFIG["cost_per_side"])
        proceeds = sum(
            float(trade["quantity"]) * float(trade["exit"]) * (1.0 - fee)
            for trade in recovered["trades"]
        )
        new_entry_costs = sum(float(position["cost"]) for position in recovered["positions"].values())
        expected_cash = float(initial["cash"]) + proceeds - new_entry_costs
        self.assertAlmostEqual(recovered["cash"], expected_cash, places=8)

        restarted_broker = PaperBroker(recovered)
        self.assertIs(restarted_broker.positions, recovered["positions"])
        self.assertAlmostEqual(restarted_broker.cash, recovered["cash"], places=12)
        self.assertEqual(len(recovered["trades"]), 2)

    def test_real_process_termination_after_each_ticker_keeps_previous_durable_snapshot(self):
        stages = (
            ("before_first", 70),
            ("after_1", 71),
            ("after_2", 72),
            ("after_3", 73),
            ("after_4", 74),
            ("before_commit", 75),
        )
        for stage, exit_code in stages:
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "synthetic-paper-state.json"
                initial = self._seed_account(path)
                self._crash_child(path, stage, exit_code)
                self._assert_old_snapshot(path, initial)

    def test_real_process_termination_during_temp_file_save_keeps_old_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-paper-state.json"
            initial = self._seed_account(path)
            self._crash_child(path, "during_temp_write", 76)
            self._assert_old_snapshot(path, initial)

    def test_real_process_termination_immediately_after_replace_recovers_whole_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-paper-state.json"
            initial = self._seed_account(path)
            self._crash_child(path, "after_replace", 77)
            store = RevisionedJsonStore(path)
            recovered, revision = store.read()
            self._assert_complete_snapshot(recovered, revision, initial)
            self.assertEqual(list(path.parent.glob(f".{path.name}.*.tmp")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
