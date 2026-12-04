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


if __name__ == "__main__":
    unittest.main(verbosity=2)
