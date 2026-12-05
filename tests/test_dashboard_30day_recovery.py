"""Thirty-day synthetic paper-ledger crash/recovery and reconciliation audit."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_scan_commit import commit_dashboard_scan
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

TICKERS = ["MSFT", "AAPL", "NVDA", "GOOG", "AMZN"]
DEFAULTS = {
    "starting_cash": 1000.0, "cash": 1000.0, "positions": {}, "trades": [],
    "watchlist": TICKERS, "day_start_equity": 1000.0,
    "day": "2026-01-01", "peak_equity": 1000.0, "locked": False,
    "last_scan": [], "last_scan_date": "Not scanned yet", "processed_candles": {},
}

WORKER = r'''
import os, sys, time
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
from research.dashboard_execution import process_dashboard_session
from research.revisioned_json_store import RevisionedJsonStore, ConcurrentStateUpdate
from research.streamlit_state_adapter import load_session_state, save_session_state

path, mode, day_arg, identity, barrier, ready = sys.argv[1:7]
day_number = int(day_arg) if day_arg else 0
tickers = ["MSFT", "AAPL", "NVDA", "GOOG", "AMZN"]
defaults = {
 "starting_cash":1000.0,"cash":1000.0,"positions":{},"trades":[],
 "watchlist":tickers,"day_start_equity":1000.0,"day":"2026-01-01",
 "peak_equity":1000.0,"locked":False,"last_scan":[],"last_scan_date":"Not scanned yet",
 "processed_candles":{},
}
bot.load_prices = lambda ticker: pd.DataFrame({"Close":[10.8]})
bot.price_in_gbp = lambda ticker, price: float(price)
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = PaperBroker(state)

if mode == "race":
    state["concurrent_writer"] = identity
    Path(ready).write_text("ready")
    deadline = time.time() + 20
    while not Path(barrier).exists():
        if time.time() > deadline:
            raise TimeoutError("race barrier timed out")
        time.sleep(0.01)
    try:
        save_session_state(store, session, state)
        raise SystemExit(0)
    except ConcurrentStateUpdate:
        raise SystemExit(91)

before = {
 "state": __import__("copy").deepcopy(state),
 "cash": broker.cash,
 "positions": __import__("copy").deepcopy(broker.positions),
}
if mode == "replay":
    day = date(2026, 1, 1) + timedelta(days=day_number - 1)
    ticker = tickers[((day_number - 1) // 2) % len(tickers)]
    signal = {"signal":"SELL" if day_number % 2 == 0 else "BUY","stop_pct":0.10,"atr_pct":0.02}
    price = 10.4 if day_number % 2 == 0 else 10.0
    result = process_dashboard_session(
        broker,state,ticker,day.isoformat(),
        {"open":price,"high":price+0.4,"low":price-0.1,"close":price+0.2},
        signal,
    )
    if result["action"] != "skip_duplicate" or state != before["state"] or broker.cash != before["cash"]:
        raise AssertionError("restart replay changed an already committed candle")
    raise SystemExit(0)

day = date(2026, 1, 1) + timedelta(days=day_number - 1)
ticker = tickers[((day_number - 1) // 2) % len(tickers)]
rows = []
if day_number > 1:
    previous_day = day - timedelta(days=1)
    previous_ticker = tickers[((day_number - 2) // 2) % len(tickers)]
    duplicate = process_dashboard_session(
        broker,state,previous_ticker,previous_day.isoformat(),
        {"open":10.0,"high":10.4,"low":9.9,"close":10.2},
        {"signal":"HOLD","stop_pct":0.10,"atr_pct":0.02},
    )
    rows.append({"Ticker":previous_ticker,"Session":previous_day.isoformat(),"Action":duplicate["action"]})

signal_name = "BUY" if day_number % 2 else "SELL"
opening = 10.0 if signal_name == "BUY" else 10.4
result = process_dashboard_session(
    broker,state,ticker,day.isoformat(),
    {"open":opening,"high":opening+0.5,"low":opening-0.1,"close":opening+0.3},
    {"signal":signal_name,"stop_pct":0.10,"atr_pct":0.02},
)
rows.append({"Ticker":ticker,"Session":day.isoformat(),"Action":result["action"]})

if mode in ("before_replace","after_replace"):
    import research.revisioned_json_store as store_module
    real_replace = os.replace
    def terminate_at_replace(source,destination):
        real_replace(source,destination)
        if mode == "before_replace":
            # This branch is replaced below by exiting before real_replace.
            os._exit(90)
        os._exit(90)
    if mode == "before_replace":
        def terminate_before_replace(source,destination):
            os._exit(89)
        store_module.os.replace = terminate_before_replace
    else:
        store_module.os.replace = terminate_at_replace

commit_dashboard_scan(
 state,broker,rows,defaults["watchlist"],day.isoformat()+" 16:30 UTC",
 lambda value:save_session_state(store,session,value),before_snapshot=before,
)
'''

class ThirtyDayRecoveryAuditTests(unittest.TestCase):
    def _worker(self, path, mode, day=0, identity="", barrier="", ready="", expected=0):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path), mode,
             str(day), identity, str(barrier), str(ready)],
            cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(result.returncode, expected,
                         msg=f"mode={mode} day={day} stdout={result.stdout} stderr={result.stderr}")

    def _reconcile(self, state, expected_day):
        self.assertEqual(len(state["processed_candles"]), expected_day)
        self.assertTrue(all(v is True for v in state["processed_candles"].values()))
        self.assertEqual(len(state["trades"]), expected_day // 2)
        self.assertEqual(len(state["positions"]), expected_day % 2)
        self.assertGreaterEqual(state["cash"], 0)
        realized = sum(float(t["pnl"]) for t in state["trades"])
        open_cost = sum(float(p["cost"]) for p in state["positions"].values())
        self.assertAlmostEqual(
            state["cash"] + open_cost, state["starting_cash"] + realized,
            delta=max(0.03, 0.011 * len(state["trades"])),
        )
        fee = float(bot.CONFIG["cost_per_side"])
        for trade in state["trades"]:
            expected_pnl = (
                float(trade["quantity"]) * float(trade["exit"]) * (1 - fee)
                - float(trade["quantity"]) * float(trade["entry"]) * (1 + fee)
            )
            self.assertAlmostEqual(float(trade["pnl"]), expected_pnl, delta=0.011)
        broker = PaperBroker(state)
        with patch.object(bot, "load_prices", side_effect=lambda ticker: pd.DataFrame({"Close":[10.8]})), \
             patch.object(bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)):
            equity = broker.equity()
        unrealized = sum(
            float(p["quantity"]) * 10.8 - float(p["cost"])
            for p in state["positions"].values()
        )
        self.assertAlmostEqual(
            equity, state["starting_cash"] + realized + unrealized,
            delta=max(0.04, 0.012 * len(state["trades"])),
        )
        return deepcopy(state)

    def _race(self, path, directory, revision):
        barrier = Path(directory) / f"race-{revision}.go"
        ready_a = Path(directory) / f"race-{revision}-a.ready"
        ready_b = Path(directory) / f"race-{revision}-b.ready"
        command = [sys.executable, "-c", textwrap.dedent(WORKER)]
        common = [str(path), "race", "0"]
        a = subprocess.Popen(command + common + ["browser-A", str(barrier), str(ready_a)],
                             cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        b = subprocess.Popen(command + common + ["browser-B", str(barrier), str(ready_b)],
                             cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.time() + 20
        while not (ready_a.exists() and ready_b.exists()):
            if time.time() > deadline:
                a.kill(); b.kill()
                self.fail("concurrent browser sessions did not reach the save barrier")
            time.sleep(0.01)
        barrier.write_text("go")
        out_a, err_a = a.communicate(timeout=30)
        out_b, err_b = b.communicate(timeout=30)
        self.assertCountEqual([a.returncode, b.returncode], [0, 91],
                              msg=f"A={out_a} {err_a}; B={out_b} {err_b}")
        state, next_revision = RevisionedJsonStore(path).read()
        self.assertEqual(next_revision, revision + 1)
        self.assertIn(state["concurrent_writer"], {"browser-A", "browser-B"})
        return state, next_revision

    def test_thirty_day_recovery_fees_pnl_risk_locks_and_competing_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-thirty-day-ledger.json"
            store = RevisionedJsonStore(path)
            store.compare_and_swap(None, deepcopy(DEFAULTS))
            expected_revision = 1
            expected_day = 0
            interruption_modes = {8:"before_replace", 15:"after_replace",
                                  22:"before_replace", 27:"after_replace"}
            race_days = {10, 20}

            for day in range(1, 31):
                mode = interruption_modes.get(day)
                if mode:
                    self._worker(path, mode, day, expected=89 if mode == "before_replace" else 90)
                    recovered, revision = store.read()
                    if mode == "before_replace":
                        self.assertEqual(revision, expected_revision)
                        self.assertEqual(len(recovered["processed_candles"]), expected_day)
                        self._worker(path, "scan", day)
                        expected_revision += 1
                        expected_day += 1
                    else:
                        expected_revision += 1
                        expected_day += 1
                        self.assertEqual(revision, expected_revision)
                        self.assertEqual(len(recovered["processed_candles"]), expected_day)
                    durable_after_interruption = store.read()[0]
                    self._worker(path, "replay", day)
                    replayed, replay_revision = store.read()
                    self.assertEqual(replay_revision, expected_revision)
                    self.assertEqual(replayed, durable_after_interruption)
                else:
                    self._worker(path, "scan", day)
                    expected_revision += 1
                    expected_day += 1

                current, revision = store.read()
                self.assertEqual(revision, expected_revision)
                self._reconcile(current, expected_day)

                if day in race_days:
                    current, expected_revision = self._race(path, directory, expected_revision)
                    # Race metadata is deliberately non-financial; every ledger
                    # invariant must remain unchanged after the winning save.
                    self._reconcile(current, expected_day)

            final_state, final_revision = store.read()
            self.assertEqual(expected_day, 30)
            self.assertEqual(final_revision, expected_revision)
            self.assertEqual(len(final_state["trades"]), 15)
            self.assertEqual(final_state["positions"], {})
            self._reconcile(final_state, 30)

    def test_daily_loss_and_drawdown_locks_survive_restart_and_block_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-risk-lock-ledger.json"
            store = RevisionedJsonStore(path)
            state = deepcopy(DEFAULTS)
            state["cash"] = 985.0
            state["day_start_equity"] = 1000.0
            state["peak_equity"] = 1000.0
            state["day"] = str(bot.date.today())
            store.compare_and_swap(None, state)
            loaded, revision = store.read()
            with patch.object(bot, "load_prices", side_effect=lambda ticker: pd.DataFrame({"Close":[10.0]})), \
                 patch.object(bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)), \
                 patch.dict(bot.CONFIG, {"daily_loss_limit":0.01,"max_drawdown":0.05}):
                broker = PaperBroker(loaded)
                self.assertFalse(broker.buy("MSFT", 10.0, 0.10))
                self.assertTrue(loaded["locked"])
                store.compare_and_swap(revision, loaded)
                recovered, recovered_revision = store.read()
                self.assertTrue(recovered["locked"])
                recovered_broker = PaperBroker(recovered)
                self.assertFalse(recovered_broker.buy("AAPL", 10.0, 0.10))
                self.assertEqual(recovered["cash"], 985.0)
                self.assertEqual(recovered["positions"], {})

                drawdown_state = deepcopy(DEFAULTS)
                drawdown_state["cash"] = 940.0
                drawdown_state["day_start_equity"] = 1000.0
                drawdown_state["peak_equity"] = 1000.0
                drawdown_state["day"] = str(bot.date.today())
                drawdown_broker = PaperBroker(drawdown_state)
                with patch.dict(bot.CONFIG, {"daily_loss_limit":0.10,"max_drawdown":0.05}):
                    self.assertFalse(drawdown_broker.buy("NVDA", 10.0, 0.10))
                self.assertTrue(drawdown_state["locked"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
