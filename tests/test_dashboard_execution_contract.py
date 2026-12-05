"""Static contract: the Streamlit dashboard must delegate trade execution to one service."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DashboardExecutionContractTests(unittest.TestCase):
    def test_dashboard_routes_ticker_execution_through_shared_service(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(source, filename="app.py")
        calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    calls.append(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    calls.append(node.func.attr)
        self.assertIn("process_dashboard_session", calls)
        self.assertIn("commit_dashboard_scan", calls)
        self.assertIn("dashboard_scan_guard", calls)
        # No UI callback may bypass the shared service and mutate a broker directly.
        for forbidden in ("buy", "sell", "update_trailing_stop"):
            self.assertNotIn(forbidden, calls)

    def test_dashboard_handles_revision_conflict_and_uncertain_commit(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("ConcurrentStateUpdate", source)
        self.assertIn("CommitOutcomeUnknown", source)
        self.assertIn("SessionRevisionAcknowledgementUnknown", source)
        self.assertIn("Do NOT repeat the scan", source)
        self.assertIn("Refresh the dashboard", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
