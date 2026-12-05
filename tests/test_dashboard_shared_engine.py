from __future__ import annotations

import ast
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import bot
from market_data_validation import DataRejected


class DashboardSharedEngineTests(unittest.TestCase):
    def test_make_signal_delegates_to_shared_engine_with_full_secondary_ohlc(self):
        primary = pd.DataFrame()
        secondary = pd.DataFrame()
        expected = {
            "status": "VALID", "signal": "HOLD", "close": 100.0,
            "ema_20": 101.0, "ema_50": 100.0, "ema_200": 99.0,
            "rsi_14": 55.0, "atr_14": 2.0,
        }
        with patch("bot.build_signal", return_value=expected) as engine:
            result = bot.make_signal(
                primary, ticker="AAPL", secondary_ohlc=secondary
            )
        engine.assert_called_once_with(
            primary, ticker="AAPL", secondary_close=None,
            secondary_ohlc=secondary,
        )
        self.assertEqual(result["status"], "VALID")
        self.assertAlmostEqual(result["stop_pct"], 0.05)

    def test_dashboard_scan_fetches_secondary_and_passes_shared_engine(self):
        source = Path(__file__).resolve().parents[1].joinpath("app.py").read_text()
        tree = ast.parse(source)
        calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                calls.append((node.func.id, node))
        self.assertTrue(any(name == "load_secondary_prices" for name, _ in calls))
        shared_calls = [
            node for name, node in calls
            if name == "make_signal"
            and any(keyword.arg == "secondary_ohlc" for keyword in node.keywords)
        ]
        self.assertTrue(shared_calls, "dashboard must route independent OHLC into shared signal engine")

    def test_portfolio_valuation_requires_independent_ohlc_reconciliation(self):
        state = {
            "cash": 0.0,
            "positions": {"AAPL": {"quantity": 1.0}},
        }
        broker = bot.PaperBroker(state)
        prices = pd.DataFrame({"Close": [100.0]}, index=[pd.Timestamp("2025-06-02")])
        with patch("bot.load_prices", return_value=prices):
            with patch("bot.load_secondary_prices", side_effect=DataRejected("missing second feed")):
                with patch("bot.reconcile_ohlc", side_effect=DataRejected("feeds do not reconcile")):
                    with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                        broker.equity()

    def test_portfolio_valuation_reconciles_both_feeds_before_marking(self):
        state = {
            "cash": 5.0,
            "positions": {"AAPL": {"quantity": 2.0}},
        }
        broker = bot.PaperBroker(state)
        prices = pd.DataFrame({"Close": [100.0]}, index=[pd.Timestamp("2025-06-02")])
        secondary = prices.copy()
        with patch("bot.load_prices", return_value=prices):
            with patch("bot.load_secondary_prices", return_value=secondary):
                with patch("bot.reconcile_ohlc") as reconcile:
                    with patch("bot.price_in_gbp", return_value=75.0):
                        self.assertAlmostEqual(broker.equity(), 155.0)
        reconcile.assert_called_once_with(prices, secondary, ticker="AAPL")

    def test_usd_conversion_uses_exact_dated_external_rate(self):
        with patch("bot.yf.Ticker") as ticker:
            ticker.return_value.fast_info = {"currency": "USD"}
            with patch("bot.fetch_dated_usd_gbp_rate", return_value=0.75) as fx:
                converted = bot.price_in_gbp("MSFT", 200.0, pd.Timestamp("2025-06-02"))
        fx.assert_called_once_with(pd.Timestamp("2025-06-02"))
        self.assertAlmostEqual(converted, 150.0)

    def test_usd_conversion_rejects_missing_date_without_fetching_fx(self):
        with patch("bot.yf.Ticker") as ticker:
            ticker.return_value.fast_info = {"currency": "USD"}
            with patch("bot.fetch_dated_usd_gbp_rate") as fx:
                with self.assertRaisesRegex(bot.DataRejected, "dated FX session required"):
                    bot.price_in_gbp("MSFT", 200.0, None)
        fx.assert_not_called()


if __name__ == "__main__":
    unittest.main()
