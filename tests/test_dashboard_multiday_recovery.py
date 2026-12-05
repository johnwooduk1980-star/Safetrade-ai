"""Longer multi-day recovery audit with exits, entries and stale sessions.

All state is synthetic and isolated in a temporary directory. A child process
is killed after writing/fsyncing its temporary state file but before atomic
replacement; recovery must preserve the prior revision and clean the orphan.
"""
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import bot
from bot import PaperBroker
from research.dashboard_scan_commit import (
    capture_dashboard_scan_state,
    commit_dashboard_scan,
)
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
    "watchlist": ["MSFT", "AAPL", "NVDA", "GOOG", "AMZN", "TSLA"],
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

path, scan_number, crash_mode = sys.argv[1], int(sys.argv[2]), sys.argv[3]
defaults = {
    "starting_cash": 1000.0, "cash": 1000.0, "positions": {}, "trades": [],
    "watchlist": ["MSFT", "AAPL", "NVDA", "GOOG", "AMZN", "TSLA"],
    "day_start_equity": 1000.0, "day": "2026-12-03",
    "peak_equity": 1000.0, "locked": False, "last_scan": [],
    "last_scan_date": "Not scanned yet", "processed_candles": {},
}
bot.load_prices = lambda ticker: pd.DataFrame({"Close": [10.0]})
bot.price_in_gbp = lambda ticker, price: float(price)
store = RevisionedJsonStore(Path(path))
session = {}
state = load_session_state(store, session, defaults)
broker = PaperBroker(state)
before = capture_dashboard_scan_state(state, broker)

plans = {
    1: ("2026-12-04", 10.0, [
        ("MSFT", "BUY"), ("AAPL", "BUY"),
    ]),
    2: ("2026-12-05", 11.0, [
        ("MSFT", "BUY"),  # exact duplicate from day one
        ("MSFT", "SELL"), ("AAPL", "HOLD"), ("NVDA", "BUY"),
    ]),
    3: ("2026-12-06", 12.0, [
        ("AAPL", "SELL"), ("NVDA", "HOLD"), ("GOOG", "BUY"),
    ]),
    4: ("2026-12-07", 13.0, [
        ("NVDA", "SELL"), ("GOOG", "HOLD"), ("AMZN", "BUY"),
    ]),
    5: ("2026-12-08", 14.0, [
        ("GOOG", "SELL"), ("AMZN", "HOLD"), ("TSLA", "BUY"),
    ]),
}
if scan_number not in plans:
    raise SystemExit("unknown scan number")
day, opening, items = plans[scan_number]

if scan_number == 1:
    session_dates = [(ticker, day, signal) for ticker, signal in items]
elif scan_number == 2:
    session_dates = [
        ("MSFT", "2026-12-04", "BUY"),
        ("MSFT", day, "SELL"),
        ("AAPL", day, "HOLD"),
        ("NVDA", day, "BUY"),
    ]
else:
    session_dates = [(ticker, day, signal) for ticker, signal in items]

rows = []
with __import__("research.dashboard_scan_commit", fromlist=["dashboard_scan_guard"]).dashboard_scan_guard(state, broker, before):
    for ticker, candle_day, signal_name in session_dates:
        signal = {"signal": signal_name, "stop_pct": 0.10, "atr_pct": 0.02}
        # Keep held positions clear of their trailing stops; exits are driven
        # by the prior-close SELL signal, not by an intraday stop touch.
        ohlc = {
            "open": opening, "high": opening + 1.0,
            "low": opening + 0.5, "close": opening + 0.8,
        }
        result = process_dashboard_session(
            broker, state, ticker, candle_day, ohlc, signal,
        )
        rows.append({
            "Ticker": ticker, "Session": candle_day,
            "Action": result["action"], "Reason": result.get("reason", ""),
        })

if crash_mode == "before_replace":
    import research.revisioned_json_store as store_module
    real_replace = os.replace
    def write_temp_then_exit(source, destination):
        # compare_and_swap has already written and fsynced the temp file.
        # Terminate without finally/rollback or replacing the durable snapshot.
        os._exit(89)
    store_module.os.replace = write_temp_then_exit

