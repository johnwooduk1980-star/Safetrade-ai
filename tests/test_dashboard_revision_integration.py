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

    def test_all_three_dashboard_write_paths_use_guarded_save(self):
        self.assertEqual(self.source.count("persist_state(state)"), 3)
        self.assertNotIn("save_state(state)", self.source)

    def test_conflict_handler_stops_after_rejecting_stale_update(self):
        self.assertIn("except ConcurrentStateUpdate:", self.source)
        self.assertIn("This update was NOT saved", self.source)
        self.assertIn("st.stop()", self.source)

    def test_dashboard_remains_paper_only(self):
        self.assertIn("PAPER MODE ONLY", self.source)
        # The dashboard may expose the separately isolated, read-only DEMO
        # diagnostics panel. It must never wire broker order placement into
        # the paper execution engine.
        self.assertIn("PaperBroker", self.source)
        self.assertIn("collect_demo_diagnostics", self.source)
        self.assertNotIn("place_order", self.source)
        self.assertNotIn("submit_order", self.source)
        self.assertNotIn("cancel_order", self.source)
        self.assertNotIn("modify_order", self.source)


if __name__ == "__main__":
    unittest.main()
