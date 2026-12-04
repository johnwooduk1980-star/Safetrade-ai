"""Synthetic, data-free regressions for the V48 calendar comparison ledger."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import scripts.run_v48_calendar_performance_comparison as v48


class V48LedgerTests(unittest.TestCase):
    def setUp(self):
        self.index = pd.bdate_range("2025-01-01", periods=310, tz="UTC")
        self.frame = pd.DataFrame(
            {"Open": [100.0] * len(self.index), "Close": [100.0] * len(self.index)},
            index=self.index,
        )
        self.enter = pd.Series(False, index=self.index)
        self.exit = pd.Series(False, index=self.index)

    def run_case(self, ticker="MSFT", fee=0.0025):
        with patch.object(v48, "signals", return_value=(self.enter, self.exit)):
            return v48.run_single(
                self.frame, ticker, self.index[260], self.index[290], fee
            )

    def test_prior_completed_close_signal_is_applied_at_next_open(self):
        self.enter.loc[self.index[260]] = True
        self.exit.loc[self.index[263]] = True
        result = self.run_case(ticker="VUSA.L")
        # Entry and exit are executed on subsequent sessions, not at signal close.
        self.assertEqual(result["rebalance_events"], 2)
        self.assertTrue(result["final_units_zero"])

    def test_usd_fx_fee_is_charged_on_entry_and_final_liquidation(self):
        self.enter.loc[self.index[260]] = True
        result = self.run_case(ticker="MSFT")
        self.assertGreater(result["fx_cost_gbp"], 0)
        self.assertGreater(result["trading_cost_gbp"], 0)
        self.assertTrue(result["final_units_zero"])

    def test_gbp_asset_has_no_fx_conversion_fee(self):
        self.enter.loc[self.index[260]] = True
        result = self.run_case(ticker="VUSA.L")
        self.assertEqual(result["fx_cost_gbp"], 0.0)
        self.assertGreater(result["trading_cost_gbp"], 0)

    def test_flat_no_signal_case_preserves_starting_cash(self):
        result = self.run_case(ticker="VUSA.L")
        self.assertEqual(result["final_cash_gbp"], v48.INITIAL)
        self.assertEqual(result["rebalance_events"], 0)
        self.assertTrue(result["final_units_zero"])

    def test_invalid_or_nonpositive_open_price_is_rejected(self):
        self.frame.iloc[275, self.frame.columns.get_loc("Open")] = 0.0
        with patch.object(v48, "signals", return_value=(self.enter, self.exit)):
            with self.assertRaisesRegex(ValueError, "Invalid equity/price"):
                v48.run_single(
                    self.frame, "VUSA.L", self.index[260], self.index[290], 0.0025
                )


    def test_final_liquidation_is_counted_as_a_trade_event(self):
        self.enter.loc[self.index[260]] = True
        result = self.run_case(ticker="VUSA.L")
        # One entry plus one final liquidation, despite no strategy exit.
        self.assertEqual(result["rebalance_events"], 2)
        self.assertTrue(result["final_units_zero"])
        self.assertGreater(result["trading_cost_gbp"], 0)


    def test_daily_fx_alignment_allows_weekend_gap_within_four_days(self):
        asset_dates = pd.DatetimeIndex(["2026-12-07", "2026-12-08"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        aligned, meta = v48.align_daily_fx_with_age_limit(asset_dates, fx, max_age_days=4)
        self.assertEqual(aligned["Open"].tolist(), [1.25, 1.25])
        self.assertEqual(meta["max_forward_fill_calendar_days"], 4)

    def test_daily_fx_alignment_rejects_rate_older_than_four_days(self):
        asset_dates = pd.DatetimeIndex(["2026-12-10"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        with self.assertRaisesRegex(ValueError, "maximum forward-fill age"):
            v48.align_daily_fx_with_age_limit(asset_dates, fx, max_age_days=4)

    def test_daily_fx_alignment_reports_fractional_staleness_without_truncation(self):
        asset_dates = pd.DatetimeIndex(["2026-12-07 00:00:00"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04 12:00:00"]),
        )
        _, meta = v48.align_daily_fx_with_age_limit(
            asset_dates, fx, max_age_days=3
        )
        self.assertEqual(meta["max_forward_fill_calendar_days"], 2.5)

    def test_daily_fx_alignment_rejects_invalid_forward_fill_age_limits(self):
        asset_dates = pd.DatetimeIndex(["2026-12-07"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        for invalid_age in (-1, float("nan"), float("inf"), True, False, "not-days"):
            with self.subTest(max_age_days=invalid_age):
                with self.assertRaisesRegex(ValueError, "finite non-negative"):
                    v48.align_daily_fx_with_age_limit(
                        asset_dates, fx, max_age_days=invalid_age
                    )

    def test_daily_fx_alignment_allows_exact_zero_age_match(self):
        asset_dates = pd.DatetimeIndex(["2026-12-04"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        aligned, meta = v48.align_daily_fx_with_age_limit(
            asset_dates, fx, max_age_days=0
        )
        self.assertEqual(aligned.iloc[0].tolist(), [1.25, 1.26])
        self.assertEqual(meta["max_forward_fill_calendar_days"], 0)

    def test_daily_fx_alignment_rejects_missing_prior_fx_history(self):
        asset_dates = pd.DatetimeIndex(["2026-12-03"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        with self.assertRaisesRegex(ValueError, "cannot cover asset dates"):
            v48.align_daily_fx_with_age_limit(asset_dates, fx, max_age_days=4)

    def test_daily_fx_alignment_keeps_exact_date_rates(self):
        asset_dates = pd.DatetimeIndex(["2026-12-04"])
        fx = pd.DataFrame(
            {"Open": [1.25], "Close": [1.26]},
            index=pd.DatetimeIndex(["2026-12-04"]),
        )
        aligned, meta = v48.align_daily_fx_with_age_limit(asset_dates, fx, max_age_days=4)
        self.assertEqual(aligned.iloc[0].tolist(), [1.25, 1.26])
        self.assertEqual(meta["exact_date_gaps"], 0)
        self.assertEqual(meta["max_forward_fill_calendar_days"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
