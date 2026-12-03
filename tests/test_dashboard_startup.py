"""Smoke-test the actual Streamlit dashboard without pressing trading controls."""
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


class DashboardStartupTests(unittest.TestCase):
    def test_dashboard_renders_in_paper_mode_without_exceptions(self):
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=45)
        self.assertEqual(len(app.exception), 0, [str(item) for item in app.exception])
        rendered = "\n".join(item.value for item in app.warning)
        self.assertIn("PAPER MODE ONLY", rendered)
        self.assertTrue(any("SAFETRADE AI" in item.value for item in app.title))


if __name__ == "__main__":
    unittest.main()
