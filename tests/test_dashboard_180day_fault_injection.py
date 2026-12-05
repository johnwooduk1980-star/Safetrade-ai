"""One-hundred-eighty-day synthetic fault-injection stress test for dashboard/broker/store consistency."""
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_scan_commit import (
    capture_dashboard_scan_state,
    commit_dashboard_scan,
)
from research.revisioned_json_store import CommitOutcomeUnknown, ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

TICKERS = ["MSFT", "AAPL", "NVDA", "GOOG", "AMZN"]
START = date(2026, 1, 1)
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
from copy import deepcopy
import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_execution import process_dashboard_session
from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
from research.revisioned_json_store import CommitOutcomeUnknown, RevisionedJsonStore, ConcurrentStateUpdate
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
bot.load_prices = lambda ticker: pd.DataFrame({"Close":[10.0]})
bot.price_in_gbp = lambda ticker, price: float(price)
bot.CONFIG["daily_loss_limit"] = 0.99
bot.CONFIG["max_drawdown"] = 0.99
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = PaperBroker(state)

if mode == "race":
    state["browser_stress_winner"] = identity
    Path(ready).write_text("ready")
    deadline = time.time() + 120
    while not Path(barrier).exists():
        if time.time() > deadline:
            raise TimeoutError("browser race barrier timed out")
        time.sleep(0.01)
    try:
        save_session_state(store, session, state)
        durable_state, durable_revision = store.read()
        if durable_state != state or broker.cash != state["cash"] or broker.positions is not state["positions"]:
            raise AssertionError("winning browser dashboard, broker and durable ledger diverged")
        raise SystemExit(0)
    except ConcurrentStateUpdate:
        raise SystemExit(91)

def day_plan(number, ticker_index):
    cycle = (number - 1) // 30
    buy_day = 1 + cycle * 30 + ticker_index
    sell_day = 21 + cycle * 30 + ticker_index
    if number == buy_day:
        return "BUY", 10.0
    if number == sell_day:
        # Five deliberately losing cycles, then one recovery/profit cycle.
        return "SELL", 9.5 if cycle < 5 else 10.5
    return "HOLD", 10.0

def process_day(number):
    day = date(2026, 1, 1) + timedelta(days=number - 1)
    before = capture_dashboard_scan_state(state, broker)
    rows = []
    for ticker_index, ticker in enumerate(tickers):
        signal_name, opening = day_plan(number, ticker_index)
        result = process_dashboard_session(
            broker, state, ticker, day.isoformat(),
            {"open":opening,"high":opening+0.2,"low":opening-0.05,"close":opening},
            {"signal":signal_name,"stop_pct":0.10,"atr_pct":0.02},
        )
        rows.append({
            "Ticker":ticker,"Session":day.isoformat(),
            "Action":result["action"],"Reason":result.get("reason",""),
        })
    return before, rows, day

if mode == "replay":
    before_state = deepcopy(state)
    for ticker_index, ticker in enumerate(tickers):
        signal_name, opening = day_plan(day_number, ticker_index)
        result = process_dashboard_session(
            broker,state,ticker,
            (date(2026,1,1)+timedelta(days=day_number-1)).isoformat(),
            {"open":opening,"high":opening+0.2,"low":opening-0.05,"close":opening},
            {"signal":signal_name,"stop_pct":0.10,"atr_pct":0.02},
        )
        if result["action"] != "skip_duplicate":
            raise AssertionError("replay did not skip a previously committed candle")
    if state != before_state:
        raise AssertionError("replay changed the durable dashboard state")
    raise SystemExit(0)

before, rows, day = process_day(day_number)
if mode == "crash_before_save":
    os._exit(88)

if mode in ("crash_before_replace","crash_after_replace","crash_after_directory_sync","uncertain_commit"):
    import research.revisioned_json_store as store_module
    real_replace = os.replace
    real_directory_sync = store_module._fsync_parent_directory
    if mode == "crash_before_replace":
        def stop_before_replace(source,destination):
            os._exit(89)
        store_module.os.replace = stop_before_replace
    elif mode == "crash_after_replace":
        def stop_after_replace(source,destination):
            real_replace(source,destination)
            os._exit(90)
        store_module.os.replace = stop_after_replace
    elif mode == "crash_after_directory_sync":
        def stop_after_directory_sync(path_value,revision):
            real_directory_sync(path_value,revision)
            os._exit(92)
        store_module._fsync_parent_directory = stop_after_directory_sync
    else:
        def uncertain_directory_sync(path_value,revision):
            raise CommitOutcomeUnknown(Path(path_value), revision)
        store_module._fsync_parent_directory = uncertain_directory_sync