commit_dashboard_scan(
    state, broker, rows, defaults["watchlist"],
    day + " 16:30 UTC",
    lambda value: save_session_state(store, session, value),
    before_snapshot=before,
)
'''

class MultiDayRecoveryAuditTests(unittest.TestCase):
    def _worker(self, path, scan_number, crash_mode="none", expected=0):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path),
             str(scan_number), crash_mode],
            cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(
            result.returncode, expected,
            msg=f"scan={scan_number}, stdout={result.stdout}, stderr={result.stderr}",
        )

    def _assert_ledger(self, state, revision, candle_count, trade_tickers, open_tickers):
        broker = PaperBroker(state)
        self.assertAlmostEqual(broker.cash, state["cash"], places=10)
        self.assertIs(broker.positions, state["positions"])
        self.assertEqual(len(state["processed_candles"]), candle_count)
        self.assertTrue(all(v is True for v in state["processed_candles"].values()))
        self.assertEqual([t["ticker"] for t in state["trades"]], trade_tickers)
        self.assertEqual(set(state["positions"]), set(open_tickers))
        self.assertGreaterEqual(state["cash"], 0)
        # Independently reconcile original capital, realized P&L and the
        # acquisition costs of every still-open position. P&L is rounded to
        # pennies in trade history, so allow a small per-trade rounding bound.
        realized = sum(float(t["pnl"]) for t in state["trades"])
        open_cost = sum(float(p["cost"]) for p in state["positions"].values())
        self.assertAlmostEqual(
            state["cash"] + open_cost,
            state["starting_cash"] + realized,
            delta=max(0.03, 0.011 * len(state["trades"])),
        )
        for position in state["positions"].values():
            self.assertGreater(float(position["quantity"]), 0)
            self.assertGreater(float(position["cost"]), 0)
            self.assertGreater(float(position["stop"]), 0)
        self.assertEqual(revision, len(state["processed_candles"]) - (0 if revision == 1 else 0))
        return deepcopy(state)

    def test_five_day_entries_exits_crash_recovery_retry_and_two_stale_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-five-day-paper-state.json"
            store = RevisionedJsonStore(path)
            initial = deepcopy(DEFAULTS)
            self.assertEqual(store.compare_and_swap(None, initial), 1)

            # Preserve stale browser snapshots from two distinct revisions.
            stale_one_session, stale_three_session = {}, {}
            stale_one = load_session_state(store, stale_one_session, DEFAULTS)
            self.assertEqual(stale_one_session[REVISION_SESSION_KEY], 1)

            # Day 1: two entries; revision 2.
            self._worker(path, 1)
            day1, rev = store.read()
            self.assertEqual(rev, 2)
            self.assertEqual(set(day1["positions"]), {"MSFT", "AAPL"})
            self.assertEqual(day1["trades"], [])
            self._assert_ledger(day1, rev, 2, [], ["MSFT", "AAPL"])

            # Day 2: duplicate MSFT candle skipped, MSFT exits, AAPL holds,
            # NVDA enters; revision 3.
            stale_three = load_session_state(store, stale_three_session, DEFAULTS)
            self.assertEqual(stale_three_session[REVISION_SESSION_KEY], 2)
            self._worker(path, 2)
            day2, rev = store.read()
            self.assertEqual(rev, 3)
            self.assertIn("skip_duplicate", day2["last_scan"][0]["Action"])
            self.assertEqual(set(day2["positions"]), {"AAPL", "NVDA"})
            self._assert_ledger(day2, rev, 5, ["MSFT"], ["AAPL", "NVDA"])

            # Day 3: AAPL exits, NVDA holds, GOOG enters; revision 4.
            self._worker(path, 3)
            day3, rev = store.read()
            self.assertEqual(rev, 4)
            self.assertEqual(set(day3["positions"]), {"NVDA", "GOOG"})
            self._assert_ledger(day3, rev, 8, ["MSFT", "AAPL"], ["NVDA", "GOOG"])

            # Day 4 mutates a complete candidate ledger (NVDA exit, GOOG hold,
            # AMZN entry), then dies after temp-file fsync but before replace.
            # The durable account must remain exactly at revision 4.
            self._worker(path, 4, crash_mode="before_replace", expected=89)
            after_crash, crash_revision = store.read()
            self.assertEqual(crash_revision, 4)
            self.assertEqual(after_crash, day3)
            self.assertEqual(
                list(Path(directory).glob(".isolated-five-day-paper-state.json.*.tmp")),
                [],
                "reload should remove the abandoned temp file",
            )

            # Retry day 4 from a freshly loaded snapshot; it must commit once.
            self._worker(path, 4)
            day4, rev = store.read()
            self.assertEqual(rev, 5)
            self.assertEqual(set(day4["positions"]), {"GOOG", "AMZN"})
            self._assert_ledger(day4, rev, 11, ["MSFT", "AAPL", "NVDA"], ["GOOG", "AMZN"])

            # Day 5: GOOG exits, AMZN holds, TSLA enters; revision 6.
            self._worker(path, 5)
            day5, rev = store.read()
            self.assertEqual(rev, 6)
            self.assertEqual(set(day5["positions"]), {"AMZN", "TSLA"})
            self._assert_ledger(
                day5, rev, 14, ["MSFT", "AAPL", "NVDA", "GOOG"], ["AMZN", "TSLA"]
            )

            # Both older browser snapshots now attempt saves. Neither may
            # overwrite or merge over revision 6; rollback restores each view.
            for stale_state, stale_session in (
                (stale_one, stale_one_session),
                (stale_three, stale_three_session),
            ):
                snapshot = {
                    "state": deepcopy(stale_state),
                    "cash": stale_state["cash"],
                    "positions": deepcopy(stale_state["positions"]),
                }
                broker = PaperBroker(stale_state)
                stale_state["cash"] = 1.0
                broker.cash = 1.0
                with self.assertRaises(ConcurrentStateUpdate):
                    commit_dashboard_scan(
                        stale_state, broker, [{"Ticker": "STALE", "Action": "invalid"}],
                        DEFAULTS["watchlist"], "stale browser attempt",
                        lambda value, s=stale_session: save_session_state(store, s, value),
                        before_snapshot=snapshot,
                    )
                self.assertEqual(stale_state, snapshot["state"])
                self.assertAlmostEqual(broker.cash, snapshot["cash"], places=12)

            final_state, final_revision = store.read()
            self.assertEqual(final_revision, 6)
            self.assertEqual(final_state, day5)
            self._assert_ledger(
                final_state, final_revision, 14,
                ["MSFT", "AAPL", "NVDA", "GOOG"], ["AMZN", "TSLA"],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
