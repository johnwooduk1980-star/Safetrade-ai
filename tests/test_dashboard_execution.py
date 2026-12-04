"""Tests for the shared dashboard daily-bar execution path."""
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.dashboard_execution import process_dashboard_session
from bot import PaperBroker

class Broker:
    def __init__(self, positions=None):
        self.positions = positions or {}
        self.cash = 1000.0
        self.sells = []
        self.updates = []
        self.reject_sell = False
        self.reject_stop_update = False
    def buy(self, ticker, price, stop_pct):
        if ticker in self.positions: return False
        self.positions[ticker] = {"entry": price, "stop": price*(1-stop_pct), "quantity": 1.0, "cost": price}
        return True
    def sell(self, ticker, price, reason):
        if self.reject_sell or ticker not in self.positions: return False
        self.sells.append((price, reason))
        del self.positions[ticker]
        return True
    def update_trailing_stop(self, ticker, high, atr_pct):
        if self.reject_stop_update: return None
        self.updates.append((high, atr_pct))
        self.positions[ticker]["stop"] = max(self.positions[ticker]["stop"], high*(1-3*atr_pct))
        return self.positions[ticker]["stop"]

def _dashboard_restart_writer(path, ohlc, sell_signal, results):
    from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import load_session_state, save_session_state
    store = RevisionedJsonStore(path)
    session = {}
    state = load_session_state(store, session, {})
    broker = PaperBroker(state)
    snapshot = capture_dashboard_scan_state(state, broker)
    outcome = process_dashboard_session(broker, state, "MSFT", "2026-12-03", ohlc, sell_signal)
    commit_dashboard_scan(
        state, broker, [{"Ticker": "MSFT", "Action": outcome["action"]}],
        ["MSFT"], "restart-test",
        lambda committed: save_session_state(store, session, committed),
        before_snapshot=snapshot,
    )
    results.put({"writer": "committed", "action": outcome["action"]})


def _dashboard_crash_writer_before_replace(path, ohlc, sell_signal, reached_replace):
    import research.revisioned_json_store as store_module
    from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import load_session_state, save_session_state
    def pause_before_replace(source, destination):
        reached_replace.set()
        while True:
            reached_replace.wait(60)
    store_module.os.replace = pause_before_replace
    store = RevisionedJsonStore(path)
    session = {}
    state = load_session_state(store, session, {})
    broker = PaperBroker(state)
    snapshot = capture_dashboard_scan_state(state, broker)
    outcome = process_dashboard_session(broker, state, 'MSFT', '2026-12-03', ohlc, sell_signal)
    commit_dashboard_scan(state, broker, [{'Ticker': 'MSFT', 'Action': outcome['action']}],
        ['MSFT'], 'pre-replace-crash-test',
        lambda committed: save_session_state(store, session, committed), before_snapshot=snapshot)


def _dashboard_snapshot_reader(path, results):
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import REVISION_SESSION_KEY, load_session_state
    session = {}
    state = load_session_state(RevisionedJsonStore(path), session, {})
    broker = PaperBroker(state)
    results.put({'revision': session[REVISION_SESSION_KEY], 'cash': broker.cash,
        'positions': broker.positions, 'trades': len(state['trades']),
        'processed': dict(state['processed_candles'])})


def _dashboard_crash_writer_before_directory_sync(path, ohlc, sell_signal, results):
    import os
    import research.revisioned_json_store as store_module
    from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import load_session_state, save_session_state
    real_fsync = store_module.os.fsync
    calls = 0
    def crash_on_directory_sync(fd):
        nonlocal calls
        calls += 1
        if calls == 1:
            return real_fsync(fd)
        os._exit(24)  # os.replace has completed; parent-directory fsync has not begun
    store_module.os.fsync = crash_on_directory_sync
    store = RevisionedJsonStore(path)
    session = {}
    state = load_session_state(store, session, {})
    broker = PaperBroker(state)
    snapshot = capture_dashboard_scan_state(state, broker)
    outcome = process_dashboard_session(broker, state, 'MSFT', '2026-12-03', ohlc, sell_signal)
    commit_dashboard_scan(state, broker, [{'Ticker': 'MSFT', 'Action': outcome['action']}],
        ['MSFT'], 'crash-boundary-test',
        lambda committed: save_session_state(store, session, committed), before_snapshot=snapshot)
    results.put({'unexpected': 'writer returned without crashing'})

def _dashboard_restart_reader(path, ohlc, results):
    import copy
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import REVISION_SESSION_KEY, load_session_state
    store = RevisionedJsonStore(path)
    session = {}
    state = load_session_state(store, session, {})
    broker = PaperBroker(state)
    before = copy.deepcopy(state)
    outcome = process_dashboard_session(broker, state, "MSFT", "2026-12-03", ohlc, None)
    results.put({
        "reader": "reloaded", "action": outcome["action"],
        "positions": broker.positions, "trade_count": len(state["trades"]),
        "revision": session[REVISION_SESSION_KEY], "unchanged": state == before,
    })


