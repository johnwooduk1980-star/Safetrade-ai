from __future__ import annotations

import unittest

import pandas as pd

from market_data_validation import (
    DataRejected,
    build_signal,
    calculate_indicators,
    dated_fx_rate,
    reconcile_closes,
    validate_ohlc,
    validate_market_calendar,
)


def sample_ohlc(rows: int = 260) -> pd.DataFrame:
    dates = pd.bdate_range("2025-01-01", periods=rows)
    close = pd.Series(range(100, 100 + rows), index=dates, dtype="float64")
    return pd.DataFrame({
        "Open": close - 0.2,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
    }, index=dates)


class MarketDataValidationTests(unittest.TestCase):
    def test_accepts_complete_250_plus_candles(self):
        self.assertEqual(len(validate_ohlc(sample_ohlc(), "TEST")), 260)

    def test_rejects_fewer_than_250_candles(self):
        with self.assertRaisesRegex(DataRejected, "250 required"):
            validate_ohlc(sample_ohlc(249), "TEST")

    def test_rejects_missing_ohlc_instead_of_dropping_it(self):
        frame = sample_ohlc()
        frame.iloc[10, frame.columns.get_loc("Close")] = float("nan")
        with self.assertRaisesRegex(DataRejected, "missing/non-numeric"):
            validate_ohlc(frame, "TEST")

    def test_rejects_duplicate_trading_dates(self):
        frame = sample_ohlc()
        frame.index = list(frame.index[:-1]) + [frame.index[-2]]
        with self.assertRaisesRegex(DataRejected, "duplicate trading dates"):
            validate_ohlc(frame, "TEST")

    def test_rejects_impossible_high_low_relationship(self):
        frame = sample_ohlc()
        frame.iloc[-1, frame.columns.get_loc("High")] = frame.iloc[-1]["Low"] - 1
        with self.assertRaisesRegex(DataRejected, "impossible high/low"):
            validate_ohlc(frame, "TEST")

    def test_rejects_missing_secondary_feed(self):
        frame = sample_ohlc()
        with self.assertRaisesRegex(DataRejected, "secondary close feed unavailable"):
            reconcile_closes(frame["Close"], None, ticker="TEST")

    def test_rejects_close_feed_disagreement(self):
        frame = sample_ohlc()
        secondary = frame["Close"] * 1.01
        with self.assertRaisesRegex(DataRejected, "close feeds differ"):
            reconcile_closes(frame["Close"], secondary, ticker="TEST")

    def test_accepts_matching_close_feeds(self):
        frame = sample_ohlc()
        reconcile_closes(frame["Close"], frame["Close"].copy(), ticker="TEST")

    def test_fx_must_match_instrument_session(self):
        frame = pd.DataFrame(
            {"Close": [0.77]},
            index=pd.DatetimeIndex(["2025-12-01"]),
        )
        self.assertAlmostEqual(
            dated_fx_rate(frame, required_session=pd.Timestamp("2025-12-01"), ticker="MSFT"),
            0.77,
        )
        with self.assertRaisesRegex(DataRejected, "same-session FX close"):
            dated_fx_rate(frame, required_session=pd.Timestamp("2025-12-02"), ticker="MSFT")

    def test_wilder_indicators_are_calculated(self):
        frame = sample_ohlc()
        result = calculate_indicators(frame)
        last = result.iloc[-1]
        for name in ("ema_20", "ema_50", "ema_200", "rsi_14", "atr_14"):
            self.assertTrue(pd.notna(last[name]), name)
        self.assertGreater(last["atr_14"], 0)
        self.assertGreaterEqual(last["rsi_14"], 0)
        self.assertLessEqual(last["rsi_14"], 100)

    def test_calendar_rejects_stale_latest_candle(self):
        import pandas_market_calendars as mcal

        calendar = mcal.get_calendar("NASDAQ")
        sessions = calendar.schedule("2024-01-01", "2025-12-31").index[-260:]
        frame = pd.DataFrame(
            {
                "Open": 100.0,
                "High": 102.0,
                "Low": 99.0,
                "Close": 101.0,
            },
            index=sessions,
        )
        with self.assertRaisesRegex(DataRejected, "latest candle"):
            validate_market_calendar(
                frame,
                "AAPL",
                as_of=pd.Timestamp("2026-12-05", tz="UTC"),
            )

    def test_calendar_rejects_unfinished_current_session_candle(self):
        import pandas_market_calendars as mcal

        calendar = mcal.get_calendar("NASDAQ")
        schedule = calendar.schedule("2025-06-02", "2025-06-06")
        frame = pd.DataFrame(
            {
                "Open": 100.0,
                "High": 102.0,
                "Low": 99.0,
                "Close": 101.0,
            },
            index=schedule.index,
        )
        before_close = schedule.iloc[-1]["market_open"] + pd.Timedelta(minutes=5)
        with self.assertRaisesRegex(DataRejected, "expected latest completed"):
            validate_market_calendar(frame, "AAPL", as_of=before_close)

    def test_calendar_accepts_latest_session_after_exchange_close(self):
        import pandas_market_calendars as mcal

        calendar = mcal.get_calendar("NASDAQ")
        schedule = calendar.schedule("2025-06-02", "2025-06-06")
        frame = pd.DataFrame(
            {
                "Open": 100.0,
                "High": 102.0,
                "Low": 99.0,
                "Close": 101.0,
            },
            index=schedule.index,
        )
        after_close = schedule.iloc[-1]["market_close"] + pd.Timedelta(minutes=1)
        validate_market_calendar(frame, "AAPL", as_of=after_close)

    def test_calendar_rejects_missing_exchange_session(self):
        import pandas_market_calendars as mcal

        calendar = mcal.get_calendar("NASDAQ")
        schedule = calendar.schedule("2025-01-01", "2026-12-05")
        sessions = schedule.index[-260:]
        frame = pd.DataFrame(
            {
                "Open": 100.0,
                "High": 102.0,
                "Low": 99.0,
                "Close": 101.0,
            },
            index=sessions.delete(100),
        )
        with self.assertRaisesRegex(DataRejected, "missing scheduled OHLC sessions"):
            validate_market_calendar(
                frame,
                "AAPL",
                as_of=pd.Timestamp("2026-12-05", tz="UTC"),
            )

    def test_signal_fails_closed_without_independent_feed(self):
        frame = sample_ohlc()
        result = build_signal(
            frame,
            ticker="TEST",
            secondary_close=None,
            # Calendar date is intentionally not tested here; the missing
            # secondary feed must still prevent a signal.
        )
        self.assertEqual(result["signal"], "DATA REJECTED")
        self.assertEqual(result["status"], "DATA REJECTED")


if __name__ == "__main__":
    unittest.main()
