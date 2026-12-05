"""Deterministic market-data and calendar reliability regressions."""
import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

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
                self.assertIn(exchange_calendar_for(ticker), ("XLON", "XNYS"))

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
