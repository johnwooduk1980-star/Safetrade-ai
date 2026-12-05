"""Validate the emitted V47 native-calendar and FX diagnostic artifact."""
import json
import unittest
from pathlib import Path

REPORT = Path("test-results/v47-calendar-fx-audit.json")
ASSETS = {"VUSA.L", "VWRL.L", "MSFT", "AAPL", "SGLN.L", "IGLT.L", "SPY", "QQQ", "GLD", "TLT"}
USD = {"MSFT", "AAPL", "SPY", "QQQ", "GLD", "TLT"}


class V47AuditOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not REPORT.exists():
            raise FileNotFoundError(f"V47 audit output missing: {REPORT}")
        cls.report = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_all_requested_native_asset_calendars_are_present(self):
        self.assertEqual(set(self.report["asset_row_counts"]), ASSETS)
        self.assertEqual(set(self.report["source_row_counts"]), ASSETS)
        self.assertGreater(self.report["union_calendar_rows"], 0)
        self.assertGreater(self.report["common_intersection_rows"], 0)
        self.assertLessEqual(self.report["common_intersection_rows"], self.report["union_calendar_rows"])

    def test_common_calendar_removal_counts_reconcile_for_every_asset(self):
        rows = {row["ticker"]: row for row in self.report["common_calendar_asset_detail"]}
        self.assertEqual(set(rows), ASSETS)
        for ticker, row in rows.items():
            with self.subTest(ticker=ticker):
                self.assertEqual(row["native_rows"], self.report["asset_row_counts"][ticker])
                self.assertEqual(
                    row["native_sessions_removed_by_intersection"],
                    row["native_rows"] - row["rows_on_common_calendar"],
                )
                self.assertGreaterEqual(row["native_sessions_removed_pct"], 0.0)
                self.assertLessEqual(row["native_sessions_removed_pct"], 100.0)

    def test_fx_gap_and_forward_fill_counts_are_explicit_and_bounded(self):
        rows = {row["ticker"]: row for row in self.report["usd_fx_alignment"]}
        self.assertEqual(set(rows), USD)
        for ticker, row in rows.items():
            with self.subTest(ticker=ticker):
                self.assertEqual(row["asset_rows"], self.report["asset_row_counts"][ticker])
                self.assertGreaterEqual(row["fx_missing_exact_date"], 0)
                self.assertLessEqual(row["fx_missing_exact_date"], row["asset_rows"])
                self.assertLessEqual(row["fx_available_after_ffill"], row["asset_rows"])
                self.assertEqual(row["ffill_substitutions"], row["fx_missing_exact_date"])

    def test_ohlc_exclusion_counts_do_not_exceed_source_rows(self):
        for ticker in ASSETS:
            with self.subTest(ticker=ticker):
                self.assertGreaterEqual(self.report["unusable_open_close_rows_excluded"][ticker], 0)
                self.assertLessEqual(
                    self.report["unusable_open_close_rows_excluded"][ticker],
                    self.report["source_row_counts"][ticker],
                )
                self.assertIn(ticker, self.report["ohlc_quality_detail"])

    def test_report_retains_method_and_limitations(self):
        self.assertIn("method", self.report)
        self.assertTrue(self.report["limitations"])
        self.assertIn("does not establish the P&L impact", " ".join(self.report["limitations"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
