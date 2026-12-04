"""Deterministic daily-bar execution regression tests.

These tests exercise only the in-memory historical simulator. They do not access
paper account state, broker connections, live orders, or production settings.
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


    def test_prior_close_strategy_exit_charges_both_fees_at_next_open(self):
        # The previous close confirms the strategy exit. It executes at the
        # next open, with both entry and exit fees reflected in realised P&L.
        bot.CONFIG["cost_per_side"] = 0.001
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 80., "ema_slow": 100.},
            {"Open": 105., "High": 106., "Low": 99., "Close": 100.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.001)
        expected_pnl = quantity * 105.0 * (1 - 0.001) - quantity * 100.0 * (1 + 0.001)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_prior_close_exit_gaps_below_stop_fills_at_open(self):
        # The prior close has already confirmed a strategy exit. Even when
        # the next open gaps below the protective stop, the known strategy
        # exit is executed at that open rather than retrospectively at stop.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 80., "ema_slow": 100.},
            {"Open": 85., "High": 87., "Low": 80., "Close": 84.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.0)
        expected_pnl = quantity * 85.0 - quantity * 100.0
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_gap_through_stop_fills_at_session_open(self):
        # Entry at 100 establishes a 90 stop. The next session gaps to 85;
        # a stop-market order cannot be filled at the unavailable 90 price.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 85., "High": 87., "Low": 80., "Close": 84.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        self.assertEqual(len(trades), 1)
        self.assertLess(trades[0], 0.0)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + trades[0], places=6)

    def test_gap_stop_applies_entry_and_exit_fees(self):
        # Confirm both sides of the round-trip fee are included in realised P&L.
        bot.CONFIG["cost_per_side"] = 0.001
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 85., "High": 87., "Low": 80., "Close": 84.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.001)
        expected_pnl = quantity * 85.0 * (1 - 0.001) - quantity * 100.0 * (1 + 0.001)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)


    def test_open_position_is_liquidated_at_final_close_with_exit_fee(self):
        # End-of-sample liquidation uses the final completed close and charges
        # the exit fee; the realised trade P&L must reconcile to the equity curve.
        bot.CONFIG["cost_per_side"] = 0.001
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 121., "Low": 99., "Close": 120.},
            {"Open": 105., "High": 112., "Low": 104., "Close": 110.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.001)
        expected_pnl = quantity * 110.0 * (1 - 0.001) - quantity * 100.0 * (1 + 0.001)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_trailing_stop_ratchets_after_bar_and_applies_next_session(self):
        # Day 2 reaches 140 but its low remains above the old 90 stop.
        # The trailing stop ratchets to 110 after that bar, then triggers
        # on day 3 when the low reaches 105. No intraday high/low ordering
        # is assumed within the day-2 OHLC candle.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 95., "ema_slow": 90., "ema_trend": 80.},
            {"Open": 120., "High": 140., "Low": 95., "Close": 130.},
            {"Open": 115., "High": 120., "Low": 105., "Close": 110.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.0)
        expected_pnl = quantity * 110.0 - quantity * 100.0
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)


    def test_gap_below_ratcheted_trailing_stop_fills_at_open_without_reentry(self):
        # Day 2's high ratchets the stop from 90 to 110 after the bar.
        # Day 3 opens at 95, below that stop, so the stop-market fill is 95.
        # The position must not be reopened on the same session.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 95., "ema_slow": 90., "ema_trend": 80.},
            {"Open": 120., "High": 140., "Low": 115., "Close": 130.},
            {"Open": 95., "High": 100., "Low": 90., "Close": 96.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.0)
        expected_pnl = quantity * 95.0 - quantity * 100.0
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_trailing_gap_exit_reconciles_entry_and_exit_fees(self):
        # A ratcheted stop at 110 is crossed by a gap to 95. Verify the
        # open-price fill, both transaction fees, and final equity ledger.
        bot.CONFIG["cost_per_side"] = 0.001
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 95., "ema_slow": 90., "ema_trend": 80.},
            {"Open": 120., "High": 140., "Low": 115., "Close": 130.},
            {"Open": 95., "High": 100., "Low": 90., "Close": 96.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.001)
        expected_pnl = quantity * 95.0 * (1 - 0.001) - quantity * 100.0 * (1 + 0.001)
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_intraday_stop_triggers_when_low_equals_stop_exactly(self):
        # A touch of the protective stop is a trigger, not only a move below it.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 95., "ema_slow": 90., "ema_trend": 80.},
            {"Open": 95., "High": 98., "Low": 90., "Close": 92.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.0)
        expected_pnl = quantity * 90.0 - quantity * 100.0
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)

    def test_intraday_stop_fills_at_stop_when_open_is_above_it(self):
        # The session opens above the 90 stop and trades through it. With
        # daily OHLC data, the conservative stop-market fill is the stop.
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.,
             "ema_fast": 95., "ema_slow": 90., "ema_trend": 80.},
            {"Open": 95., "High": 98., "Low": 85., "Close": 90.},
        ])
        curve, dd, trades = bot._simulate_backtest(x)
        quantity = bot._risk_sized_quantity(10000.0, 10000.0, 100.0, 10.0, 0.0)
        expected_pnl = quantity * 90.0 - quantity * 100.0
        self.assertEqual(len(trades), 1)
        self.assertAlmostEqual(trades[0], expected_pnl, places=8)
        self.assertAlmostEqual(float(curve.iloc[-1]), 10000.0 + expected_pnl, places=6)


    def test_simulator_rejects_nonfinite_or_nonpositive_ohlc(self):
        invalid_values = [float("nan"), float("inf"), 0.0, -1.0]
        for value in invalid_values:
            with self.subTest(value=value):
                x = frame([
                    {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
                    {"Open": value, "High": 101., "Low": 99., "Close": 100.},
                ])
                with self.assertRaises(ValueError):
                    bot._simulate_backtest(x)

    def test_simulator_rejects_inconsistent_ohlc_geometry(self):
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 99., "Low": 98., "Close": 100.},
        ])
        with self.assertRaises(ValueError):
            bot._simulate_backtest(x)

    def test_simulator_rejects_duplicate_or_out_of_order_sessions(self):
        for index in (
            pd.DatetimeIndex(["2026-01-05", "2026-01-05"]),
            pd.DatetimeIndex(["2026-01-06", "2026-01-05"]),
        ):
            with self.subTest(index=list(index)):
                x = frame([
                    {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
                    {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
                ])
                x.index = index
                with self.assertRaises(ValueError):
                    bot._simulate_backtest(x)


    def test_simulator_rejects_missing_ohlc_column(self):
        x = frame([
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
            {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
        ]).drop(columns=["Low"])
        with self.assertRaisesRegex(ValueError, "missing OHLC columns"):
            bot._simulate_backtest(x)

    def test_simulator_rejects_missing_and_nonnumeric_ohlc_values(self):
        for value in [None, "not-a-price"]:
            with self.subTest(value=value):
                x = frame([
                    {"Open": 100., "High": 101., "Low": 99., "Close": 100.},
                    {"Open": value, "High": 101., "Low": 99., "Close": 100.},
                ])
                with self.assertRaises(ValueError):
                    bot._simulate_backtest(x)

    def test_simulator_rejects_empty_input(self):
        x = frame([]).copy()
        with self.assertRaisesRegex(ValueError, "non-empty DataFrame"):
            bot._simulate_backtest(x)

    def test_usd_quote_converts_using_latest_valid_gbp_rate(self):
        from unittest.mock import Mock, patch
        ticker = Mock()
        ticker.fast_info = {"currency": "USD"}
        fx = pd.DataFrame(
            {"Close": [0.79]},
            index=pd.DatetimeIndex([pd.Timestamp.now(tz="UTC").normalize()])
        )
        with patch.object(bot.yf, "Ticker", return_value=ticker), \
             patch.object(bot.yf, "download", return_value=fx):
            self.assertAlmostEqual(bot.price_in_gbp("MSFT", 100.0), 79.0, places=8)

    def test_fx_conversion_rejects_stale_rate(self):
        from unittest.mock import Mock, patch
        ticker = Mock()
        ticker.fast_info = {"currency": "USD"}
        fx = pd.DataFrame(
            {"Close": [0.79]},
            index=pd.DatetimeIndex([pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=8)])
        )
        with patch.object(bot.yf, "Ticker", return_value=ticker), \
             patch.object(bot.yf, "download", return_value=fx):
            with self.assertRaisesRegex(ValueError, "stale or future-dated"):
                bot.price_in_gbp("MSFT", 100.0)

    def test_fx_conversion_rejects_future_dated_rate(self):
        from unittest.mock import Mock, patch
        ticker = Mock()
        ticker.fast_info = {"currency": "USD"}
        fx = pd.DataFrame(
            {"Close": [0.79]},
            index=pd.DatetimeIndex([pd.Timestamp.now(tz="UTC") + pd.Timedelta(days=1)])
        )
        with patch.object(bot.yf, "Ticker", return_value=ticker), \
             patch.object(bot.yf, "download", return_value=fx):
            with self.assertRaisesRegex(ValueError, "stale or future-dated"):
                bot.price_in_gbp("MSFT", 100.0)

if __name__ == "__main__":
    unittest.main(verbosity=2)

