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


if __name__ == "__main__":
    unittest.main()