def _dashboard_multi_ticker_restart_reader(path, ohlc, results):
    from copy import deepcopy
    from bot import PaperBroker
    from research.dashboard_execution import process_dashboard_session
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import REVISION_SESSION_KEY, load_session_state

    session = {}
    state = load_session_state(RevisionedJsonStore(path), session, {})
    broker = PaperBroker(state)
    before = deepcopy(state)
    outcomes = {}
    for ticker in ("MSFT", "AAPL"):
        result = process_dashboard_session(
            broker, state, ticker, "2026-12-03", ohlc, None
        )
        outcomes[ticker] = result["action"]
    results.put({
        "revision": session[REVISION_SESSION_KEY],
        "cash_matches": broker.cash == state["cash"],
        "positions_match": broker.positions == state["positions"],
        "positions_share_state": broker.positions is state["positions"],
        "trade_count": len(state["trades"]),
        "markers": sorted(state["processed_candles"]),
        "outcomes": outcomes,
        "cash": broker.cash,
        "position_cost_total": sum(float(position["cost"]) for position in broker.positions.values()),
        "realized_pnl_total": sum(float(trade["pnl"]) for trade in state["trades"]),
        "starting_cash": float(state["starting_cash"]),
        "unchanged": state == before,
    })


class DashboardExecutionTests(unittest.TestCase):
    def setUp(self):
        self.state = {"processed_candles": {}}
        self.ohlc = {"open":100.0,"high":110.0,"low":95.0,"close":105.0}
        self.buy = {"signal":"BUY","stop_pct":0.10,"atr_pct":0.02,"reason":"prior close buy"}
    def run_session(self, broker, ohlc=None, signal=None):
        return process_dashboard_session(broker,self.state,"MSFT","2026-12-03",ohlc or self.ohlc,signal or self.buy)
    def test_entry_fills_at_open_not_close(self):
        b=Broker(); r=self.run_session(b)
        self.assertEqual(b.positions["MSFT"]["entry"],100.0); self.assertEqual(r["price_gbp"],105.0)
    def test_entry_day_intraday_stop_uses_low(self):
        b=Broker(); r=self.run_session(b,dict(self.ohlc,low=85.0))
        self.assertEqual(r["action"],"Paper entry and same-session stop exit"); self.assertEqual(b.sells[0][0],90.0)
    def test_existing_stop_checked_before_trailing_update(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        r=self.run_session(b,dict(self.ohlc,high=120.0,low=89.0),dict(self.buy,signal="HOLD"))
        self.assertEqual(b.sells[0][0],90.0); self.assertEqual(b.updates,[])
    def test_prior_close_strategy_exit_fills_at_open(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        self.run_session(b,signal=dict(self.buy,signal="SELL"))
        self.assertEqual(b.sells[0][0],100.0)
    def test_existing_stop_gap_through_open_fills_at_open(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        self.run_session(
            b,
            dict(self.ohlc,open=85.0,high=88.0,low=80.0,close=82.0),
            dict(self.buy,signal="HOLD"),
        )
        self.assertEqual(b.sells,[(85.0,"gap_through_stop")])
        self.assertNotIn("MSFT",b.positions)

    def test_trailing_reference_uses_high_after_stop_check(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        self.run_session(b,signal=dict(self.buy,signal="HOLD"))
        self.assertEqual(b.updates,[(110.0,0.02)])
    def test_rejected_exit_rolls_back_position_and_candle_marker(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        b.reject_sell=True
        with self.assertRaises(RuntimeError):
            self.run_session(b,dict(self.ohlc,low=89.0),dict(self.buy,signal="HOLD"))
        self.assertIn("MSFT",b.positions)
        self.assertNotIn("MSFT|2026-12-03",self.state["processed_candles"])

    def test_rejected_trailing_update_rolls_back_and_does_not_mark_candle(self):
        b=Broker({"MSFT":{"entry":100.0,"stop":90.0,"quantity":1.0,"cost":100.0}})
        b.reject_stop_update=True
        with self.assertRaises(RuntimeError):
            self.run_session(b,signal=dict(self.buy,signal="HOLD"))
        self.assertEqual(b.positions["MSFT"]["stop"],90.0)
        self.assertNotIn("MSFT|2026-12-03",self.state["processed_candles"])


    def test_malformed_signal_fails_before_broker_or_candle_mutation(self):
        b=Broker()
        with self.assertRaises(ValueError):
            self.run_session(b,signal=dict(self.buy,stop_pct=float("nan")))
        self.assertEqual(b.positions,{})
        self.assertEqual(b.cash,1000.0)
        self.assertNotIn("MSFT|2026-12-03",self.state["processed_candles"])

    def test_non_finite_or_non_numeric_ohlc_fails_before_mutation(self):
        import math
        invalid_values = [float("nan"), float("inf"), float("-inf"), True, "not-a-price"]
        for invalid in invalid_values:
            with self.subTest(invalid=repr(invalid)):
                b = Broker()
                bad = dict(self.ohlc, high=invalid)
                with self.assertRaises(ValueError):
                    self.run_session(b, ohlc=bad)
                self.assertEqual(b.positions, {})
                self.assertEqual(b.cash, 1000.0)
                self.assertNotIn("MSFT|2026-12-03", self.state["processed_candles"])
                self.state = {"processed_candles": {}}

    def test_non_positive_and_impossible_ohlc_fails_closed(self):
        for bad in (
            dict(self.ohlc, open=0.0),
            dict(self.ohlc, low=-1.0),
            dict(self.ohlc, high=94.0),
            dict(self.ohlc, low=106.0),
        ):
            with self.subTest(bad=bad):
                b = Broker()
                with self.assertRaises(ValueError):
                    self.run_session(b, ohlc=bad)
                self.assertEqual(b.positions, {})
                self.assertEqual(b.cash, 1000.0)
                self.assertNotIn("MSFT|2026-12-03", self.state["processed_candles"])
                self.state = {"processed_candles": {}}

    def test_real_paper_broker_rejects_divergent_cash_ledger(self):
        state = {"cash": 50.0, "positions": {}, "trades": []}
        broker = PaperBroker(state)
        state["cash"] = 49.0
        self.assertFalse(broker._cash_ledger_valid())
        self.assertFalse(broker.buy("MSFT", 10.0, 0.10))
        self.assertEqual(broker.cash, 50.0)
        self.assertEqual(state["cash"], 49.0)
        self.assertEqual(state["positions"], {})
        self.assertEqual(state["trades"], [])

    def test_duplicate_session_does_not_trade(self):
        self.state["processed_candles"]["MSFT|2026-12-03"]=True
        b=Broker(); r=self.run_session(b)
        self.assertEqual(r["action"],"skip_duplicate"); self.assertEqual(b.positions,{})

    def test_duplicate_session_skips_without_dereferencing_malformed_signal(self):
        self.state["processed_candles"]["MSFT|2026-12-03"] = True
        b = Broker()
        result = process_dashboard_session(
            b, self.state, "MSFT", "2026-12-03", self.ohlc, None
        )
        self.assertEqual(result["action"], "skip_duplicate")
        self.assertIsNone(result["signal"])
        self.assertEqual(b.positions, {})
        self.assertEqual(b.sells, [])

    def test_real_broker_entry_rolls_back_when_trailing_stop_persistence_step_fails(self):
        from unittest.mock import patch
        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {},
        }
        broker = PaperBroker(state)
        with patch.object(broker, "update_trailing_stop", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Entry trailing-stop update rejected"):
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-03", self.ohlc, self.buy
                )
        self.assertEqual(state["positions"], {})
        self.assertEqual(state["trades"], [])
        self.assertAlmostEqual(broker.cash, 50.0)
        self.assertAlmostEqual(state["cash"], 50.0)
        self.assertNotIn("MSFT|2026-12-03", state["processed_candles"])



    def test_real_broker_sell_rolls_back_if_candle_commit_fails(self):
        from copy import deepcopy
        from unittest.mock import patch
        from research import dashboard_execution

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {},
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash
        with patch.object(
            dashboard_execution, "mark_candle_processed",
            side_effect=OSError("synthetic candle commit failure"),
        ):
            with self.assertRaisesRegex(OSError, "synthetic candle commit failure"):
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-03", self.ohlc,
                    dict(self.buy, signal="SELL"),
                )
        self.assertEqual(state, before_state)
        self.assertAlmostEqual(broker.cash, before_cash)
        self.assertEqual(broker.positions, state["positions"])



    def test_scan_level_persistence_failure_restores_all_real_broker_changes(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "result"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash
        scan_snapshot = capture_dashboard_scan_state(state, broker)

        result = process_dashboard_session(
            broker, state, "MSFT", "2026-12-03", self.ohlc,
            dict(self.buy, signal="SELL", reason="scan exit"),
        )
        self.assertEqual(result["signal"], "SELL")
        self.assertNotIn("MSFT", broker.positions)
        self.assertNotEqual(broker.cash, before_cash)

        def failed_persist(_snapshot):
            raise OSError("synthetic revisioned commit failure")

        with self.assertRaisesRegex(OSError, "synthetic revisioned commit failure"):
            commit_dashboard_scan(
                state, broker, [{"Ticker": "MSFT", "Action": "Paper sell"}],
                ["MSFT"], "new scan", failed_persist,
                before_snapshot=scan_snapshot,
            )

        self.assertEqual(state, before_state)
        self.assertAlmostEqual(broker.cash, before_cash)
        self.assertEqual(broker.positions, state["positions"])
        self.assertIs(broker.positions, state["positions"])


    def test_multi_ticker_scan_failure_restores_sell_and_buy_as_one_transaction(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "result"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash
        before_positions = deepcopy(broker.positions)
        scan_snapshot = capture_dashboard_scan_state(state, broker)

        sold = process_dashboard_session(
            broker, state, "MSFT", "2026-12-03", self.ohlc,
            dict(self.buy, signal="SELL", reason="first ticker exit"),
        )
        self.assertEqual(sold["signal"], "SELL")
        self.assertNotIn("MSFT", broker.positions)

        bought = process_dashboard_session(
            broker, state, "AAPL", "2026-12-03", self.ohlc,
            dict(self.buy, signal="BUY"),
        )
        self.assertEqual(bought["signal"], "BUY")
        self.assertIn("AAPL", broker.positions)
        self.assertNotEqual(state, before_state)

        def failed_persist(_snapshot):
            raise OSError("synthetic multi-ticker commit failure")

        with self.assertRaisesRegex(OSError, "synthetic multi-ticker commit failure"):
            commit_dashboard_scan(
                state, broker,
                [{"Ticker": "MSFT", "Action": "Paper sell"},
                 {"Ticker": "AAPL", "Action": "Paper buy"}],
                ["MSFT", "AAPL"], "new scan", failed_persist,
                before_snapshot=scan_snapshot,
            )

        self.assertEqual(state, before_state)
        self.assertAlmostEqual(broker.cash, before_cash)
        self.assertEqual(broker.positions, before_positions)
        self.assertIs(broker.positions, state["positions"])


    def test_multi_ticker_scan_commits_once_and_keeps_both_candle_markers(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        snapshot = capture_dashboard_scan_state(state, broker)

        process_dashboard_session(
            broker, state, "MSFT", "2026-12-03", self.ohlc,
            dict(self.buy, signal="SELL", reason="first ticker exit"),
        )
        process_dashboard_session(
            broker, state, "AAPL", "2026-12-03", self.ohlc,
            dict(self.buy, signal="BUY"),
        )

        writes = []
        rows = [{"Ticker": "MSFT"}, {"Ticker": "AAPL"}]
        commit_dashboard_scan(
            state, broker, rows, ["MSFT", "AAPL"], "2026-12-03",
            lambda committed: writes.append(deepcopy(committed)),
            before_snapshot=snapshot,
        )

        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0]["last_scan"], rows)
        self.assertEqual(writes[0]["last_scan_date"], "2026-12-03")
        self.assertIn("MSFT|2026-12-03", writes[0]["processed_candles"])
        self.assertIn("AAPL|2026-12-03", writes[0]["processed_candles"])
        self.assertEqual(state["cash"], broker.cash)
        self.assertIs(broker.positions, state["positions"])


    def test_multi_ticker_scan_survives_real_revisioned_restart_and_skips_duplicates(self):
        from copy import deepcopy
        import tempfile
        from pathlib import Path
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )
        from research.revisioned_json_store import RevisionedJsonStore

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [],
            "last_scan_date": None,
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            revision = store.compare_and_swap(None, state)
            snapshot = capture_dashboard_scan_state(state, broker)

            sold = process_dashboard_session(
                broker, state, "MSFT", "2026-12-03", self.ohlc,
                dict(self.buy, signal="SELL", reason="restart integration exit"),
            )
            bought = process_dashboard_session(
                broker, state, "AAPL", "2026-12-03", self.ohlc,
                dict(self.buy, signal="BUY"),
            )
            self.assertEqual(sold["signal"], "SELL")
            self.assertEqual(bought["signal"], "BUY")

            commit_dashboard_scan(
                state, broker,
                [{"Ticker": "MSFT", "Action": "Paper sell"},
                 {"Ticker": "AAPL", "Action": "Paper buy"}],
                ["MSFT", "AAPL"], "2026-12-03",
                lambda committed: store.compare_and_swap(revision, committed),
                before_snapshot=snapshot,
            )

            recovered, recovered_revision = store.read()
            self.assertEqual(recovered_revision, revision + 1)
            self.assertEqual(recovered["cash"], broker.cash)
            self.assertEqual(recovered["positions"], broker.positions)
            self.assertIn("MSFT|2026-12-03", recovered["processed_candles"])
            self.assertIn("AAPL|2026-12-03", recovered["processed_candles"])
            self.assertEqual(len(recovered["trades"]), 1)
            restarted = PaperBroker(recovered)
            before_restart_state = deepcopy(recovered)

            for ticker in ("MSFT", "AAPL"):
                duplicate = process_dashboard_session(
                    restarted, recovered, ticker, "2026-12-03",
                    self.ohlc, None,
                )
                self.assertEqual(duplicate["action"], "skip_duplicate")

            self.assertEqual(recovered, before_restart_state)
            self.assertEqual(restarted.positions, recovered["positions"])
            self.assertEqual(len(recovered["trades"]), 1)


    def test_multi_ticker_dashboard_ledger_recovers_consistently_in_fresh_process(self):
        import multiprocessing
        import tempfile
        from pathlib import Path
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )
        from research.revisioned_json_store import RevisionedJsonStore

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [], "last_scan_date": None,
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            revision = store.compare_and_swap(None, state)
            snapshot = capture_dashboard_scan_state(state, broker)
            sold = process_dashboard_session(
                broker, state, "MSFT", "2026-12-03", self.ohlc,
                dict(self.buy, signal="SELL", reason="fresh-process consistency"),
            )
            bought = process_dashboard_session(
                broker, state, "AAPL", "2026-12-03", self.ohlc,
                dict(self.buy, signal="BUY"),
            )
            self.assertEqual(sold["signal"], "SELL")
            self.assertEqual(bought["signal"], "BUY")
            commit_dashboard_scan(
                state, broker,
                [{"Ticker": "MSFT", "Action": "Paper sell"},
                 {"Ticker": "AAPL", "Action": "Paper buy"}],
                ["MSFT", "AAPL"], "2026-12-03",
                lambda committed: store.compare_and_swap(revision, committed),
                before_snapshot=snapshot,
            )

            context = multiprocessing.get_context("spawn")
            results = context.Queue()
            reader = context.Process(
                target=_dashboard_multi_ticker_restart_reader,
                args=(str(store.path), self.ohlc, results),
            )
            reader.start()
            reader.join(20)
            if reader.is_alive():
                reader.terminate()
                reader.join()
                self.fail("Fresh-process dashboard ledger reader did not finish")
            self.assertEqual(reader.exitcode, 0)
            recovered = results.get(timeout=5)

        self.assertTrue(recovered["cash_matches"])
        self.assertTrue(recovered["positions_match"])
        self.assertTrue(recovered["positions_share_state"])
        # Cash plus open-position cost basis must reconcile to starting cash
        # plus realised P/L (trade P/L is stored rounded to pennies).
        ledger_total = (
            recovered["cash"] + recovered["position_cost_total"]
        )
        expected_total = (
            recovered["starting_cash"] + recovered["realized_pnl_total"]
        )
        self.assertAlmostEqual(ledger_total, expected_total, delta=0.011)
        self.assertEqual(recovered["trade_count"], 1)
        self.assertEqual(
            recovered["markers"],
            ["AAPL|2026-12-03", "MSFT|2026-12-03"],
        )
        self.assertEqual(
            recovered["outcomes"],
            {"MSFT": "skip_duplicate", "AAPL": "skip_duplicate"},
        )
        self.assertTrue(recovered["unchanged"])
        self.assertEqual(recovered["revision"], 2)

    def test_stale_durable_revision_rolls_back_complete_multi_ticker_scan(self):
        from copy import deepcopy
        import tempfile
        from pathlib import Path
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )
        from research.revisioned_json_store import (
            ConcurrentStateUpdate, RevisionedJsonStore,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "result"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            revision = store.compare_and_swap(None, state)
            snapshot = capture_dashboard_scan_state(state, broker)

            process_dashboard_session(
                broker, state, "MSFT", "2026-12-03", self.ohlc,
                dict(self.buy, signal="SELL", reason="stale conflict exit"),
            )
            process_dashboard_session(
                broker, state, "AAPL", "2026-12-03", self.ohlc,
                dict(self.buy, signal="BUY"),
            )
            self.assertNotIn("MSFT", broker.positions)
            self.assertIn("AAPL", broker.positions)

            # A second session wins the revision before this scan attempts
            # its durable commit. The scan must fail closed and roll back.
            concurrent_state = deepcopy(before_state)
            concurrent_state["other_session_marker"] = "committed first"
            competing_revision = store.compare_and_swap(revision, concurrent_state)
            self.assertEqual(competing_revision, revision + 1)

            with self.assertRaises(ConcurrentStateUpdate):
                commit_dashboard_scan(
                    state, broker,
                    [{"Ticker": "MSFT", "Action": "Paper sell"},
                     {"Ticker": "AAPL", "Action": "Paper buy"}],
                    ["MSFT", "AAPL"], "2026-12-03",
                    lambda committed: store.compare_and_swap(revision, committed),
                    before_snapshot=snapshot,
                )

            self.assertEqual(state, before_state)
            self.assertAlmostEqual(broker.cash, before_cash)
            self.assertEqual(broker.positions, state["positions"])
            self.assertIs(broker.positions, state["positions"])

            durable_state, durable_revision = store.read()
            self.assertEqual(durable_revision, competing_revision)
            self.assertEqual(durable_state, concurrent_state)
            self.assertNotIn("MSFT|2026-12-03", durable_state["processed_candles"])
            self.assertNotIn("AAPL|2026-12-03", durable_state["processed_candles"])
            self.assertEqual(durable_state["trades"], before_state["trades"])

            # Recovery explicitly reloads the winning durable revision; the
            # rejected stale scan is not silently replayed.
            from research.streamlit_state_adapter import (
                REVISION_SESSION_KEY, load_session_state,
            )
            recovered_session = {}
            recovered_state = load_session_state(store, recovered_session, {})
            self.assertEqual(recovered_state, concurrent_state)
            self.assertEqual(
                recovered_session[REVISION_SESSION_KEY], competing_revision
            )
            self.assertNotIn("MSFT|2026-12-03", recovered_state["processed_candles"])
            self.assertNotIn("AAPL|2026-12-03", recovered_state["processed_candles"])
            self.assertEqual(len(recovered_state["trades"]), len(before_state["trades"]))


    def test_dashboard_scan_rolls_back_on_base_exception_during_persist(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "result"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash
        snapshot = capture_dashboard_scan_state(state, broker)

        process_dashboard_session(
            broker, state, "MSFT", "2026-12-03", self.ohlc,
            dict(self.buy, signal="SELL", reason="base exception rollback"),
        )
        self.assertNotIn("MSFT", broker.positions)

        def interrupted_persist(committed):
            # Model a persistence adapter that mutates its input before a
            # Streamlit-style control-flow exception interrupts the save.
            committed["partial_write_marker"] = True
            raise KeyboardInterrupt("synthetic BaseException during persistence")

        with self.assertRaisesRegex(KeyboardInterrupt, "synthetic BaseException"):
            commit_dashboard_scan(
                state, broker, [{"Ticker": "MSFT", "Action": "Paper sell"}],
                ["MSFT"], "new scan", interrupted_persist,
                before_snapshot=snapshot,
            )

        self.assertEqual(state, before_state)
        self.assertAlmostEqual(broker.cash, before_cash)
        self.assertEqual(broker.positions, state["positions"])
        self.assertIs(broker.positions, state["positions"])


    def test_dashboard_trade_recovers_in_fresh_process_after_writer_exits(self):
        import multiprocessing
        import tempfile
        from pathlib import Path
        from research.revisioned_json_store import RevisionedJsonStore

        initial = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [], "last_scan_date": None,
        }
        seed_broker = PaperBroker(initial)
        self.assertTrue(seed_broker.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard-state.json"
            RevisionedJsonStore(path).compare_and_swap(None, initial)
            context = multiprocessing.get_context("spawn")
            writer_results = context.Queue()
            writer = context.Process(
                target=_dashboard_restart_writer,
                args=(str(path), self.ohlc, dict(self.buy, signal="SELL"), writer_results),
            )
            writer.start()
            writer.join(15)
            self.assertFalse(writer.is_alive(), "dashboard writer did not exit")
            self.assertEqual(writer.exitcode, 0)
            self.assertEqual(writer_results.get(timeout=3)["writer"], "committed")

            reader_results = context.Queue()
            reader = context.Process(
                target=_dashboard_restart_reader,
                args=(str(path), self.ohlc, reader_results),
            )
            reader.start()
            reader.join(15)
            self.assertFalse(reader.is_alive(), "fresh dashboard reader did not exit")
            self.assertEqual(reader.exitcode, 0)
            recovered = reader_results.get(timeout=3)
            self.assertEqual(recovered["reader"], "reloaded")
            self.assertEqual(recovered["action"], "skip_duplicate")
            self.assertEqual(recovered["trade_count"], 1)
            self.assertNotIn("MSFT", recovered["positions"])
            self.assertTrue(recovered["unchanged"])
            self.assertEqual(recovered["revision"], 2)


    def test_two_stale_sessions_cannot_commit_duplicate_sell_of_same_position(self):
        from copy import deepcopy
        import tempfile
        from pathlib import Path
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )
        from research.revisioned_json_store import (
            ConcurrentStateUpdate, RevisionedJsonStore,
        )

        initial = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [],
            "last_scan_date": None,
        }
        seed_broker = PaperBroker(initial)
        self.assertTrue(seed_broker.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            revision = store.compare_and_swap(None, initial)
            session_a_state, session_a_revision = store.read()
            session_b_state, session_b_revision = store.read()
            self.assertEqual(session_a_revision, revision)
            self.assertEqual(session_b_revision, revision)

            broker_a = PaperBroker(session_a_state)
            broker_b = PaperBroker(session_b_state)
            snapshot_a = capture_dashboard_scan_state(session_a_state, broker_a)
            snapshot_b = capture_dashboard_scan_state(session_b_state, broker_b)
            sell_signal = dict(self.buy, signal="SELL", reason="competing session exit")

            result_a = process_dashboard_session(
                broker_a, session_a_state, "MSFT", "2026-12-03",
                self.ohlc, sell_signal,
            )
            result_b = process_dashboard_session(
                broker_b, session_b_state, "MSFT", "2026-12-03",
                self.ohlc, sell_signal,
            )
            self.assertEqual(result_a["signal"], "SELL")
            self.assertEqual(result_b["signal"], "SELL")
            self.assertNotIn("MSFT", broker_a.positions)
            self.assertNotIn("MSFT", broker_b.positions)

            commit_dashboard_scan(
                session_a_state, broker_a,
                [{"Ticker": "MSFT", "Action": "Paper sell"}],
                ["MSFT"], "2026-12-03",
                lambda committed: store.compare_and_swap(session_a_revision, committed),
                before_snapshot=snapshot_a,
            )

            with self.assertRaises(ConcurrentStateUpdate):
                commit_dashboard_scan(
                    session_b_state, broker_b,
                    [{"Ticker": "MSFT", "Action": "Paper sell"}],
                    ["MSFT"], "2026-12-03",
                    lambda committed: store.compare_and_swap(session_b_revision, committed),
                    before_snapshot=snapshot_b,
                )

            durable, durable_revision = store.read()
            self.assertEqual(durable_revision, revision + 1)
            self.assertEqual(len(durable["trades"]), 1)
            self.assertNotIn("MSFT", durable["positions"])
            self.assertEqual(durable["cash"], broker_a.cash)
            self.assertEqual(len(session_b_state["trades"]), 0)
            self.assertIn("MSFT", session_b_state["positions"])
            self.assertEqual(session_b_state["cash"], broker_b.cash)
            self.assertEqual(broker_b.positions, session_b_state["positions"])
            self.assertIs(broker_b.positions, session_b_state["positions"])


    def test_process_crash_before_replace_recovers_complete_old_snapshot_in_fresh_process(self):
        import multiprocessing
        import tempfile
        from pathlib import Path
        from research.revisioned_json_store import RevisionedJsonStore
        initial = {'starting_cash': 50.0, 'cash': 50.0, 'positions': {}, 'trades': [],
            'watchlist': ['MSFT'], 'day_start_equity': 50.0, 'day': '2026-12-03',
            'peak_equity': 50.0, 'locked': False, 'processed_candles': {},
            'last_scan': [], 'last_scan_date': None}
        self.assertTrue(PaperBroker(initial).buy('MSFT', 10.0, 0.10))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'dashboard-state.json'
            RevisionedJsonStore(path).compare_and_swap(None, initial)
            context = multiprocessing.get_context('spawn')
            reached = context.Event()
            writer = context.Process(target=_dashboard_crash_writer_before_replace,
                args=(str(path), self.ohlc, dict(self.buy, signal='SELL'), reached))
            writer.start()
            self.assertTrue(reached.wait(10), 'writer did not reach pre-replace boundary')
            writer.terminate()
            writer.join(10)
            self.assertFalse(writer.is_alive())
            self.assertNotEqual(writer.exitcode, 0)
            results = context.Queue()
            reader = context.Process(target=_dashboard_snapshot_reader, args=(str(path), results))
            reader.start()
            reader.join(15)
            self.assertFalse(reader.is_alive(), 'fresh snapshot reader did not exit')
            self.assertEqual(reader.exitcode, 0)
            recovered = results.get(timeout=3)
            self.assertEqual(recovered['revision'], 1)
            self.assertAlmostEqual(recovered['cash'], initial['cash'])
            self.assertIn('MSFT', recovered['positions'])
            self.assertEqual(recovered['trades'], 0)
            self.assertEqual(recovered['processed'], {})

    @unittest.skipIf(__import__('os').name == 'nt', 'POSIX directory fsync boundary')
    def test_process_crash_after_replace_before_directory_sync_recovers_in_fresh_dashboard_process(self):
        import multiprocessing
        import tempfile
        from pathlib import Path
        from research.revisioned_json_store import RevisionedJsonStore
        initial = {
            'starting_cash': 50.0, 'cash': 50.0, 'positions': {}, 'trades': [],
            'watchlist': ['MSFT'], 'day_start_equity': 50.0, 'day': '2026-12-03',
            'peak_equity': 50.0, 'locked': False, 'processed_candles': {},
            'last_scan': [], 'last_scan_date': None,
        }
        self.assertTrue(PaperBroker(initial).buy('MSFT', 10.0, 0.10))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'dashboard-state.json'
            RevisionedJsonStore(path).compare_and_swap(None, initial)
            context = multiprocessing.get_context('spawn')
            writer_results = context.Queue()
            writer = context.Process(target=_dashboard_crash_writer_before_directory_sync,
                args=(str(path), self.ohlc, dict(self.buy, signal='SELL'), writer_results))
            writer.start()
            writer.join(15)
            self.assertFalse(writer.is_alive(), 'crash-boundary writer did not exit')
            self.assertEqual(writer.exitcode, 24)
            reader_results = context.Queue()
            reader = context.Process(target=_dashboard_restart_reader,
                args=(str(path), self.ohlc, reader_results))
            reader.start()
            reader.join(15)
            self.assertFalse(reader.is_alive(), 'fresh recovery process did not exit')
            self.assertEqual(reader.exitcode, 0)
            recovered = reader_results.get(timeout=3)
            self.assertEqual(recovered['reader'], 'reloaded')
            self.assertEqual(recovered['action'], 'skip_duplicate')
            self.assertEqual(recovered['trade_count'], 1)
            self.assertNotIn('MSFT', recovered['positions'])
            self.assertTrue(recovered['unchanged'])
            self.assertEqual(recovered['revision'], 2)

    def test_directory_fsync_unknown_outcome_rolls_back_memory_and_reloads_commit(self):
        import os
        from copy import deepcopy
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from research.dashboard_scan_commit import capture_dashboard_scan_state, commit_dashboard_scan
        from research.revisioned_json_store import CommitOutcomeUnknown, RevisionedJsonStore
        from research.streamlit_state_adapter import REVISION_SESSION_KEY, load_session_state, save_session_state

        if os.name == "nt":
            self.skipTest("POSIX directory fsync contract")

        initial = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [], "last_scan_date": None,
        }
        seed = PaperBroker(initial)
        self.assertTrue(seed.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            initial_revision = store.compare_and_swap(None, initial)
            session = {}
            state = load_session_state(store, session, {})
            broker = PaperBroker(state)
            before_state = deepcopy(state)
            before_cash = broker.cash
            snapshot = capture_dashboard_scan_state(state, broker)
            process_dashboard_session(
                broker, state, "MSFT", "2026-12-03", self.ohlc,
                dict(self.buy, signal="SELL", reason="directory fsync uncertainty"),
            )
            real_fsync = os.fsync
            calls = []

            def fail_parent_directory_sync(fd):
                calls.append(fd)
                if len(calls) == 1:
                    return real_fsync(fd)
                raise OSError("synthetic parent directory fsync failure")

            with patch("research.revisioned_json_store.os.fsync", side_effect=fail_parent_directory_sync):
                with self.assertRaises(CommitOutcomeUnknown):
                    commit_dashboard_scan(
                        state, broker, [{"Ticker": "MSFT", "Action": "Paper sell"}],
                        ["MSFT"], "directory-sync scan",
                        lambda committed: save_session_state(store, session, committed),
                        before_snapshot=snapshot,
                    )

            # Dashboard rolls memory back even though atomic replacement already happened.
            self.assertEqual(state, before_state)
            self.assertAlmostEqual(broker.cash, before_cash)
            self.assertIn("MSFT", broker.positions)
            self.assertEqual(session[REVISION_SESSION_KEY], initial_revision)

            # A fresh run reconciles from disk; the trade is present exactly once.
            recovered_session = {}
            recovered = load_session_state(store, recovered_session, {})
            recovered_broker = PaperBroker(recovered)
            self.assertEqual(recovered_session[REVISION_SESSION_KEY], initial_revision + 1)
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertNotIn("MSFT", recovered_broker.positions)
            duplicate = process_dashboard_session(
                recovered_broker, recovered, "MSFT", "2026-12-03", self.ohlc, None
            )
            self.assertEqual(duplicate["action"], "skip_duplicate")
            self.assertEqual(len(recovered["trades"]), 1)

    def test_uncertain_commit_ack_failure_recovers_durable_scan_without_duplicate_trade(self):
        from copy import deepcopy
        import tempfile
        from pathlib import Path
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, commit_dashboard_scan,
        )
        from research.revisioned_json_store import RevisionedJsonStore
        from research.streamlit_state_adapter import (
            REVISION_SESSION_KEY, SessionRevisionAcknowledgementUnknown,
            load_session_state, save_session_state,
        )

        class LostAcknowledgementSession(dict):
            fail_revision_ack = False

            def __setitem__(self, key, value):
                if key == REVISION_SESSION_KEY and self.fail_revision_ack:
                    self.fail_revision_ack = False
                    raise OSError("synthetic lost persistence acknowledgement")
                super().__setitem__(key, value)

        initial = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [],
            "last_scan_date": "previous scan",
        }
        seed_broker = PaperBroker(initial)
        self.assertTrue(seed_broker.buy("MSFT", 10.0, 0.10))

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            revision = store.compare_and_swap(None, initial)
            session = LostAcknowledgementSession()
            state = load_session_state(store, session, {})
            broker = PaperBroker(state)
            before_state = deepcopy(state)
            before_cash = broker.cash
            snapshot = capture_dashboard_scan_state(state, broker)

            process_dashboard_session(
                broker, state, "MSFT", "2026-12-03", self.ohlc,
                dict(self.buy, signal="SELL", reason="uncertain commit test"),
            )
            self.assertNotIn("MSFT", broker.positions)
            session.fail_revision_ack = True

            with self.assertRaisesRegex(
                SessionRevisionAcknowledgementUnknown, "was committed"
            ):
                commit_dashboard_scan(
                    state, broker,
                    [{"Ticker": "MSFT", "Action": "Paper sell"}],
                    ["MSFT"], "new scan",
                    lambda committed: save_session_state(store, session, committed),
                    before_snapshot=snapshot,
                )

            # The durable CAS succeeded before the session revision acknowledgement
            # failed. The in-memory transaction must roll back, but disk may be ahead.
            self.assertEqual(state, before_state)
            self.assertAlmostEqual(broker.cash, before_cash)
            self.assertIn("MSFT", broker.positions)
            durable, durable_revision = store.read()
            self.assertEqual(durable_revision, revision + 1)
            self.assertNotIn("MSFT", durable["positions"])
            self.assertEqual(len(durable["trades"]), 1)
            self.assertIn("MSFT|2026-12-03", durable["processed_candles"])

            # A fresh dashboard rerun reloads the committed revision and marker;
            # it must not repeat the sell or append a second trade.
            recovered_session = {}
            recovered = load_session_state(store, recovered_session, {})
            recovered_broker = PaperBroker(recovered)
            committed_snapshot = deepcopy(recovered)
            duplicate = process_dashboard_session(
                recovered_broker, recovered, "MSFT", "2026-12-03",
                self.ohlc, None,
            )
            self.assertEqual(duplicate["action"], "skip_duplicate")
            self.assertEqual(recovered, committed_snapshot)
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertNotIn("MSFT", recovered_broker.positions)
            self.assertEqual(recovered_session[REVISION_SESSION_KEY], durable_revision)


    def test_later_ticker_failure_can_restore_prior_ticker_changes_to_scan_snapshot(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import (
            capture_dashboard_scan_state, rollback_dashboard_scan,
        )

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "scan"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before_state = deepcopy(state)
        before_cash = broker.cash
        snapshot = capture_dashboard_scan_state(state, broker)

        # First ticker succeeds and mutates the shared account.
        sold = process_dashboard_session(
            broker, state, "MSFT", "2026-12-03", self.ohlc,
            dict(self.buy, signal="SELL", reason="first ticker exit"),
        )
        self.assertEqual(sold["signal"], "SELL")
        self.assertNotIn("MSFT", broker.positions)
        self.assertEqual(len(state["trades"]), 1)

        # A later ticker fails validation before it can make its own mutation.
        with self.assertRaisesRegex(ValueError, "stop_pct"):
            process_dashboard_session(
                broker, state, "AAPL", "2026-12-03", self.ohlc,
                dict(self.buy, stop_pct=float("nan")),
            )

        # The dashboard's scan-level abort restores even the earlier success.
        rollback_dashboard_scan(state, broker, snapshot)
        self.assertEqual(state, before_state)
        self.assertAlmostEqual(broker.cash, before_cash)
        self.assertIn("MSFT", broker.positions)
        self.assertEqual(state["trades"], before_state["trades"])
        self.assertEqual(state["processed_candles"], before_state["processed_candles"])
        self.assertIs(broker.positions, state["positions"])


    def test_keyboard_interrupt_after_real_buy_rolls_back_trade_and_candle_marker(self):
        from copy import deepcopy
        from unittest.mock import patch
        from research import dashboard_execution

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {},
        }
        broker = PaperBroker(state)
        before = deepcopy(state)
        before_cash = broker.cash

        with patch.object(
            dashboard_execution, "mark_candle_processed",
            side_effect=KeyboardInterrupt("synthetic interruption before candle marker"),
        ):
            with self.assertRaisesRegex(KeyboardInterrupt, "synthetic interruption"):
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-03", self.ohlc, self.buy
                )

        self.assertEqual(state, before)
        self.assertEqual(broker.cash, before_cash)
        self.assertEqual(broker.positions, state["positions"])
        self.assertIs(broker.positions, state["positions"])
        self.assertNotIn("MSFT|2026-12-03", state["processed_candles"])
        self.assertEqual(state["trades"], [])

    def test_scan_guard_rolls_back_earlier_ticker_when_later_step_is_interrupted(self):
        from copy import deepcopy
        from research.dashboard_scan_commit import capture_dashboard_scan_state, dashboard_scan_guard

        state = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": ["MSFT", "AAPL"], "day_start_equity": 50.0,
            "day": "2026-12-03", "peak_equity": 50.0, "locked": False,
            "processed_candles": {}, "last_scan": [{"old": "scan"}],
            "last_scan_date": "previous scan",
        }
        broker = PaperBroker(state)
        self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
        before = deepcopy(state)
        snapshot = capture_dashboard_scan_state(state, broker)

        with self.assertRaisesRegex(KeyboardInterrupt, "scan interrupted"):
            with dashboard_scan_guard(state, broker, snapshot):
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-03", self.ohlc,
                    dict(self.buy, signal="SELL", reason="first ticker exit"),
                )
                self.assertNotIn("MSFT", broker.positions)
                raise KeyboardInterrupt("scan interrupted before next ticker completed")

        self.assertEqual(state, before)
        self.assertIn("MSFT", broker.positions)
        self.assertEqual(broker.cash, state["cash"])
        self.assertIs(broker.positions, state["positions"])



if __name__=="__main__": unittest.main(verbosity=2)
