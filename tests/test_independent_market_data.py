from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

import pandas as pd

from independent_market_data import fetch_dated_usd_gbp_history, fetch_dated_usd_gbp_rate, fetch_ohlc_history, ohlc_symbol
from market_data_validation import DataRejected, reconcile_ohlc


def sample_frame(rows: int = 260) -> pd.DataFrame:
    dates = pd.bdate_range("2025-01-01", periods=rows)
    close = pd.Series(range(100, 100 + rows), index=dates, dtype="float64")
    return pd.DataFrame({
        "Open": close - 0.2,
        "High": close + 1.0,
        "Low": close - 1.0,
        "Close": close,
    }, index=dates)


class IndependentProviderTests(unittest.TestCase):
    def test_configured_exchange_symbols(self):
        self.assertEqual(ohlc_symbol("VUSA.L"), "XLON:VUSA")
        self.assertEqual(ohlc_symbol("VUAG.L"), "XLON:VUAG")
        self.assertEqual(ohlc_symbol("MSFT"), "XNAS:MSFT")
        self.assertEqual(ohlc_symbol("AAPL"), "XNAS:AAPL")
        with self.assertRaises(DataRejected):
            ohlc_symbol("UNKNOWN")

    def test_missing_api_key_fails_closed(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(DataRejected, "OHLC_API_KEY"):
                fetch_ohlc_history("AAPL", start=date(2025, 1, 1), end=date(2026, 1, 1))

    def test_fetches_and_maps_provider_ohlc(self):
        dates = pd.bdate_range("2025-01-01", periods=260)
        rows = [{
            "date": day.strftime("%Y-%m-%d"),
            "open": "100", "high": "102", "low": "99", "close": "101",
        } for day in dates]
        payload = {"data": rows, "meta": {"next_cursor": None}}
        with patch("independent_market_data._request_json", return_value=payload) as request:
            result = fetch_ohlc_history(
                "AAPL", start=date(2025, 1, 1), end=date(2026, 1, 1), api_key="test-key"
            )
        self.assertEqual(len(result), 260)
        self.assertEqual(list(result.columns), ["Open", "High", "Low", "Close"])
        self.assertEqual(request.call_count, 1)
        self.assertIn("Bearer test-key", request.call_args.kwargs["headers"]["Authorization"])

    def test_fetches_all_pages(self):
        page1 = {
            "data": [{"date": "2025-01-02", "open": "1", "high": "2", "low": "0.5", "close": "1.5"}],
            "meta": {"next_cursor": "page-2"},
        }
        page2 = {
            "data": [{"date": "2025-01-03", "open": "1", "high": "2", "low": "0.5", "close": "1.6"}],
            "meta": {"next_cursor": None},
        }
        with patch("independent_market_data._request_json", side_effect=[page1, page2]) as request:
            result = fetch_ohlc_history(
                "AAPL", start=date(2025, 1, 1), end=date(2025, 1, 3), api_key="test-key"
            )
        self.assertEqual(len(result), 2)
        self.assertEqual(request.call_count, 2)
        self.assertIn("cursor=page-2", request.call_args.args[0])

    def test_reconciles_all_ohlc_columns(self):
        primary = sample_frame()
        reconcile_ohlc(primary, primary.copy(), ticker="AAPL")

    def test_rejects_discrepancy_in_non_close_ohlc_field(self):
        primary = sample_frame()
        secondary = primary.copy()
        secondary.iloc[-1, secondary.columns.get_loc("High")] *= 1.02
        with self.assertRaisesRegex(DataRejected, "High feeds differ"):
            reconcile_ohlc(primary, secondary, ticker="AAPL")

    def test_rejects_impossible_secondary_candle(self):
        primary = sample_frame()
        secondary = primary.copy()
        secondary.iloc[-1, secondary.columns.get_loc("High")] = 1.0
        with self.assertRaisesRegex(DataRejected, "impossible high/low"):
            reconcile_ohlc(primary, secondary, ticker="AAPL")

    def test_rejects_missing_secondary_session(self):
        primary = sample_frame()
        secondary = primary.drop(primary.index[10])
        with self.assertRaisesRegex(DataRejected, "identical sessions"):
            reconcile_ohlc(primary, secondary, ticker="AAPL")

    def test_historical_fx_series_does_not_fill_missing_sessions(self):
        payload = {
            "rates": {
                "2025-06-02": {"GBP": 0.74},
                "2025-06-04": {"GBP": 0.75},
            }
        }
        with patch("independent_market_data._request_json", return_value=payload):
            rates = fetch_dated_usd_gbp_history(date(2025, 6, 2), date(2025, 6, 4))
        self.assertEqual(len(rates), 2)
        self.assertNotIn(pd.Timestamp("2025-06-03"), rates.index)
        self.assertAlmostEqual(float(rates.loc[pd.Timestamp("2025-06-04")]), 0.75)

    def test_dated_fx_rate_requires_exact_requested_date(self):
        with patch(
            "independent_market_data._request_json",
            return_value={"date": "2025-06-02", "base": "USD", "rates": {"GBP": 0.74}},
        ):
            self.assertAlmostEqual(fetch_dated_usd_gbp_rate(pd.Timestamp("2025-06-02")), 0.74)
        with patch(
            "independent_market_data._request_json",
            return_value={"date": "2025-06-01", "base": "USD", "rates": {"GBP": 0.74}},
        ):
            with self.assertRaisesRegex(DataRejected, "date mismatch"):
                fetch_dated_usd_gbp_rate(pd.Timestamp("2025-06-02"))


if __name__ == "__main__":
    unittest.main()
