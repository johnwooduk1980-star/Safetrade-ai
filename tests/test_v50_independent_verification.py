"""Independent clean-process verification of SAFETRADE's paper-only invariants.

This suite deliberately does not import the existing stress-test worker/helpers.
All ledgers, subprocesses and barriers live in temporary directories.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bot
import pandas as pd
from bot import PaperBroker
from research.daily_bar_position import evaluate_position_session
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

DEFAULTS = {
    "starting_cash": 1000.0,
    "cash": 1000.0,
    "positions": {},
    "trades": [],
    "watchlist": ["VERIFY"],
    "day_start_equity": 1000.0,
    "day": "2026-12-05",
    "peak_equity": 1000.0,
    "locked": False,
    "last_scan": [],
    "last_scan_date": "Not scanned yet",
    "processed_candles": {},
}

# This code is executed by a new Python interpreter for every account restart.
RESTART_WORKER = r'''
import sys, json
from pathlib import Path
import pandas as pd
import bot
from bot import PaperBroker
from research.revisioned_json_store import RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

path, ticker, expected_trades = sys.argv[1:4]
defaults = {
    "starting_cash":1000.0,"cash":1000.0,"positions":{},"trades":[],
    "watchlist":["VERIFY"],"day_start_equity":1000.0,"day":"2026-12-05",
    "peak_equity":1000.0,"locked":False,"last_scan":[],
    "last_scan_date":"Not scanned yet","processed_candles":{},
}
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = PaperBroker(state)
if len(state["trades"]) != int(expected_trades):
    raise AssertionError("restart did not reload the complete trade history")
if broker.cash != state["cash"]:
    raise AssertionError("broker cash differs from reloaded dashboard cash")
if state["positions"]:
    raise AssertionError("previous round trip left an unexpected open position")

fee = float(bot.CONFIG["cost_per_side"])
for trade in state["trades"]:
    expected = (
        float(trade["quantity"]) * float(trade["exit"]) * (1-fee)
        - float(trade["quantity"]) * float(trade["entry"]) * (1+fee)
    )
    if abs(float(trade["pnl"]) - expected) > 0.011:
        raise AssertionError("persisted trade P&L does not reconcile to both-side fees")
realized = sum(float(t["pnl"]) for t in state["trades"])
if abs(state["cash"] - (state["starting_cash"] + realized)) > max(0.02, 0.006*len(state["trades"])):
    raise AssertionError("reloaded cash does not reconcile to starting cash plus realized P&L")

with __import__("unittest.mock", fromlist=["patch"]).patch.object(
    bot, "load_prices", side_effect=lambda symbol: pd.DataFrame({"Close":[10.0]})
), __import__("unittest.mock", fromlist=["patch"]).patch.object(
    bot, "price_in_gbp", side_effect=lambda symbol, price: float(price)
):
    if not broker.buy(ticker, 10.0, 0.10):
        raise AssertionError("paper buy failed in independent restart worker")
    position = dict(state["positions"][ticker])
    if not broker.sell(ticker, 11.0, "independent restart round trip"):
        raise AssertionError("paper sell failed in independent restart worker")

revision = save_session_state(store, session, state)
persisted, persisted_revision = store.read()
if revision != persisted_revision or persisted != state:
    raise AssertionError("dashboard session and durable store disagree after commit")
if broker.cash != state["cash"] or broker.positions is not state["positions"]:
    raise AssertionError("PaperBroker and dashboard state disagree after commit")
if state["positions"]:
    raise AssertionError("round trip did not close its position")
print(json.dumps({"revision":revision,"cash":state["cash"],"trades":len(state["trades"])}))
'''

# Every contender loads the same revision before a barrier opens. Only one
# session may commit; all stale sessions must fail closed.
RACE_WORKER = r'''
import sys, time
from pathlib import Path
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

path, identity, barrier, ready = sys.argv[1:5]
defaults = {
    "starting_cash":1000.0,"cash":1000.0,"positions":{},"trades":[],
    "watchlist":["VERIFY"],"day_start_equity":1000.0,"day":"2026-12-05",
    "peak_equity":1000.0,"locked":False,"last_scan":[],
    "last_scan_date":"Not scanned yet","processed_candles":{},
}
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
state["verification_winner"] = identity
Path(ready).write_text("ready")
deadline = time.time() + 90
while not Path(barrier).exists():
    if time.time() > deadline:
        raise TimeoutError("independent race barrier timed out")
    time.sleep(0.005)
try:
    save_session_state(store, session, state)
except ConcurrentStateUpdate:
    raise SystemExit(91)
durable, revision = store.read()
if durable != state or session["_safetrade_paper_state_revision"] != revision:
    raise AssertionError("winning session did not reconcile with durable revision")
raise SystemExit(0)
'''


class IndependentRestartAccountingTests(unittest.TestCase):
    def test_five_fresh_process_restarts_reconcile_cash_fees_and_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "independent-paper-ledger.json"
            store = RevisionedJsonStore(path)
            store.compare_and_swap(None, dict(DEFAULTS))

            for cycle in range(1, 6):
                result = subprocess.run(
                    [sys.executable, "-c", textwrap.dedent(RESTART_WORKER),
                     str(path), f"VERIFY{cycle}", str(cycle-1)],
                    cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
                )
                self.assertEqual(
                    result.returncode, 0,
                    msg=f"restart {cycle}: stdout={result.stdout} stderr={result.stderr}",
                )

                # Parent is another process context: independently reload and
                # verify the broker, dashboard state, revision and fee ledger.
                session = {}
                state = load_session_state(store, session, DEFAULTS)
                broker = PaperBroker(state)
                self.assertEqual(len(state["trades"]), cycle)
                self.assertEqual(state["positions"], {})
                self.assertAlmostEqual(broker.cash, state["cash"], places=10)
                self.assertEqual(session["_safetrade_paper_state_revision"], cycle + 1)
                fee = float(bot.CONFIG["cost_per_side"])
                realized = 0.0
                for trade in state["trades"]:
                    pnl = (
                        float(trade["quantity"]) * float(trade["exit"]) * (1-fee)
                        - float(trade["quantity"]) * float(trade["entry"]) * (1+fee)
                    )
                    self.assertAlmostEqual(float(trade["pnl"]), pnl, delta=0.011)
                    realized += float(trade["pnl"])
                self.assertAlmostEqual(
                    state["cash"], state["starting_cash"] + realized,
                    delta=max(0.02, 0.006*cycle),
                )
                persisted, revision = store.read()
                self.assertEqual(persisted, state)
                self.assertEqual(revision, cycle + 1)


class IndependentThirtyTwoSessionRaceTests(unittest.TestCase):
    def _race(self, store, directory: Path, round_number: int, count: int = 32):
        barrier = directory / f"independent-race-{round_number}.go"
        ready = [directory / f"independent-race-{round_number}-{i}.ready" for i in range(count)]
        before, revision = store.read()
        processes = []
        for index in range(count):
            processes.append(subprocess.Popen(
                [sys.executable, "-c", textwrap.dedent(RACE_WORKER),
                 str(store.path), f"round-{round_number}-session-{index}", str(barrier), str(ready[index])],
                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        deadline = time.time() + 120
        while not all(item.exists() for item in ready):
            if time.time() > deadline:
                for process in processes:
                    process.kill()
                self.fail(f"round {round_number}: sessions failed to reach barrier")
            time.sleep(0.005)
        barrier.write_text("release")
        results = [process.communicate(timeout=120) + (process.returncode,) for process in processes]
        codes = [item[2] for item in results]
        unexpected = [
            {"index":i,"code":item[2],"stdout":item[0],"stderr":item[1]}
            for i,item in enumerate(results) if item[2] not in (0,91)
        ]
        self.assertEqual(codes.count(0), 1, msg=f"round {round_number}: {unexpected}")
        self.assertEqual(codes.count(91), count-1, msg=f"round {round_number}: {unexpected}")
        after, after_revision = store.read()
        self.assertEqual(after_revision, revision+1)
        self.assertIn(after["verification_winner"], {
            f"round-{round_number}-session-{i}" for i in range(count)
        })
        self.assertEqual(after["cash"], before["cash"])
        self.assertEqual(after["trades"], before["trades"])
        self.assertEqual(after["positions"], before["positions"])

    def test_three_independent_32_session_compare_and_swap_races(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "independent-concurrency.json"
            store = RevisionedJsonStore(path)
            store.compare_and_swap(None, dict(DEFAULTS))
            for round_number in range(1, 4):
                self._race(store, Path(directory), round_number)
                state, revision = store.read()
                session = {}
                reloaded = load_session_state(store, session, DEFAULTS)
                self.assertEqual(reloaded, state)
                self.assertEqual(session["_safetrade_paper_state_revision"], revision)


class IndependentStopGapAuditTests(unittest.TestCase):
    def test_extreme_gap_and_intraday_stop_fills_use_only_executable_daily_prices(self):
        cases = [
            # Severe overnight gaps: stop-market fills at the worse opening price.
            (95.0, 42.0, 35.0, "gap_through_stop", 42.0),
            (95.0, 70.0, 65.0, "gap_through_stop", 70.0),
            # At the stop on the open is still a gap/open fill, not a stop-price fill.
            (95.0, 95.0, 90.0, "gap_through_stop", 95.0),
            # No gap: an intraday trade through the stop fills at the stop.
            (95.0, 110.0, 88.0, "intraday_stop", 95.0),
        ]
        for stop, opening, low, reason, fill in cases:
            with self.subTest(stop=stop, opening=opening, low=low):
                result = evaluate_position_session(
                    {}, "VERIFY", "2026-12-05", stop_price=stop,
                    session_open=opening, session_high=max(opening, 120.0),
                    session_low=low, prior_close_strategy_exit=False,
                )
                self.assertEqual(result["action"], "exit")
                self.assertEqual(result["reason"], reason)
                self.assertEqual(result["fill_price"], fill)

    def test_confirmed_prior_close_strategy_exit_precedes_a_severe_gap(self):
        result = evaluate_position_session(
            {}, "VERIFY", "2026-12-05", stop_price=95.0,
            session_open=42.0, session_high=50.0, session_low=35.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(result["reason"], "prior_close_strategy_exit")
        self.assertEqual(result["fill_price"], 42.0)

    def test_untriggered_stop_holds_and_uses_high_only_as_next_session_reference(self):
        result = evaluate_position_session(
            {}, "VERIFY", "2026-12-05", stop_price=95.0,
            session_open=110.0, session_high=125.0, session_low=100.0,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result["action"], "hold")
        self.assertEqual(result["effective_stop"], 95.0)
        self.assertEqual(result["next_session_trailing_reference"], 125.0)

    def test_invalid_gap_ohlc_fails_closed(self):
        for opening, high, low in (
            (90.0, 85.0, 80.0),
            (90.0, 100.0, 95.0),
            (float("nan"), 100.0, 80.0),
            (90.0, float("inf"), 80.0),
        ):
            with self.subTest(opening=opening, high=high, low=low):
                with self.assertRaises(ValueError):
                    evaluate_position_session(
                        {}, "VERIFY", "2026-12-05", stop_price=95.0,
                        session_open=opening, session_high=high, session_low=low,
                        prior_close_strategy_exit=False,
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
