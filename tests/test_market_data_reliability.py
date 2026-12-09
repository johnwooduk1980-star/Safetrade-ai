"""Deterministic market-data and calendar reliability regressions."""
import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from unittest.mock import patch
import bot

from research.market_data_reliability import (
    EXCHANGE_CALENDAR_BY_TICKER,
    exchange_calendar_for,
    select_point_in_time_fx,
    validate_daily_ohlc,
)


class MarketDataReliabilityTests(unittest.TestCase):
    def test_every_default_watchlist_ticker_has_explicit_calendar(self):
        for ticker in ("VUSA.L", "VUAG.L", "MSFT", "AAPL"):
            with self.subTest(ticker=ticker):
                self.assertIn(ticker, EXCHANGE_CALENDAR_BY_TICKER)
                self.assertIn(exchange_calendar_for(ticker), ("XLON", "XNAS"))

    def test_unknown_ticker_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "No verified"):
            exchange_calendar_for("UNKNOWN")

    def test_fx_selects_last_observation_not_later_than_asset(self):
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04T16:00:00Z", "2026-12-07T16:00:00Z"],
            "rate": [0.80, 0.82],
        })
        selected = select_point_in_time_fx(
            "2026-12-05T12:00:00Z", fx, max_age="3D"
        )
        self.assertEqual(selected["timestamp"], pd.Timestamp("2026-12-04T16:00:00Z"))
        self.assertEqual(selected["rate"], 0.80)

    def test_fx_rejects_future_only_observations(self):
        fx = pd.DataFrame({"timestamp": ["2026-12-07T16:00:00Z"], "rate": [0.82]})
        with self.assertRaisesRegex(ValueError, "at or before"):
            select_point_in_time_fx("2026-12-05T12:00:00Z", fx, max_age="3D")

    def test_fx_rejects_stale_observation(self):
        fx = pd.DataFrame({"timestamp": ["2026-11-30T16:00:00Z"], "rate": [0.80]})
        with self.assertRaisesRegex(ValueError, "stale"):
            select_point_in_time_fx("2026-12-05T12:00:00Z", fx, max_age="2D")

    def test_fx_rejects_duplicate_bad_or_naive_observations(self):
        cases = [
            pd.DataFrame({"timestamp": ["2026-12-04T16:00:00Z"] * 2, "rate": [0.8, 0.81]}),
            pd.DataFrame({"timestamp": ["2026-12-04T16:00:00Z"], "rate": [0.0]}),
            pd.DataFrame({"timestamp": ["2026-12-04 16:00:00"], "rate": [0.8]}),
        ]
        for frame in cases:
            with self.subTest(frame=frame):
                with self.assertRaises(ValueError):
                    select_point_in_time_fx("2026-12-05T12:00:00Z", frame, max_age="3D")

    def test_provider_empty_missing_partial_and_malformed_data_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "no rows"):
            validate_daily_ohlc(pd.DataFrame())
        base = pd.DataFrame(
            {"Open": [10.0], "High": [11.0], "Low": [9.0], "Close": [10.5]},
            index=pd.to_datetime(["2026-12-04"]),
        )
        with self.assertRaisesRegex(ValueError, "omitted"):
            validate_daily_ohlc(base.drop(columns=["Close"]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            validate_daily_ohlc(base.assign(Close=float("nan")))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            validate_daily_ohlc(base.assign(High=8.0))

    def test_provider_rejects_duplicate_and_unsorted_timestamps(self):
        row = {"Open": 10.0, "High": 11.0, "Low": 9.0, "Close": 10.5}
        duplicate = pd.DataFrame([row, row], index=pd.to_datetime(["2026-12-04", "2026-12-04"]))
        unsorted = pd.DataFrame([row, row], index=pd.to_datetime(["2026-12-04", "2026-12-03"]))
        for frame in (duplicate, unsorted):
            with self.assertRaises(ValueError):
                validate_daily_ohlc(frame)


    def test_provider_timeout_and_rate_limit_fail_closed(self):
        with patch.object(bot.yf, 'download', side_effect=TimeoutError('request timed out')):
            with self.assertRaisesRegex(ValueError, 'timed out'):
                bot.load_prices('MSFT')
        with patch.object(bot.yf, 'download', side_effect=RuntimeError('HTTP 429 Too Many Requests')):
            with self.assertRaisesRegex(ValueError, 'rate-limited'):
                bot.load_prices('MSFT')

    def test_provider_empty_and_partial_download_fail_closed_in_scan(self):
        with patch.object(bot.yf, 'download', return_value=pd.DataFrame()):
            with self.assertRaisesRegex(ValueError, 'No price history'):
                bot.load_prices('MSFT')
        partial = pd.DataFrame({'Open':[10.0], 'High':[11.0], 'Low':[9.0], 'Close':[float('nan')]}, index=pd.to_datetime(['2026-12-04']))
        with patch.object(bot.yf, 'download', return_value=partial):
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                bot.load_prices('MSFT')

    def test_dst_transitions_preserve_exchange_session_closes(self):
        import exchange_calendars as xcals
        london, ny = xcals.get_calendar('XLON'), xcals.get_calendar('XNYS')
        for day in ('2026-03-09', '2026-03-30', '2026-11-02', '2026-11-09'):
            session = pd.Timestamp(day)
            self.assertTrue(london.is_session(session))
            self.assertTrue(ny.is_session(session))
            self.assertNotEqual(london.session_close(session), ny.session_close(session))

    def test_early_close_is_taken_from_exchange_calendar(self):
        import exchange_calendars as xcals
        ny = xcals.get_calendar('XNYS')
        early_close = pd.Timestamp('2026-11-27')
        self.assertTrue(ny.is_session(early_close))
        self.assertLess(ny.session_close(early_close).time(), ny.session_close(pd.Timestamp('2026-11-25')).time())



    def test_fx_weekend_gap_is_not_counted_as_trading_session(self):
        from research.market_data_reliability import fx_trading_sessions_elapsed
        self.assertEqual(fx_trading_sessions_elapsed(
            "2026-12-04T17:00:00Z", "2026-12-06T12:00:00Z"), 0)

    def test_fx_requires_exact_timestamp_and_rejects_weekend_carry_forward(self):
        from research.market_data_reliability import select_fx_for_asset
        exact = pd.Timestamp("2026-12-07T17:00:00Z")
        fx = pd.DataFrame({"Close": [0.80]}, index=pd.DatetimeIndex([exact]))
        stamp, rate = select_fx_for_asset(exact, fx)
        self.assertEqual(stamp, exact)
        self.assertEqual(rate, 0.80)
        prior = pd.DataFrame({"Close": [0.80]}, index=pd.DatetimeIndex([exact - pd.Timedelta(days=3)]))
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            select_fx_for_asset(exact, prior)

    def test_fx_rejects_same_day_different_time_and_naive_timestamp(self):
        from research.market_data_reliability import select_fx_for_asset
        asset = pd.Timestamp("2026-12-07T21:00:00Z")
        prior = pd.DataFrame({"Close": [0.80]}, index=pd.DatetimeIndex([asset - pd.Timedelta(hours=1)]))
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            select_fx_for_asset(asset, prior)
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            select_fx_for_asset("2026-12-07 21:00:00", prior)

    def test_london_and_new_york_calendar_holidays_and_different_opens(self):
        import exchange_calendars as xcals
        london, ny = xcals.get_calendar("XLON"), xcals.get_calendar("XNYS")
        christmas = pd.Timestamp("2026-12-25")
        self.assertFalse(london.is_session(christmas))
        self.assertFalse(ny.is_session(christmas))
        self.assertNotEqual(
            london.session_open(pd.Timestamp("2026-07-06")),
            ny.session_open(pd.Timestamp("2026-07-06")),
        )

    def test_fx_weekend_gap_is_not_counted_as_trading_session(self):
        from research.market_data_reliability import fx_trading_sessions_elapsed
        self.assertEqual(fx_trading_sessions_elapsed(
            "2026-12-04T17:00:00Z", "2026-12-06T12:00:00Z"), 0)

    def test_exact_fx_selector_rejects_prior_weekend_close_and_future_close(self):
        from research.market_data_reliability import select_fx_for_asset
        fx = pd.DataFrame({"Close": [0.80, 0.82]},
            index=pd.to_datetime(["2026-12-04T17:00:00Z", "2026-12-07T17:00:00Z"]))
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            select_fx_for_asset("2026-12-06T12:00:00Z", fx)
        with self.assertRaisesRegex(ValueError, "Exactly one"):
            select_fx_for_asset("2026-12-05T12:00:00Z", fx)
        exact = pd.DataFrame({"Close": [0.81]},
            index=pd.to_datetime(["2026-12-06T12:00:00Z"]))
        stamp, rate = select_fx_for_asset("2026-12-06T12:00:00Z", exact)
        self.assertEqual(stamp, pd.Timestamp("2026-12-06T12:00:00Z"))
        self.assertEqual(rate, 0.81)

    def test_london_and_new_york_calendar_holidays_and_different_opens(self):
        import exchange_calendars as xcals
        london, ny = xcals.get_calendar("XLON"), xcals.get_calendar("XNYS")
        christmas = pd.Timestamp("2026-12-25")
        self.assertFalse(london.is_session(christmas))
        self.assertFalse(ny.is_session(christmas))
        self.assertNotEqual(london.session_open(pd.Timestamp("2026-07-06")),
                            ny.session_open(pd.Timestamp("2026-07-06")))


    def test_msft_and_aapl_are_reconciled_on_nasdaq_calendar(self):
        self.assertEqual(exchange_calendar_for("MSFT"), "XNAS")
        self.assertEqual(exchange_calendar_for("AAPL"), "XNAS")

    def test_session_close_timestamp_is_exact_aware_utc_for_nasdaq(self):
        import exchange_calendars as xcals
        day = pd.Timestamp("2026-12-08")
        expected = xcals.get_calendar("XNAS").session_close(day).tz_convert("UTC")
        self.assertEqual(bot._session_close_timestamp_utc("MSFT", day), expected)
        self.assertEqual(str(expected.tz), "UTC")

    def test_paperbroker_equity_propagates_asset_session_close_to_fx(self):
        day = pd.Timestamp("2026-12-08")
        prices = pd.DataFrame({"Close": [500.0]}, index=pd.DatetimeIndex([day]))
        state = {"cash": 10.0, "positions": {"MSFT": {"quantity": 1.0}}}
        expected = bot._session_close_timestamp_utc("MSFT", day)
        with patch.object(bot, "load_prices", return_value=prices), patch.object(bot, "price_in_gbp", return_value=400.0) as convert:
            equity = bot.PaperBroker(state).equity()
        self.assertEqual(equity, 410.0)
        convert.assert_called_once_with("MSFT", 500.0, asset_timestamp=expected)

    def test_paperbroker_equity_fails_closed_when_fx_bar_cannot_prove_exact_close(self):
        day = pd.Timestamp("2026-12-08")
        prices = pd.DataFrame({"Close": [500.0]}, index=pd.DatetimeIndex([day]))
        fx = pd.DataFrame({"Close": [0.80]}, index=pd.DatetimeIndex([day]))
        state = {"cash": 10.0, "positions": {"MSFT": {"quantity": 1.0}}}
        with patch.object(bot, "load_prices", return_value=prices), patch.object(bot.yf, "Ticker") as ticker, patch.object(bot.yf, "download", return_value=fx):
            ticker.return_value.fast_info = {"currency": "USD"}
            with self.assertRaisesRegex(RuntimeError, "cannot value MSFT"):
                bot.PaperBroker(state).equity()



if __name__ == "__main__":
    unittest.main(verbosity=2)
