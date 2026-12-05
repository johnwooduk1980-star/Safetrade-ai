"""Uncertain dashboard scan commit recovery; isolated temporary state only."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bot import PaperBroker  # noqa: E402
from research.dashboard_scan_commit import (  # noqa: E402
    capture_dashboard_scan_state,
    commit_dashboard_scan,
)
from research.revisioned_json_store import (  # noqa: E402
    CommitOutcomeUnknown,
    RevisionedJsonStore,
)
from research.streamlit_state_adapter import (  # noqa: E402
    REVISION_SESSION_KEY,
    load_session_state,
    save_session_state,
)


class DashboardUncertainCommitTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "POSIX parent-directory fsync contract")
    def test_uncertain_scan_commit_rolls_back_memory_but_reload_sees_committed_candle(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "isolated-paper-state.json")
            defaults = {
                "starting_cash": 50.0,
                "cash": 50.0,
                "positions": {},
                "trades": [],
                "processed_candles": {},
                "last_scan": [],
                "last_scan_date": "Not scanned yet",
                "watchlist": ["MSFT"],
            }
            session = {}
            state = load_session_state(store, session, defaults)
            broker = PaperBroker(state)
            before = capture_dashboard_scan_state(state, broker)

            # Model a completed in-memory ticker execution before the scan commit.
            state["cash"] = 40.0
            broker.cash = 40.0
            state["positions"]["MSFT"] = {
                "quantity": 1.0, "entry": 10.0, "cost": 10.0,
                "stop": 9.0, "high_water": 10.0,
            }
            state["processed_candles"]["MSFT|2026-12-04"] = True

            real_fsync = os.fsync
            calls = []

            def fail_parent_directory_fsync(fd):
                calls.append(fd)
                if len(calls) == 1:
                    return real_fsync(fd)  # temporary file contents are synced
                raise OSError("synthetic post-replace directory sync failure")

            with patch(
                "research.revisioned_json_store.os.fsync",
                side_effect=fail_parent_directory_fsync,
            ):
                with self.assertRaises(CommitOutcomeUnknown):
                    commit_dashboard_scan(
                        state, broker,
                        [{"Ticker": "MSFT", "Action": "Paper buy opened"}],
                        ["MSFT"], "04 Dec 2026, 16:30",
                        lambda snapshot: save_session_state(store, session, snapshot),
                        before_snapshot=before,
                    )

            # UI memory is rolled back and the session revision is not advanced.
            self.assertEqual(state, defaults)
            self.assertEqual(broker.cash, 50.0)
            self.assertEqual(broker.positions, {})
            self.assertIsNone(session[REVISION_SESSION_KEY])

            # Disk may already contain the whole scan. A fresh session must reload
            # it and see the processed-candle marker, preventing a replay.
            recovered_session = {}
            recovered = load_session_state(store, recovered_session, defaults)
            self.assertEqual(recovered_session[REVISION_SESSION_KEY], 1)
            self.assertEqual(recovered["cash"], 40.0)
            self.assertIn("MSFT", recovered["positions"])
            self.assertTrue(recovered["processed_candles"]["MSFT|2026-12-04"])
            self.assertEqual(len(recovered["last_scan"]), 1)
            self.assertEqual(len(recovered["trades"]), 0)


    def _assert_exit_survives_uncertain_commit_without_replay(
        self, *, prior_signal, ohlc, expected_reason, expected_fill
    ):
        from bot import PaperBroker
        from research.dashboard_execution import process_dashboard_session

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "isolated-paper-state.json")
            defaults = {
                "starting_cash": 50.0,
                "cash": 50.0,
                "positions": {},
                "trades": [],
                "processed_candles": {},
                "last_scan": [],
                "last_scan_date": "Not scanned yet",
                "watchlist": ["MSFT"],
                "day_start_equity": 50.0,
                "day": "2026-12-03",
                "peak_equity": 50.0,
                "locked": False,
            }

            # Create and persist a real synthetic PaperBroker holding.
            initial_session = {}
            initial_state = load_session_state(store, initial_session, defaults)
            initial_broker = PaperBroker(initial_state)
            with patch("bot.load_prices", return_value=__import__("pandas").DataFrame({"Close": [10.0]})), patch(
                "bot.price_in_gbp", return_value=10.0
            ):
                self.assertTrue(initial_broker.buy("MSFT", 10.0, 0.10))
            save_session_state(store, initial_session, initial_state)
            self.assertEqual(initial_session[REVISION_SESSION_KEY], 1)

            # A new browser/process loads the holding and runs the real shared
            # dashboard execution path for the next completed session.
            active_session = {}
            state = load_session_state(store, active_session, defaults)
            broker = PaperBroker(state)
            self.assertIn("MSFT", broker.positions)
            before = capture_dashboard_scan_state(state, broker)
            result = process_dashboard_session(
                broker, state, "MSFT", "2026-12-04", ohlc, prior_signal
            )
            self.assertIn("Paper sell", result["action"])
            self.assertNotIn("MSFT", broker.positions)
            self.assertEqual(len(state["trades"]), 1)
            self.assertAlmostEqual(state["trades"][0]["exit"], expected_fill, places=8)
            self.assertEqual(state["trades"][0]["reason"], expected_reason)

            # The atomic replace succeeds, but parent-directory fsync fails.
            # The current process rolls memory back and must not retry blindly.
            real_fsync = os.fsync
            calls = []

            def fail_after_replace(fd):
                calls.append(fd)
                if len(calls) == 1:
                    return real_fsync(fd)
                raise OSError("synthetic post-replace directory sync failure")

            with patch(
                "research.revisioned_json_store.os.fsync",
                side_effect=fail_after_replace,
            ):
                with self.assertRaises(CommitOutcomeUnknown):
                    commit_dashboard_scan(
                        state,
                        broker,
                        [{"Ticker": "MSFT", "Action": "Paper sell"}],
                        ["MSFT"],
                        "04 Dec 2026, 16:30",
                        lambda snapshot: save_session_state(store, active_session, snapshot),
                        before_snapshot=before,
                    )

            self.assertEqual(state, before["state"])
            self.assertIn("MSFT", state["positions"])
            self.assertEqual(len(state["trades"]), 0)
            self.assertEqual(active_session[REVISION_SESSION_KEY], 1)

            # A fresh process reads the committed exit and its idempotency marker.
            recovered_session = {}
            recovered = load_session_state(store, recovered_session, defaults)
            recovered_broker = PaperBroker(recovered)
            self.assertEqual(recovered_session[REVISION_SESSION_KEY], 2)
            self.assertNotIn("MSFT", recovered["positions"])
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertAlmostEqual(recovered["trades"][0]["exit"], expected_fill, places=8)
            self.assertEqual(recovered["trades"][0]["reason"], expected_reason)
            self.assertTrue(recovered["processed_candles"]["MSFT|2026-12-04"])
            cash_after_commit = recovered_broker.cash

            # Replaying the exact same candle after restart is a no-op.
            replay = process_dashboard_session(
                recovered_broker,
                recovered,
                "MSFT",
                "2026-12-04",
                {"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0},
                None,
            )
            self.assertEqual(replay["action"], "skip_duplicate")
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertEqual(recovered_broker.cash, cash_after_commit)
            self.assertEqual(recovered["cash"], cash_after_commit)
            self.assertNotIn("MSFT", recovered["positions"])

    @unittest.skipIf(os.name == "nt", "POSIX parent-directory fsync contract")
    def test_stop_loss_exit_survives_uncertain_commit_and_restart_without_replay(self):
        self._assert_exit_survives_uncertain_commit_without_replay(
            prior_signal={"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02},
            ohlc={"open": 10.0, "high": 10.5, "low": 8.9, "close": 9.5},
            expected_reason="intraday_stop",
            expected_fill=9.0,
        )

    @unittest.skipIf(os.name == "nt", "POSIX parent-directory fsync contract")
    def test_next_open_strategy_exit_survives_uncertain_commit_and_restart_without_replay(self):
        self._assert_exit_survives_uncertain_commit_without_replay(
            prior_signal={"signal": "SELL", "stop_pct": 0.10, "atr_pct": 0.02},
            ohlc={"open": 8.5, "high": 8.8, "low": 8.0, "close": 8.3},
            expected_reason="prior_close_strategy_exit",
            expected_fill=8.5,
        )



    def test_concurrent_dashboard_scans_allow_only_one_same_revision_commit(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        import pandas as pd
        from bot import PaperBroker
        from research.dashboard_execution import process_dashboard_session
        from research.revisioned_json_store import ConcurrentStateUpdate

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "isolated-paper-state.json")
            defaults = {
                "starting_cash": 50.0, "cash": 50.0, "positions": {},
                "trades": [], "processed_candles": {}, "last_scan": [],
                "last_scan_date": "Not scanned yet", "watchlist": ["MSFT"],
                "day_start_equity": 50.0, "day": "2026-12-03",
                "peak_equity": 50.0, "locked": False,
            }
            seed_session = {}
            seed_state = load_session_state(store, seed_session, defaults)
            save_session_state(store, seed_session, seed_state)

            ready = Barrier(2)
            signal = {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02}
            ohlc = {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2}

            def scan_once():
                session = {}
                state = load_session_state(store, session, defaults)
                broker = PaperBroker(state)
                before = capture_dashboard_scan_state(state, broker)
                ready.wait(timeout=10)
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-04", ohlc, signal
                )
                try:
                    commit_dashboard_scan(
                        state, broker,
                        [{"Ticker": "MSFT", "Action": "Paper buy opened"}],
                        ["MSFT"], "04 Dec 2026, 16:30",
                        lambda snapshot: save_session_state(store, session, snapshot),
                        before_snapshot=before,
                    )
                    return "committed", state, broker
                except ConcurrentStateUpdate:
                    # The stale session must restore its own speculative buy.
                    self.assertEqual(state, before["state"])
                    self.assertEqual(broker.cash, before["cash"])
                    self.assertEqual(broker.positions, before["positions"])
                    self.assertIs(broker.positions, state["positions"])
                    return "conflict", state, broker

            with patch("bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})), patch(
                "bot.price_in_gbp", return_value=10.0
            ):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    outcomes = list(pool.map(lambda _: scan_once(), range(2)))

            self.assertEqual(sorted(item[0] for item in outcomes), ["committed", "conflict"])
            recovered_session = {}
            recovered = load_session_state(store, recovered_session, defaults)
            recovered_broker = PaperBroker(recovered)
            self.assertEqual(recovered_session[REVISION_SESSION_KEY], 2)
            self.assertEqual(list(recovered["positions"]), ["MSFT"])
            self.assertTrue(recovered["processed_candles"]["MSFT|2026-12-04"])
            self.assertAlmostEqual(recovered_broker.cash, recovered["cash"], places=12)
            self.assertEqual(len(recovered["trades"]), 0)



    def test_stop_and_next_open_exits_are_idempotent_after_normal_restart_on_all_platforms(self):
        import pandas as pd
        from bot import PaperBroker
        from research.dashboard_execution import process_dashboard_session

        scenarios = (
            (
                {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02},
                {"open": 10.0, "high": 10.5, "low": 8.9, "close": 9.5},
                "intraday_stop", 9.0,
            ),
            (
                {"signal": "SELL", "stop_pct": 0.10, "atr_pct": 0.02},
                {"open": 8.5, "high": 8.8, "low": 8.0, "close": 8.3},
                "prior_close_strategy_exit", 8.5,
            ),
        )
        defaults = {
            "starting_cash": 50.0, "cash": 50.0, "positions": {},
            "trades": [], "processed_candles": {}, "last_scan": [],
            "last_scan_date": "Not scanned yet", "watchlist": ["MSFT"],
            "day_start_equity": 50.0, "day": "2026-12-03",
            "peak_equity": 50.0, "locked": False,
        }

        for prior_signal, ohlc, expected_reason, expected_fill in scenarios:
            with self.subTest(expected_reason=expected_reason), tempfile.TemporaryDirectory() as directory:
                store = RevisionedJsonStore(Path(directory) / "isolated-paper-state.json")
                first_session = {}
                first_state = load_session_state(store, first_session, defaults)
                first_broker = PaperBroker(first_state)
                with patch("bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})), patch(
                    "bot.price_in_gbp", return_value=10.0
                ):
                    self.assertTrue(first_broker.buy("MSFT", 10.0, 0.10))
                save_session_state(store, first_session, first_state)

                active_session = {}
                state = load_session_state(store, active_session, defaults)
                broker = PaperBroker(state)
                snapshot = capture_dashboard_scan_state(state, broker)
                process_dashboard_session(
                    broker, state, "MSFT", "2026-12-04", ohlc, prior_signal
                )
                commit_dashboard_scan(
                    state, broker, [{"Ticker": "MSFT", "Action": "Paper sell"}],
                    ["MSFT"], "04 Dec 2026, 16:30",
                    lambda value: save_session_state(store, active_session, value),
                    before_snapshot=snapshot,
                )

                restarted_session = {}
                restarted = load_session_state(store, restarted_session, defaults)
                restarted_broker = PaperBroker(restarted)
                self.assertEqual(restarted_session[REVISION_SESSION_KEY], 2)
                self.assertNotIn("MSFT", restarted["positions"])
                self.assertEqual(len(restarted["trades"]), 1)
                self.assertEqual(restarted["trades"][0]["reason"], expected_reason)
                self.assertAlmostEqual(restarted["trades"][0]["exit"], expected_fill, places=8)
                cash_after_exit = restarted_broker.cash

                replay = process_dashboard_session(
                    restarted_broker, restarted, "MSFT", "2026-12-04",
                    {"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0}, None,
                )
                self.assertEqual(replay["action"], "skip_duplicate")
                self.assertEqual(len(restarted["trades"]), 1)
                self.assertEqual(restarted_broker.cash, cash_after_exit)
                self.assertTrue(restarted["processed_candles"]["MSFT|2026-12-04"])



if __name__ == "__main__":
    unittest.main()
