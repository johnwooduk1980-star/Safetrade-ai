"""Multi-scan restart/replay audit using synthetic, isolated paper accounts.

Exercises consecutive committed scans, overlapping candle replay, a stale
browser revision and a hard process exit after the second scan's atomic replace.
No production paper-state file or live broker is accessed.
"""
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
from bot import PaperBroker
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import (
    REVISION_SESSION_KEY,
    load_session_state,
    save_session_state,
)

DEFAULTS = {
    "starting_cash": 1000.0,
    "cash": 1000.0,
    "positions": {},
    "trades": [],
    "watchlist": ["MSFT", "AAPL", "NVDA"],
    "day_start_equity": 1000.0,
    "day": "2026-12-03",
    "peak_equity": 1000.0,
    "locked": False,
    "last_scan": [],
    "last_scan_date": "Not scanned yet",
    "processed_candles": {},
}

WORKER = r'''
import os
import sys
from pathlib import Path

import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_execution import process_dashboard_session
from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
from research.revisioned_json_store import RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state

path, scan_number, crash_after_replace = sys.argv[1], int(sys.argv[2]), sys.argv[3] == "yes"
defaults = {
    "starting_cash": 1000.0, "cash": 1000.0, "positions": {}, "trades": [],
    "watchlist": ["MSFT", "AAPL", "NVDA"], "day_start_equity": 1000.0,
    "day": "2026-12-03", "peak_equity": 1000.0, "locked": False,
    "last_scan": [], "last_scan_date": "Not scanned yet", "processed_candles": {},
}
bot.load_prices = lambda ticker: pd.DataFrame({"Close": [10.0]})
bot.price_in_gbp = lambda ticker, price: float(price)
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = PaperBroker(state)
before = capture_dashboard_scan_state(state, broker)

if scan_number == 1:
    sessions = (
        ("MSFT", "2026-12-04", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02}),
        ("AAPL", "2026-12-04", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02}),
    )
elif scan_number in (2, 3):
    sessions = (
        # Same ticker and candle as scan one: must be a strict no-op.
        ("MSFT", "2026-12-04", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02}),
        # Overlapping watchlist, but a genuinely new AAPL candle.
        ("AAPL", "2026-12-05", {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02}),
        # New ticker and new candle.
        ("NVDA", "2026-12-05", {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02}),
    )
else:
    raise SystemExit("unknown scan number")

rows = []
with __import__("research.dashboard_scan_commit", fromlist=["dashboard_scan_guard"]).dashboard_scan_guard(state, broker, before):
    for ticker, day, signal in sessions:
        ohlc = {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2}
        if scan_number == 2:
            # Keep the existing AAPL holding above its prior trailing stop.
            ohlc = {"open": 10.6, "high": 10.8, "low": 10.5, "close": 10.7}
        result = process_dashboard_session(
            broker, state, ticker, day, ohlc, signal,
        )
        rows.append({"Ticker": ticker, "Session": day, "Action": result["action"]})

if scan_number == 3:
    if any(row["Action"] != "skip_duplicate" for row in rows):
        raise AssertionError("post-restart replay was not fully idempotent")
    if state != before["state"] or broker.cash != before["cash"]:
        raise AssertionError("post-restart duplicate replay mutated the account")
    raise SystemExit(0)

if crash_after_replace:
    import research.revisioned_json_store as store_module
    real_replace = os.replace
    def replace_then_exit(source, destination):
        real_replace(source, destination)
        os._exit(88)
    store_module.os.replace = replace_then_exit

commit_dashboard_scan(
    state, broker, rows, defaults["watchlist"],
    "05 Dec 2026, 16:30" if scan_number == 2 else "04 Dec 2026, 16:30",
    lambda value: save_session_state(store, session, value),
    before_snapshot=before,
)
'''