try:
    commit_dashboard_scan(
     state,broker,rows,defaults["watchlist"],day.isoformat()+" 16:30 UTC",
     lambda value:save_session_state(store,session,value),before_snapshot=before,
    )
except CommitOutcomeUnknown:
    if mode == "uncertain_commit":
        raise SystemExit(93)
    raise
# Check the actual in-process dashboard state and broker against a fresh
# durable read before this worker exits. The parent independently reloads
# and reconciles that same revision in the test process.
durable_state, durable_revision = store.read()
if durable_state != state:
    raise AssertionError("dashboard in-memory state differs from persisted ledger")
if broker.cash != state["cash"] or broker.positions is not state["positions"]:
    raise AssertionError("dashboard broker cash/positions differ from dashboard state")
'''

class OneHundredEightyDayFaultInjectionTests(unittest.TestCase):
    def _worker(self, path, mode, day=0, identity="", barrier="", ready="", expected=0):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path), mode,
             str(day), identity, str(barrier), str(ready)],
            cwd=ROOT, capture_output=True, text=True, timeout=90, check=False,
        )
        self.assertEqual(
            result.returncode, expected,
            msg=f"mode={mode} day={day} stdout={result.stdout} stderr={result.stderr}",
        )

    @staticmethod
    def _expected_trades(day_number):
        return sum(
            1 for ticker_index in range(len(TICKERS))
            for cycle in range(6)
            if 21 + cycle * 30 + ticker_index <= day_number
        )

    @staticmethod
    def _expected_positions(day_number):
        buys = sum(
            1 for ticker_index in range(len(TICKERS))
            for cycle in range(6)
            if 1 + cycle * 30 + ticker_index <= day_number
        )
        return buys - OneHundredEightyDayFaultInjectionTests._expected_trades(day_number)

    def _reconcile_three_views(self, store, dashboard_state, day_number, expected_revision):
        persisted, revision = store.read()
        self.assertEqual(revision, expected_revision)
        self.assertEqual(dashboard_state, persisted)
        reloaded_session = {}
        reloaded = load_session_state(store, reloaded_session, DEFAULTS)
        self.assertEqual(reloaded, persisted)

        broker = PaperBroker(reloaded)
        self.assertAlmostEqual(broker.cash, persisted["cash"], places=10)
        self.assertIs(broker.positions, reloaded["positions"])
        self.assertEqual(len(persisted["processed_candles"]), day_number * len(TICKERS))
        self.assertTrue(all(v is True for v in persisted["processed_candles"].values()))
        self.assertEqual(len(persisted["trades"]), self._expected_trades(day_number))
        self.assertEqual(len(persisted["positions"]), self._expected_positions(day_number))
        self.assertGreaterEqual(persisted["cash"], 0)

        fee = float(bot.CONFIG["cost_per_side"])
        realized = sum(float(trade["pnl"]) for trade in persisted["trades"])
        for trade in persisted["trades"]:
            expected_pnl = (
                float(trade["quantity"]) * float(trade["exit"]) * (1 - fee)
                - float(trade["quantity"]) * float(trade["entry"]) * (1 + fee)
            )
            self.assertAlmostEqual(float(trade["pnl"]), expected_pnl, delta=0.011)

        open_cost = sum(float(position["cost"]) for position in persisted["positions"].values())
        self.assertAlmostEqual(
            persisted["cash"] + open_cost,
            persisted["starting_cash"] + realized,
            delta=max(0.04, 0.012 * len(persisted["trades"])),
        )

        with patch.object(bot, "load_prices",
                          side_effect=lambda ticker: pd.DataFrame({"Close":[10.0]})), \
             patch.object(bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)):
            equity = broker.equity()
        unrealized = sum(
            float(position["quantity"]) * 10.0 - float(position["cost"])
            for position in persisted["positions"].values()
        )
        self.assertAlmostEqual(
            equity, persisted["starting_cash"] + realized + unrealized,
            delta=max(0.05, 0.015 * len(persisted["trades"])),
        )
        self.assertAlmostEqual(
            equity, persisted["cash"] + sum(
                float(position["quantity"]) * 10.0
                for position in persisted["positions"].values()
            ), places=7,
        )
        return deepcopy(persisted)

    def _compete_many_sessions(self, path, directory, revision, count=24):
        barrier = Path(directory) / f"one-eighty-day-race-{revision}.go"
        ready = [Path(directory) / f"one-eighty-day-race-{revision}-{i}.ready" for i in range(count)]
        processes = []
        for index in range(count):
            command = [
                sys.executable, "-c", textwrap.dedent(WORKER), str(path), "race", "0",
                f"browser-{index:02d}", str(barrier), str(ready[index]),
            ]
            processes.append(subprocess.Popen(
                command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        deadline = time.time() + 120
        while not all(item.exists() for item in ready):
            if time.time() > deadline:
                for process in processes:
                    process.kill()
                self.fail("not all browser sessions reached the simultaneous-save barrier")
            time.sleep(0.01)
        barrier.write_text("release")
        results = [process.communicate(timeout=120) + (process.returncode,) for process in processes]
        codes = [result[2] for result in results]
        unexpected = [
            {"index":i,"returncode":result[2],"stdout":result[0],"stderr":result[1]}
            for i,result in enumerate(results) if result[2] not in (0,91)
        ]
        self.assertEqual(codes.count(0), 1, msg=f"browser winners: {codes}; unexpected={unexpected}")
        self.assertEqual(codes.count(91), count - 1, msg=f"stale browser rejections: {codes}; unexpected={unexpected}")
        state, next_revision = RevisionedJsonStore(path).read()
        self.assertEqual(next_revision, revision + 1)
        self.assertIn(state["browser_stress_winner"], {f"browser-{i:02d}" for i in range(count)})
        return state, next_revision

    def test_180_day_overlapping_positions_repeated_crashes_uncertain_commits_and_24_session_races(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-one-eighty-day-ledger.json"
            store = RevisionedJsonStore(path)
            store.compare_and_swap(None, deepcopy(DEFAULTS))
            expected_revision = 1
            crash_stages = {
                12: ("crash_before_save", 88, False),
                42: ("crash_before_replace", 89, False),
                72: ("crash_after_replace", 90, True),
                102: ("crash_after_directory_sync", 92, True),
                132: ("crash_before_replace", 89, False),
                162: ("crash_before_save", 88, False),
            }
            uncertain_days = {30, 60, 90, 120, 150, 180}
            race_days = {45, 90, 135, 180}
            for day_number in range(1, 181):
                crash = crash_stages.get(day_number)
                if crash:
                    mode, exit_code, committed = crash
                    self._worker(path, mode, day_number, expected=exit_code)
                    after_crash, revision = store.read()
                    if committed:
                        expected_revision += 1
                        self.assertEqual(revision, expected_revision)
                        self.assertEqual(len(after_crash["processed_candles"]), day_number * len(TICKERS))
                    else:
                        self.assertEqual(revision, expected_revision)
                        self.assertEqual(len(after_crash["processed_candles"]), (day_number - 1) * len(TICKERS))
                        self._worker(path, "scan", day_number)
                        expected_revision += 1
                    durable, durable_revision = store.read()
                    self.assertEqual(durable_revision, expected_revision)
                    self._worker(path, "replay", day_number)
                    replayed, replay_revision = store.read()
                    self.assertEqual(replay_revision, expected_revision)
                    self.assertEqual(replayed, durable)
                elif day_number in uncertain_days:
                    # Replacement succeeded but the writer did not receive a
                    # durability acknowledgement. Reload first; never blindly
                    # retry the stale in-memory transaction.
                    self._worker(path, "uncertain_commit", day_number, expected=93)
                    durable, revision = store.read()
                    expected_revision += 1
                    self.assertEqual(revision, expected_revision)
                    self.assertEqual(len(durable["processed_candles"]), day_number * len(TICKERS))
                    self._worker(path, "replay", day_number)
                    replayed, replay_revision = store.read()
                    self.assertEqual(replay_revision, expected_revision)
                    self.assertEqual(replayed, durable)
                else:
                    self._worker(path, "scan", day_number)
                    expected_revision += 1

                current, revision = store.read()
                self.assertEqual(revision, expected_revision)
                self._reconcile_three_views(store, current, day_number, expected_revision)

                if day_number in race_days:
                    current, expected_revision = self._compete_many_sessions(
                        path, directory, expected_revision, count=24,
                    )
                    # The winning metadata-only save must not disturb any of
                    # the dashboard, broker or persisted financial invariants.
                    self._reconcile_three_views(store, current, day_number, expected_revision)

            final_state, final_revision = store.read()
            self.assertEqual(final_revision, expected_revision)
            self.assertEqual(len(final_state["trades"]), 30)
            self.assertEqual(len(final_state["positions"]), 0)
            self.assertEqual(len(final_state["processed_candles"]), 900)
            pnl = [float(trade["pnl"]) for trade in final_state["trades"]]
            self.assertEqual(sum(1 for value in pnl if value < 0), 25)
            self.assertEqual(sum(1 for value in pnl if value > 0), 5)
            self.assertGreaterEqual(float(final_state["cash"]), 0.0)
            self._reconcile_three_views(store, final_state, 180, expected_revision)

    def test_eight_consecutive_losses_lock_restart_and_next_day_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-eight-loss-lock-recovery.json"
            state = deepcopy(DEFAULTS)
            state["day"] = str(date.today())
            state["day_start_equity"] = 1000.0
            state["peak_equity"] = 1000.0
            store = RevisionedJsonStore(path)
            revision = store.compare_and_swap(None, state)

            with patch.object(bot, "load_prices",
                              side_effect=lambda ticker: pd.DataFrame({"Close":[10.0]})), \
                 patch.object(bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)), \
                 patch.dict(bot.CONFIG, {
                     "risk_per_trade":0.02,"max_position_fraction":0.20,
                     "daily_loss_limit":0.99,"max_drawdown":0.99,
                 }):
                broker = PaperBroker(state)
                for ticker in tuple(f"LOSS_{index}" for index in range(8)):
                    if not broker.buy(ticker, 10.0, 0.10):
                        break
                    self.assertTrue(broker.sell(ticker, 9.0, "synthetic consecutive loss"))
                self.assertEqual(len(state["trades"]), 8)
                self.assertTrue(all(float(trade["pnl"]) < 0 for trade in state["trades"]))
                with patch.dict(bot.CONFIG, {"max_drawdown":0.10}):
                    self.assertFalse(broker.buy("LOCKED_ENTRY", 10.0, 0.10))
                self.assertTrue(state["locked"])
                revision = store.compare_and_swap(revision, state)

                recovered, revision = store.read()
                self.assertTrue(recovered["locked"])
                restarted = PaperBroker(recovered)
                self.assertFalse(restarted.buy("RESTART_BLOCKED", 10.0, 0.10))
                self.assertTrue(recovered["locked"])

                class Tomorrow(date):
                    @classmethod
                    def today(cls):
                        return date.fromordinal(date.today().toordinal() + 1)

                with patch.object(bot, "date", Tomorrow), patch.dict(bot.CONFIG, {
                    "daily_loss_limit":0.99,"max_drawdown":0.99,
                }):
                    self.assertTrue(restarted.buy("NEXT_DAY_RECOVERY", 10.0, 0.10))
                self.assertFalse(recovered["locked"])
                self.assertIn("NEXT_DAY_RECOVERY", recovered["positions"])
                self.assertAlmostEqual(restarted.cash, recovered["cash"], places=10)

    def test_depleted_cash_fee_boundary_and_recovery_after_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            state = deepcopy(DEFAULTS)
            state["day"] = str(date.today())
            state["day_start_equity"] = 1000.0
            state["peak_equity"] = 1000.0
            store = RevisionedJsonStore(Path(directory) / "depleted-cash-ledger.json")
            revision = store.compare_and_swap(None, state)
            with patch.object(bot, "load_prices",
                              side_effect=lambda ticker: pd.DataFrame({"Close":[10.0]})), \
                 patch.object(bot, "price_in_gbp", side_effect=lambda ticker, price: float(price)), \
                 patch.dict(bot.CONFIG, {
                     "risk_per_trade":0.50,"max_position_fraction":0.20,
                     "daily_loss_limit":0.99,"max_drawdown":0.99,
                     "cost_per_side":0.005,
                 }):
                broker = PaperBroker(state)
                for ticker in ("CASH_A","CASH_B","CASH_C","CASH_D","CASH_E"):
                    self.assertTrue(broker.buy(ticker,10.0,0.10), ticker)
                self.assertGreaterEqual(broker.cash,0.0)
                self.assertLess(broker.cash,1.0)
                self.assertFalse(broker.buy("CASH_BLOCKED",10.0,0.10))
                self.assertNotIn("CASH_BLOCKED",state["positions"])
                self.assertTrue(broker.sell("CASH_A",10.0,"free cash for recovery test"))
                self.assertTrue(broker.buy("CASH_RECOVERY",10.0,0.10))
                self.assertGreaterEqual(broker.cash,0.0)
                self.assertAlmostEqual(broker.cash,state["cash"],places=10)
                revision = store.compare_and_swap(revision,state)
                reloaded, revision = store.read()
                self.assertEqual(reloaded,state)
                self.assertEqual(len(reloaded["positions"]),5)
                self.assertEqual(len(reloaded["trades"]),1)
                self.assertGreaterEqual(reloaded["cash"],0.0)
                realized = sum(float(t["pnl"]) for t in reloaded["trades"])
                costs = sum(float(p["cost"]) for p in reloaded["positions"].values())
                self.assertAlmostEqual(
                    reloaded["cash"]+costs,
                    reloaded["starting_cash"]+realized,
                    delta=0.02,
                )

if __name__ == "__main__":
    unittest.main(verbosity=2)
