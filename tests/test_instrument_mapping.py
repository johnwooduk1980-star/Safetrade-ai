from __future__ import annotations

import unittest

from integrations.instrument_mapping import (
    InstrumentMappingError,
    WATCHLIST_IDENTITIES,
    resolve_watchlist_instruments,
)


def fixtures():
    ids = {item.yahoo_symbol: item for item in WATCHLIST_IDENTITIES}
    return [
        {"ticker": "demo-vusa", "isin": ids["VUSA.L"].isin, "currencyCode": "GBP", "type": "ETF", "name": "Vanguard S&P 500 UCITS ETF"},
        {"ticker": "demo-vuag", "isin": ids["VUAG.L"].isin, "currencyCode": "GBP", "type": "ETF", "name": "Vanguard S&P 500 UCITS ETF"},
        {"ticker": "demo-msft", "isin": ids["MSFT"].isin, "currencyCode": "USD", "type": "STOCK", "name": "Microsoft"},
        {"ticker": "demo-aapl", "isin": ids["AAPL"].isin, "currencyCode": "USD", "type": "STOCK", "name": "Apple"},
    ]


class InstrumentMappingTests(unittest.TestCase):
    def test_maps_all_four_by_exact_isin_type_and_currency(self):
        result = resolve_watchlist_instruments(fixtures())
        self.assertEqual(set(result), {"VUSA.L", "VUAG.L", "MSFT", "AAPL"})
        self.assertEqual(result["MSFT"]["ticker"], "demo-msft")
        self.assertEqual(result["VUAG.L"]["ticker"], "demo-vuag")

    def test_missing_instrument_fails_closed(self):
        with self.assertRaises(InstrumentMappingError):
            resolve_watchlist_instruments(fixtures()[:-1])

    def test_same_isin_same_currency_is_ambiguous(self):
        rows = fixtures()
        rows.append(dict(rows[0], ticker="second-vusa-listing"))
        with self.assertRaises(InstrumentMappingError):
            resolve_watchlist_instruments(rows)

    def test_wrong_currency_or_type_does_not_match(self):
        rows = fixtures()
        rows[0]["currencyCode"] = "USD"
        with self.assertRaises(InstrumentMappingError):
            resolve_watchlist_instruments(rows)

    def test_duplicate_ticker_or_malformed_row_rejected(self):
        rows = fixtures()
        rows[1]["ticker"] = rows[0]["ticker"]
        with self.assertRaises(InstrumentMappingError):
            resolve_watchlist_instruments(rows)
        with self.assertRaises(InstrumentMappingError):
            resolve_watchlist_instruments([{"ticker": "missing-fields"}])


if __name__ == "__main__":
    unittest.main()