class ConsecutiveScanRecoveryTests(unittest.TestCase):
    def _run_worker(self, path, scan_number, crash=False):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path),
             str(scan_number), "yes" if crash else "no"],
            cwd=ROOT, capture_output=True, text=True, timeout=45, check=False,
        )
        expected = 88 if crash else 0
        self.assertEqual(
            result.returncode, expected,
            msg=f"scan={scan_number}, stdout={result.stdout}, stderr={result.stderr}",
        )

    def _assert_ledger_reconciles(self, state, expected_candles):
        broker = PaperBroker(state)
        self.assertAlmostEqual(broker.cash, state["cash"], places=12)
        self.assertIs(broker.positions, state["positions"])
        self.assertAlmostEqual(
            state["cash"] + sum(float(p["cost"]) for p in state["positions"].values()),
            state["starting_cash"], places=7,
        )
        self.assertEqual(state["trades"], [])
        self.assertEqual(len(state["processed_candles"]), expected_candles)
        self.assertTrue(all(value is True for value in state["processed_candles"].values()))
        for ticker, position in state["positions"].items():
            self.assertGreater(float(position["quantity"]), 0)
            self.assertGreater(float(position["cost"]), 0)
            self.assertGreater(float(position["stop"]), 0)
        return broker

    def test_two_consecutive_scans_restart_replay_stale_session_and_second_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-multiscan-paper-state.json"
            store = RevisionedJsonStore(path)
            initial = dict(DEFAULTS)
            initial = {**initial, "positions": {}, "trades": [],
                       "processed_candles": {}, "last_scan": []}
            self.assertEqual(store.compare_and_swap(None, initial), 1)

            # Keep a browser session pinned to revision 1 while the other process
            # commits two scans. Its later save must be rejected, never merged.
            stale_session = {}
            stale_state = load_session_state(store, stale_session, DEFAULTS)
            stale_before = {
                "state": __import__("copy").deepcopy(stale_state),
                "cash": stale_state["cash"],
                "positions": __import__("copy").deepcopy(stale_state["positions"]),
            }
            self.assertEqual(stale_session[REVISION_SESSION_KEY], 1)

            # Scan one commits revision 2 in a child process. Parent then reloads
            # it as a fresh process would after restart and checks the exact ledger.
            self._run_worker(path, 1)
            revision_two, rev = store.read()
            self.assertEqual(rev, 2)
            self.assertEqual(
                set(revision_two["processed_candles"]),
                {"MSFT|2026-12-04", "AAPL|2026-12-04"},
            )
            self.assertEqual(set(revision_two["positions"]), {"MSFT", "AAPL"})
            self.assertEqual([r["Ticker"] for r in revision_two["last_scan"]], ["MSFT", "AAPL"])
            self._assert_ledger_reconciles(revision_two, expected_candles=2)

            # Second scan overlaps MSFT's already-processed candle, advances
            # AAPL to a new candle and adds NVDA. The child dies immediately after
            # atomic replacement: restart must recover the whole revision 3.
            self._run_worker(path, 2, crash=True)
            revision_three, rev = store.read()
            self.assertEqual(rev, 3)
            self.assertEqual(
                set(revision_three["processed_candles"]),
                {"MSFT|2026-12-04", "AAPL|2026-12-04",
                 "AAPL|2026-12-05", "NVDA|2026-12-05"},
            )
            self.assertEqual(set(revision_three["positions"]), {"MSFT", "AAPL", "NVDA"})
            self.assertEqual(
                [r["Ticker"] for r in revision_three["last_scan"]],
                ["MSFT", "AAPL", "NVDA"],
            )
            self.assertIn("skip_duplicate", revision_three["last_scan"][0]["Action"])
            self.assertEqual(revision_three["last_scan_date"], "05 Dec 2026, 16:30")
            self._assert_ledger_reconciles(revision_three, expected_candles=4)

            # A third fresh process replays every candle from scan two after
            # recovery. All must be no-ops and the durable revision must remain 3.
            self._run_worker(path, 3)
            after_replay, replay_revision = store.read()
            self.assertEqual(replay_revision, 3)
            self.assertEqual(after_replay, revision_three)

            # The old browser tries to persist a speculative change based on
            # revision 1. The shared revision guard rejects it and preserves
            # the stale in-memory session's original snapshot.
            from research.dashboard_scan_commit import commit_dashboard_scan
            stale_broker = PaperBroker(stale_state)
            stale_state["cash"] = 1.0
            stale_broker.cash = 1.0
            with self.assertRaises(ConcurrentStateUpdate):
                commit_dashboard_scan(
                    stale_state, stale_broker, [{"Ticker": "STALE", "Action": "invalid"}],
                    DEFAULTS["watchlist"], "stale browser save",
                    lambda value: save_session_state(store, stale_session, value),
                    before_snapshot=stale_before,
                )
            self.assertEqual(stale_state, stale_before["state"])
            self.assertEqual(stale_broker.cash, stale_before["cash"])
            self.assertEqual(stale_session[REVISION_SESSION_KEY], 1)

            # Final independent reload proves the stale attempt did not advance
            # or overwrite revision 3, and all revision-to-revision changes balance.
            final_state, final_revision = store.read()
            self.assertEqual(final_revision, 3)
            self.assertEqual(final_state, revision_three)
            self.assertAlmostEqual(
                revision_three["cash"],
                revision_two["cash"] - float(revision_three["positions"]["NVDA"]["cost"]),
                places=7,
            )
            self.assertAlmostEqual(
                revision_two["cash"],
                initial["cash"]
                - float(revision_two["positions"]["MSFT"]["cost"])
                - float(revision_two["positions"]["AAPL"]["cost"]),
                places=7,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
