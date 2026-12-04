"""Static integration guards for the Streamlit paper dashboard."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"


class DashboardRevisionIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = APP_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_dashboard_loads_through_session_revision_adapter(self):
        self.assertIn("load_session_state", self.source)
        self.assertNotIn("state = load_state()", self.source)

    def test_all_dashboard_write_paths_use_guarded_save(self):
        # Settings paths persist directly; the scan path delegates through the
        # shared commit boundary using a snapshot captured before ticker execution.
        self.assertEqual(self.source.count("persist_state(state)"), 2)
        self.assertIn("commit_dashboard_scan(", self.source)
        self.assertIn("persist_state,", self.source)
        self.assertIn("before_snapshot=scan_snapshot", self.source)
        self.assertNotIn("save_state(state)", self.source)

    def test_conflict_handler_stops_after_rejecting_stale_update(self):
        self.assertIn("except ConcurrentStateUpdate:", self.source)
        self.assertIn("This update was NOT saved", self.source)
        self.assertIn("st.stop()", self.source)

    def test_dashboard_uses_shared_next_open_execution_path(self):
        self.assertIn("process_dashboard_session", self.source)
        self.assertIn("latest_session_ohlc_in_gbp", self.source)
        self.assertIn("prior_prices = prices.iloc[:-1]", self.source)
        self.assertIn("signal = make_signal(prior_prices)", self.source)
        self.assertNotIn("broker.update_trailing_stop(", self.source)
        self.assertNotIn("broker.sell(", self.source)
        self.assertNotIn("broker.buy(", self.source)

    def test_dashboard_remains_paper_only(self):
        self.assertIn("PAPER MODE ONLY", self.source)
        self.assertNotIn("Trading212", self.source)
        self.assertNotIn("place_order", self.source)


if __name__ == "__main__":
    unittest.main()
