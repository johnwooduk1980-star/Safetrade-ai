from __future__ import annotations

import unittest

import pandas as pd

import bot


class WilderIndicatorTests(unittest.TestCase):
    def test_rma_uses_sma_seed_then_wilder_recurrence(self):
        values = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        actual = bot._wilder_rma(values, 3)
        self.assertTrue(pd.isna(actual.iloc[0]))
        self.assertTrue(pd.isna(actual.iloc[1]))
        self.assertAlmostEqual(actual.iloc[2], 2.0)
        self.assertAlmostEqual(actual.iloc[3], 8.0 / 3.0)
        self.assertAlmostEqual(actual.iloc[4], 31.0 / 9.0)

    def test_rma_rejects_invalid_period(self):
        with self.assertRaises(ValueError):
            bot._wilder_rma(pd.Series([1.0, 2.0]), 0)

    def test_flat_market_rsi_is_defined_as_50_and_atr_is_finite(self):
        close = pd.Series([100.0] * 80)
        frame = pd.DataFrame({
            "Open": close,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": 1000,
        })
        result = bot.indicators(frame)
        self.assertFalse(result.empty)
        self.assertTrue((result["rsi"] == 50.0).all())
        self.assertTrue(result["atr"].notna().all())
        self.assertTrue((result["atr"] == 2.0).all())

    def test_monotonic_rise_rsi_is_100_not_nan(self):
        close = pd.Series([100.0 + i for i in range(100)])
        frame = pd.DataFrame({
            "Open": close,
            "High": close + 1.0,
            "Low": close - 1.0,
            "Close": close,
            "Volume": 1000,
        })
        result = bot.indicators(frame)
        self.assertFalse(result.empty)
        self.assertTrue((result["rsi"] == 100.0).all())
        self.assertTrue(result[["atr", "atr_pct", "adx"]].notna().all().all())

    def test_indicator_output_contains_no_infinite_values(self):
        close = pd.Series([100.0 + (i % 7) * 0.4 + i * 0.05 for i in range(120)])
        frame = pd.DataFrame({
            "Open": close - 0.1,
            "High": close + 0.8,
            "Low": close - 0.8,
            "Close": close,
            "Volume": 1000,
        })
        result = bot.indicators(frame)
        numeric = result.select_dtypes(include="number")
        self.assertTrue(numeric.notna().all().all())
        self.assertTrue((numeric.abs() < float("inf")).all().all())


if __name__ == "__main__":
    unittest.main()
