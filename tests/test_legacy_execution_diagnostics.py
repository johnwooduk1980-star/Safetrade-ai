"""Read-only diagnostics for the legacy daily-bar simulator.

These tests deliberately assert the current observed behaviour so CI can preserve
reproduction evidence. They do NOT endorse that behaviour as correct execution.
No paper state, broker, or production settings are accessed.
"""
import sys
import unittest
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot


def frame(rows):
    idx = pd.date_range("2026-01-05", periods=len(rows), freq="B")
    data = pd.DataFrame(rows, index=idx)
    # Populate every field consumed by _simulate_backtest.
    for col, value in {
        "ema_fast": 110.0, "ema_slow": 100.0, "ema_trend": 90.0,
        "ema_trend_rising": True, "adx": 30.0, "rsi": 55.0,
        "atr": 10.0,
    }.items():
        if col not in data:
            data[col] = value
        else:
            data[col] = data[col].fillna(value)
    return data


class LegacyExecutionDiagnostics(unittest.TestCase):
    def setUp(self):
        self.original = dict(bot.CONFIG)
        bot.CONFIG.update({
            "risk_per_trade": 0.005,
            "max_position_fraction": 0.20,
            "cost_per_side": 0.0,
            "initial_atr_multiple": 1.0,
            "trailing_atr_multiple": 3.0,
            "min_adx": 20.0,
            "rsi_min": 45,
            "rsi_max": 68,
            "rsi_exit": 45,
        })

    def tearDown(self):
        bot.CONFIG.clear()
        bot.CONFIG.update(self.original)

    def test_entry_day_low_breaching_new_stop_exits_on_entry_day(self):
        # Day 0 close produces an entry signal. Day 1 opens at 100, trades
        # through the newly established 90 stop, and must exit at 90.
        # The weakened day-1 signal prevents a fresh day-2 entry.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 80., "Close": 100.,
             "ema_fast": 80.},
            {"Open": 110., "High": 111., "Low": 109., "Close": 110.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        self.assertEqual(len(trades), 1)
        self.assertLess(trades[0], 0.0)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + trades[0], places=6)

    def test_prior_close_exit_signal_executes_at_next_open_before_intraday_stop(self):
        # Day 1 close confirms a strategy exit. Day 2 opens at 105, then
        # trades below the old 90 stop. The known exit must fill at 105.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 80., "ema_slow": 100.},
            {"Open": 105., "High": 106., "Low": 80., "Close": 100.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        self.assertEqual(len(trades), 1)
        self.assertGreater(trades[0], 0.0)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + trades[0], places=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
