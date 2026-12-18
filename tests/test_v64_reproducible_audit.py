"""Independent V64 indicator, currency and FX reference regressions."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bot
from research.fx_timestamp_alignment import convert_quote_to_gbp_exact
from research.market_data_reliability import exchange_calendar_for
import exchange_calendars as xcals
from research.v64_audit_reference import (
    reference_indicators,
    true_range_reference,
    wilder_atr_reference,
    ohlc_range_violation,
    ohlc_valid_with_float_tolerance,
)


def make_frame(close):
    close = np.asarray(close, dtype=float)
    index = pd.bdate_range("2025-01-01", periods=len(close))
    return pd.DataFrame({
        "Open": close,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
    }, index=index)


class V64ReferenceIndicatorTests(unittest.TestCase):
    def test_recursive_reference_matches_production_indicators(self):
        n = 420
        x = np.arange(n, dtype=float)
        close = 100.0 + 0.035 * x + 2.0 * np.sin(x / 7.0) + 0.7 * np.sin(x / 2.9)
        frame = make_frame(close)
        production = bot.indicators(frame)
        reference = reference_indicators(frame, bot.CONFIG).reindex(production.index)
        for column in ("ema_fast", "ema_slow", "ema_trend", "rsi", "atr", "adx"):
            with self.subTest(indicator=column):
                np.testing.assert_allclose(
                    production[column].to_numpy(dtype=float),
                    reference[column].to_numpy(dtype=float),
                    rtol=1e-11, atol=1e-10, equal_nan=True,
                )

    def test_all_gains_preserves_production_zero_loss_nan(self):
        frame = make_frame(np.arange(1.0, 40.0))
        result = reference_indicators(frame, bot.CONFIG)
        self.assertTrue(result["rsi"].iloc[1:].isna().all())

    def test_all_losses_produces_zero_rsi(self):
        frame = make_frame(np.arange(40.0, 1.0, -1.0))
        result = reference_indicators(frame, bot.CONFIG)
        values = result["rsi"].dropna()
        self.assertGreater(len(values), 10)
        np.testing.assert_allclose(values.to_numpy(), 0.0, atol=1e-12)

    def test_flat_series_has_nan_rsi_and_zero_atr(self):
        frame = pd.DataFrame(
            {"Open": 10.0, "High": 10.0, "Low": 10.0, "Close": 10.0},
            index=pd.bdate_range("2025-01-01", periods=40),
        )
        result = reference_indicators(frame, bot.CONFIG)
        self.assertTrue(result["rsi"].isna().all())
        self.assertTrue((result["atr"].dropna() == 0).all())
        self.assertTrue(result["adx"].isna().all())

    def test_true_range_captures_overnight_gap(self):
        close = pd.Series([10.0, 12.0])
        high = pd.Series([10.5, 13.0])
        low = pd.Series([9.5, 12.5])
        tr = true_range_reference(high, low, close)
        self.assertAlmostEqual(float(tr.iloc[0]), 1.0)
        self.assertAlmostEqual(float(tr.iloc[1]), 3.0)

    def test_wilder_atr_is_distinct_from_production_sma_atr(self):
        tr = pd.Series([1.0, 1.0, 1.0, 10.0, 1.0, 1.0, 1.0])
        sma = tr.rolling(3, min_periods=3).mean()
        wilder = wilder_atr_reference(tr, 3)
        self.assertAlmostEqual(float(sma.iloc[3]), 4.0)
        self.assertAlmostEqual(float(wilder.iloc[3]), 4.0)
        self.assertNotAlmostEqual(float(sma.iloc[4]), float(wilder.iloc[4]), places=8)

    def test_machine_precision_ohlc_rounding_is_flagged_but_values_are_valid(self):
        row = {"Open": 31.35185345834621, "High": 31.52486419677734,
               "Low": 31.20652331169206, "Close": 31.524864196777344}
        self.assertGreater(ohlc_range_violation(row), 0.0)
        self.assertTrue(ohlc_valid_with_float_tolerance(row))

    def test_material_ohlc_range_inversion_remains_invalid(self):
        row = {"Open": 39.43, "High": 39.43, "Low": 39.43, "Close": 39.81}
        self.assertGreater(ohlc_range_violation(row), 0.3)
        self.assertFalse(ohlc_valid_with_float_tolerance(row))

    def test_nonfinite_ohlc_is_not_misclassified_as_rounding(self):
        row = {"Open": 10.0, "High": float("inf"), "Low": 9.0, "Close": 10.0}
        self.assertFalse(ohlc_valid_with_float_tolerance(row))
        self.assertTrue(np.isinf(ohlc_range_violation(row)))

    def test_reference_rejects_bad_alpha_and_exposes_zero_denominator(self):
        with self.assertRaises(ValueError):
            from research.v64_audit_reference import recursive_ewm
            recursive_ewm([1.0, 2.0], 0.0)
        frame = pd.DataFrame(
            {"Open": 10.0, "High": 10.0, "Low": 10.0, "Close": 10.0},
            index=pd.bdate_range("2025-01-01", periods=20),
        )
        result = reference_indicators(frame, bot.CONFIG)
        self.assertTrue(result["adx"].isna().all())


class V64CurrencyAndFxTests(unittest.TestCase):
    def test_exact_timestamp_usd_conversion(self):
        stamp = pd.Timestamp("2026-12-07T21:00:00Z")
        fx = pd.DataFrame({"timestamp": [stamp], "rate": [0.79]})
        self.assertAlmostEqual(
            convert_quote_to_gbp_exact(100.0, "USD", stamp, fx), 79.0
        )

    def test_usd_conversion_rejects_nonmatching_or_future_fx(self):
        stamp = pd.Timestamp("2026-12-07T21:00:00Z")
        fx = pd.DataFrame({
            "timestamp": [stamp + pd.Timedelta(minutes=1)],
            "rate": [0.79],
        })
        with self.assertRaisesRegex(ValueError, "exactly one"):
            convert_quote_to_gbp_exact(100.0, "USD", stamp, fx)

    def test_pence_and_pound_conversion(self):
        self.assertAlmostEqual(convert_quote_to_gbp_exact(1234.0, "GBp", "2026-12-07"), 12.34)
        self.assertAlmostEqual(convert_quote_to_gbp_exact(12.34, "GBP", "2026-12-07"), 12.34)
        self.assertAlmostEqual(convert_quote_to_gbp_exact(1234.0, "GBX", "2026-12-07"), 12.34)

    def test_production_price_in_gbp_handles_gbp_and_pence(self):
        for currency, price, expected in (("GBP", 12.34, 12.34), ("GBp", 1234.0, 12.34)):
            with self.subTest(currency=currency):
                with patch.object(bot.yf, "Ticker", return_value=SimpleNamespace(fast_info={"currency": currency})):
                    with patch.object(bot.yf, "download") as download:
                        self.assertAlmostEqual(
                            bot.price_in_gbp("VUSA.L", price, "2026-12-07T16:30:00Z"),
                            expected,
                        )
                        download.assert_not_called()

    def test_production_price_in_gbp_uses_same_timestamp_usd_fx(self):
        stamp = pd.Timestamp("2026-12-07T21:00:00Z")
        fx = pd.DataFrame({"Close": [0.79]}, index=pd.DatetimeIndex([stamp]))
        with patch.object(bot.yf, "Ticker", return_value=SimpleNamespace(fast_info={"currency": "USD"})):
            with patch.object(bot.yf, "download", return_value=fx):
                self.assertAlmostEqual(
                    bot.price_in_gbp("MSFT", 100.0, stamp),
                    79.0,
                )

    def test_production_price_in_gbp_rejects_prior_same_session_fx(self):
        stamp = pd.Timestamp("2026-12-07T21:00:00Z")
        prior = stamp - pd.Timedelta(hours=1)
        fx = pd.DataFrame({"Close": [0.79]}, index=pd.DatetimeIndex([prior]))
        with patch.object(bot.yf, "Ticker", return_value=SimpleNamespace(fast_info={"currency": "USD"})):
            with patch.object(bot.yf, "download", return_value=fx):
                with self.assertRaisesRegex(ValueError, "Exactly one"):
                    bot.price_in_gbp("MSFT", 100.0, stamp)

    def test_production_price_in_gbp_requires_explicit_timezone_aware_asset_timestamp(self):
        with patch.object(bot.yf, "Ticker", return_value=SimpleNamespace(fast_info={"currency": "USD"})):
            with patch.object(bot.yf, "download", return_value=pd.DataFrame({"Close": [0.79]}, index=pd.to_datetime(["2026-12-07T21:00:00Z"]))):
                with self.assertRaisesRegex(ValueError, "explicit eligible"):
                    bot.price_in_gbp("MSFT", 100.0)
                with self.assertRaisesRegex(ValueError, "timezone-aware"):
                    bot.price_in_gbp("MSFT", 100.0, "2026-12-07 21:00:00")

    def test_production_price_in_gbp_rejects_future_usd_fx(self):
        stamp = pd.Timestamp("2026-12-07T21:00:00Z")
        fx = pd.DataFrame(
            {"Close": [0.79]},
            index=pd.DatetimeIndex([stamp + pd.Timedelta(hours=1)]),
        )
        with patch.object(bot.yf, "Ticker", return_value=SimpleNamespace(fast_info={"currency": "USD"})):
            with patch.object(bot.yf, "download", return_value=fx):
                with self.assertRaisesRegex(ValueError, "Exactly one"):
                    bot.price_in_gbp("MSFT", 100.0, stamp)


class V64ExchangeCalendarMappingTests(unittest.TestCase):
    def test_approved_watchlist_uses_requested_venue_codes(self):
        self.assertEqual(exchange_calendar_for("VUSA.L"), "XLON")
        self.assertEqual(exchange_calendar_for("VUAG.L"), "XLON")
        self.assertEqual(exchange_calendar_for("MSFT"), "XNAS")
        self.assertEqual(exchange_calendar_for("AAPL"), "XNAS")

    def test_xnas_library_alias_is_explicit_and_schedule_equivalent(self):
        # exchange_calendars 4.x currently resolves XNAS to its XNYS
        # implementation. Pin that alias rather than silently reporting
        # the requested XNAS code as XNYS.
        nasdaq = xcals.get_calendar("XNAS")
        nyse = xcals.get_calendar("XNYS")
        self.assertEqual(nasdaq.name, "XNYS")
        start, end = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-12-31")
        nasdaq_sessions = list(nasdaq.sessions_in_range(start, end))
        nyse_sessions = list(nyse.sessions_in_range(start, end))
        self.assertEqual(nasdaq_sessions, nyse_sessions)


if __name__ == "__main__":
    unittest.main(verbosity=2)

class V64MissingObservationPolicyTests(unittest.TestCase):
    """Pin explicit gap semantics; a missing session is not an overnight price gap."""

    def test_recursive_ewm_carries_state_across_missing_observation(self):
        from research.v64_audit_reference import recursive_ewm
        result = recursive_ewm([1.0, 2.0, np.nan, 4.0], 0.5)
        np.testing.assert_allclose(
            result.to_numpy(), [1.0, 1.5, np.nan, 2.75],
            equal_nan=True, rtol=0, atol=1e-12,
        )

    def test_wilder_atr_rejects_noncontiguous_initial_seed(self):
        result = wilder_atr_reference([1.0, np.nan, 2.0, 3.0], 2)
        self.assertTrue(result.isna().all())

    def test_wilder_atr_does_not_reseed_after_internal_gap(self):
        result = wilder_atr_reference([1.0, 2.0, 3.0, np.nan, 4.0, 5.0], 2)
        self.assertAlmostEqual(float(result.iloc[1]), 1.5)
        self.assertAlmostEqual(float(result.iloc[2]), 2.25)
        self.assertTrue(result.iloc[3:].isna().all())

    def test_true_range_uses_intraday_range_when_previous_close_missing(self):
        high = pd.Series([11.0, 13.0, 14.0])
        low = pd.Series([9.0, 12.0, 13.0])
        close = pd.Series([10.0, np.nan, 13.5])
        result = true_range_reference(high, low, close)
        # skipna=True means row 2 uses High-Low despite absent prior close.
        np.testing.assert_allclose(result.to_numpy(), [2.0, 3.0, 1.0])

    def test_indicator_gap_fixture_keeps_output_masks_explicit(self):
        frame = make_frame(np.arange(1.0, 46.0))
        # Make the entire OHLC observation absent. A missing Close alone
        # still leaves High-Low available for true range, so it must not
        # be used to assert an ATR rolling-window reset.
        frame.iloc[20, :] = np.nan
        # Resume with a genuine down move so RSI has both gain and loss
        # observations; a monotonic all-gain fixture correctly remains NaN.
        frame.iloc[22, frame.columns.get_loc("Close")] = 21.0
        result = reference_indicators(frame, bot.CONFIG)
        # Recursive EMA/RSI/ADX emit NaN at the missing input then resume
        # from pre-gap state; rolling SMA ATR requires a fresh full window.
        for column in ("ema_fast", "ema_slow", "ema_trend"):
            self.assertTrue(np.isnan(result[column].iloc[20]))
            self.assertTrue(np.isfinite(result[column].iloc[21]))
        self.assertTrue(result["rsi"].iloc[20:22].isna().all())
        self.assertTrue(np.isfinite(result["rsi"].iloc[22]))
        self.assertTrue(result["atr"].iloc[20:34].isna().all())
        self.assertTrue(np.isfinite(result["atr"].iloc[34]))

