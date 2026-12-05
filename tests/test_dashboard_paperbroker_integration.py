"""Integration checks using the real PaperBroker behind dashboard execution."""
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bot import PaperBroker
from research.dashboard_execution import process_dashboard_session


def fresh_state():
    return {
        "starting_cash": 50.0,
        "cash": 50.0,
        "positions": {},
        "trades": [],
        "day_start_equity": 50.0,
        "day": str(date.today()),
        "peak_equity": 50.0,
        "locked": False,
        "processed_candles": {},
    }


class DashboardPaperBrokerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.state = fresh_state()
        self.broker = PaperBroker(self.state)
        self.signal_buy = {
            "signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02,
            "reason": "test prior-close BUY",
        }

    def test_dashboard_buy_updates_real_broker_and_persisted_cash_ledger(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )

        self.assertIn("MSFT", self.state["positions"])
        position = self.state["positions"]["MSFT"]
        self.assertGreater(position["quantity"], 0)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertAlmostEqual(
            self.state["cash"] + position["cost"], 50.0, places=8
        )
        self.assertEqual(
            self.state["processed_candles"]["MSFT|2026-12-03"], True
        )
        self.assertIn("Paper buy opened", result["action"])

    def test_dashboard_strategy_exit_reconciles_real_cash_fees_and_trade_history(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )
            position = self.state["positions"]["MSFT"]
            before_cash = self.broker.cash
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-04",
                {"open": 10.25, "high": 10.4, "low": 10.1, "close": 10.3},
                {**self.signal_buy, "signal": "SELL"},
            )

        self.assertNotIn("MSFT", self.state["positions"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], 10.25, places=4)
        self.assertAlmostEqual(trade["quantity"], position["quantity"], places=6)
        self.assertGreater(self.broker.cash, before_cash)
        self.assertIn("Paper sell", result["action"])
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-04"])


    def test_concurrent_entries_cannot_spend_the_same_paper_cash_twice(self):
        state = fresh_state()
        broker = PaperBroker(state)
        barrier = Barrier(2)

        def enter(ticker):
            barrier.wait(timeout=5)
            return broker.buy(ticker, 40.0, 0.10)

        with patch("bot._risk_sized_quantity", return_value=0.9), patch(
            "bot.load_prices", return_value=pd.DataFrame({"Close": [40.0]})
        ), patch("bot.price_in_gbp", return_value=40.0):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(enter, ("MSFT", "AAPL")))

        self.assertEqual(sum(bool(result) for result in results), 1)
        self.assertEqual(len(state["positions"]), 1)
        total_position_cost = sum(p["cost"] for p in state["positions"].values())
        self.assertGreaterEqual(broker.cash, 0.0)
        self.assertAlmostEqual(broker.cash, state["cash"], places=12)
        self.assertLessEqual(total_position_cost, 50.0)
        self.assertAlmostEqual(broker.cash + total_position_cost, 50.0, places=8)

    def test_many_concurrent_ticker_entries_preserve_one_cash_ledger(self):
        state = fresh_state()
        broker = PaperBroker(state)
        tickers = [f"ASSET{i:02d}" for i in range(20)]
        barrier = Barrier(len(tickers))

        def enter(ticker):
            barrier.wait(timeout=10)
            return broker.buy(ticker, 10.0, 0.10)

        with patch("bot._risk_sized_quantity", return_value=0.9), patch(
            "bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})
        ), patch("bot.price_in_gbp", return_value=10.0):
            with ThreadPoolExecutor(max_workers=len(tickers)) as pool:
                results = list(pool.map(enter, tickers))

        successful = sum(bool(result) for result in results)
        total_cost = sum(position["cost"] for position in state["positions"].values())
        self.assertEqual(successful, len(state["positions"]))
        self.assertGreater(successful, 0)
        self.assertLessEqual(successful, len(tickers))
        self.assertGreaterEqual(broker.cash, 0.0)
        self.assertAlmostEqual(broker.cash, state["cash"], places=12)
        self.assertAlmostEqual(broker.cash + total_cost, 50.0, places=8)
        self.assertEqual(len(state["trades"]), 0)

    def test_concurrent_entries_all_respect_an_active_risk_lock(self):
        state = fresh_state()
        state["locked"] = True
        broker = PaperBroker(state)
        tickers = [f"ASSET{i:02d}" for i in range(20)]
        barrier = Barrier(len(tickers))

        def enter(ticker):
            barrier.wait(timeout=10)
            return broker.buy(ticker, 10.0, 0.10)

        with patch("bot._risk_sized_quantity") as sizing, patch(
            "bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})
        ), patch("bot.price_in_gbp", return_value=10.0):
            with ThreadPoolExecutor(max_workers=len(tickers)) as pool:
                results = list(pool.map(enter, tickers))

        self.assertFalse(any(results))
        sizing.assert_not_called()
        self.assertEqual(state["positions"], {})
        self.assertEqual(state["trades"], [])
        self.assertEqual(broker.cash, 50.0)
        self.assertEqual(state["cash"], 50.0)
        self.assertTrue(state["locked"])

    def test_multiple_tickers_share_one_real_cash_and_position_ledger(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            first = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )
            second = process_dashboard_session(
                self.broker, self.state, "AAPL", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )

        self.assertIn("MSFT", self.state["positions"])
        self.assertIn("AAPL", self.state["positions"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertLess(self.broker.cash, 50.0)
        self.assertEqual(len(self.state["positions"]), 2)
        self.assertIn("Paper buy opened", first["action"])
        self.assertIn("Paper buy opened", second["action"])

    def test_real_broker_risk_lock_blocks_dashboard_entry_without_ledger_mutation(self):
        self.state["locked"] = True
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )

        self.assertEqual(result["action"], "Buy blocked by risk/cash limits")
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])
        self.assertEqual(self.broker.cash, 50.0)
        self.assertTrue(self.state["locked"])
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-03"])

    def test_tiny_balance_entry_rejects_even_sub_nanopound_overspend(self):
        tiny_cash = 1e-12
        state = fresh_state()
        state.update({
            "starting_cash": tiny_cash, "cash": tiny_cash,
            "day_start_equity": tiny_cash, "peak_equity": tiny_cash,
        })
        broker = PaperBroker(state)
        before_positions = dict(broker.positions)
        before_trades = list(state["trades"])
        # Simulate a sizing result that exceeds available cash by less than
        # the old 1e-9 tolerance. It must not be silently clamped to zero.
        with patch("bot._risk_sized_quantity", return_value=1.0005e-12):
            self.assertFalse(broker.buy("MSFT", 1.0, 0.10))
        self.assertEqual(broker.cash, tiny_cash)
        self.assertEqual(state["cash"], tiny_cash)
        self.assertEqual(broker.positions, before_positions)
        self.assertEqual(state["trades"], before_trades)

    def test_tiny_balance_fee_aware_sizing_never_creates_negative_cash(self):
        tiny_cash = 1e-6
        state = fresh_state()
        state.update({
            "starting_cash": tiny_cash, "cash": tiny_cash,
            "day_start_equity": tiny_cash, "peak_equity": tiny_cash,
        })
        broker = PaperBroker(state)
        result = broker.buy("MSFT", 1.0, 0.10)
        if result:
            position = state["positions"]["MSFT"]
            self.assertGreater(position["cost"], 0)
            self.assertGreaterEqual(broker.cash, 0.0)
            self.assertAlmostEqual(
                broker.cash + position["cost"], tiny_cash, places=15
            )
        else:
            self.assertEqual(broker.cash, tiny_cash)
            self.assertEqual(state["positions"], {})

    def test_broker_rejects_invalid_cash_ledger_before_buy_or_sell(self):
        for invalid_cash in (True, float("nan"), float("inf"), -1.0):
            with self.subTest(invalid_cash=invalid_cash):
                state = fresh_state()
                broker = PaperBroker(state)
                state["cash"] = invalid_cash
                broker.cash = invalid_cash
                before_positions = dict(broker.positions)
                before_trades = list(state["trades"])
                self.assertFalse(broker.buy("MSFT", 10.0, 0.10))
                self.assertFalse(broker.sell("MSFT", 10.0, "test"))
                self.assertEqual(broker.positions, before_positions)
                self.assertEqual(state["trades"], before_trades)
                if isinstance(invalid_cash, float) and invalid_cash != invalid_cash:
                    self.assertNotEqual(broker.cash, broker.cash)
                    self.assertNotEqual(state["cash"], state["cash"])
                else:
                    self.assertEqual(broker.cash, invalid_cash)
                    self.assertEqual(state["cash"], invalid_cash)

    def test_broker_rejects_divergent_cash_views_without_mutation(self):
        state = fresh_state()
        broker = PaperBroker(state)
        state["cash"] = 49.0
        before_positions = dict(broker.positions)
        before_trades = list(state["trades"])
        self.assertFalse(broker.buy("MSFT", 10.0, 0.10))
        self.assertFalse(broker.sell("MSFT", 10.0, "test"))
        self.assertEqual(broker.positions, before_positions)
        self.assertEqual(state["trades"], before_trades)
        self.assertEqual(broker.cash, 50.0)
        self.assertEqual(state["cash"], 49.0)

    def test_tiny_cash_ledger_divergence_is_not_hidden_by_absolute_tolerance(self):
        state = fresh_state()
        state.update({
            "starting_cash": 1e-12, "cash": 1.5e-12,
            "day_start_equity": 1e-12, "peak_equity": 1e-12,
        })
        broker = PaperBroker(state)
        broker.cash = 1e-12
        self.assertFalse(broker._cash_ledger_valid())
        self.assertFalse(broker.buy("MSFT", 1.0, 0.10))
        self.assertEqual(broker.cash, 1e-12)
        self.assertEqual(state["cash"], 1.5e-12)
        self.assertEqual(state["positions"], {})

    def test_equity_rejects_corrupt_cash_before_risk_sizing(self):
        for invalid_cash in (True, float("nan"), float("inf"), -1.0):
            with self.subTest(invalid_cash=invalid_cash):
                state = fresh_state()
                broker = PaperBroker(state)
                broker.cash = invalid_cash
                with self.assertRaises(RuntimeError):
                    broker.equity()
                self.assertEqual(state["positions"], {})
                self.assertEqual(state["trades"], [])

    def test_equity_rejects_corrupt_position_quantity_before_risk_sizing(self):
        for invalid_quantity in (True, float("nan"), float("inf"), 0.0, -1.0):
            with self.subTest(invalid_quantity=invalid_quantity):
                state = fresh_state()
                state["positions"]["MSFT"] = {
                    "quantity": invalid_quantity, "entry": 10.0, "cost": 10.0,
                    "stop": 9.0, "high_water": 10.0,
                }
                broker = PaperBroker(state)
                before_cash = broker.cash
                before_positions = {k: dict(v) for k, v in broker.positions.items()}
                with self.assertRaises(RuntimeError):
                    broker.equity()
                self.assertEqual(broker.cash, before_cash)
                self.assertEqual(broker.positions, before_positions)
                self.assertEqual(state["trades"], [])

    def test_rejected_real_broker_exit_rolls_back_session_and_keeps_position(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )
            original_cash = self.broker.cash
            original_position = dict(self.state["positions"]["MSFT"])
            self.state["trades"] = "corrupt-ledger"
            with self.assertRaises(RuntimeError):
                process_dashboard_session(
                    self.broker, self.state, "MSFT", "2026-12-04",
                    {"open": 10.25, "high": 10.4, "low": 10.1, "close": 10.3},
                    {**self.signal_buy, "signal": "SELL"},
                )

        self.assertAlmostEqual(self.broker.cash, original_cash, places=10)
        self.assertEqual(self.state["positions"]["MSFT"], original_position)
        self.assertNotIn("MSFT|2026-12-04", self.state["processed_candles"])
        self.assertIs(self.broker.state, self.state)
        self.assertIs(self.broker.positions, self.state["positions"])


    def test_missing_session_bar_rejects_without_broker_or_idempotency_mutation(self):
        before_cash = self.broker.cash
        before_positions = {key: dict(value) for key, value in self.broker.positions.items()}
        before_trades = list(self.state["trades"])
        before_markers = dict(self.state["processed_candles"])

        # A missing exchange session is not a zero-price candle and must not
        # be silently converted into a stop fill or a processed session.
        with self.assertRaises(ValueError):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-05",
                None, self.signal_buy,
            )

        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.broker.positions, before_positions)
        self.assertEqual(self.state["trades"], before_trades)
        self.assertEqual(self.state["processed_candles"], before_markers)
        self.assertNotIn("MSFT|2026-12-05", self.state["processed_candles"])

    def test_dashboard_invalid_or_missing_ohlc_rejects_before_broker_mutation(self):
        invalid_sessions = (
            {"open": 10.0, "high": 10.5, "low": 9.5},
            {"open": 10.0, "high": 9.0, "low": 9.5, "close": 10.2},
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": float("nan")},
        )
        for index, ohlc in enumerate(invalid_sessions):
            session_date = f"2026-12-0{3 + index}"
            with self.subTest(ohlc=ohlc):
                before_cash = self.broker.cash
                before_positions = {key: dict(value) for key, value in self.broker.positions.items()}
                before_trades = list(self.state["trades"])
                with self.assertRaises(ValueError):
                    process_dashboard_session(
                        self.broker, self.state, "MSFT", session_date,
                        ohlc, self.signal_buy,
                    )
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_cash)
                self.assertEqual(self.broker.positions, before_positions)
                self.assertEqual(self.state["trades"], before_trades)
                self.assertNotIn(f"MSFT|{session_date}", self.state["processed_candles"])

    def test_duplicate_dashboard_candle_is_idempotent_even_with_malformed_signal(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
                self.signal_buy,
            )
            before_cash = self.broker.cash
            before_positions = {key: dict(value) for key, value in self.broker.positions.items()}
            before_trades = list(self.state["trades"])
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0},
                None,
            )

        self.assertEqual(result["action"], "skip_duplicate")
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.broker.positions, before_positions)
        self.assertEqual(self.state["trades"], before_trades)
        self.assertEqual(len(self.state["processed_candles"]), 1)



    def _open_position_for_exit_test(self):
        bars = pd.DataFrame({"Close": [100.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=100.0
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-03",
                {"open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0},
                self.signal_buy,
            )
        self.assertIn("MSFT", self.state["positions"])
        return float(self.state["positions"]["MSFT"]["stop"])

    def test_dashboard_gap_through_existing_stop_fills_at_session_open(self):
        stop = self._open_position_for_exit_test()
        opening = stop - 3.0
        low = stop - 5.0
        close = stop - 2.0
        bars = pd.DataFrame({"Close": [close]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=close
        ):
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-04",
                {"open": opening, "high": opening + 2.0, "low": low, "close": close},
                {**self.signal_buy, "signal": "HOLD"},
            )

        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], opening, places=6)
        self.assertIn("gap_through_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-04"])
        self.assertIn("Paper sell", result["action"])

    def test_dashboard_intraday_stop_fills_at_stop_not_session_close(self):
        stop = self._open_position_for_exit_test()
        opening = stop + 3.0
        low = stop - 1.0
        close = stop + 1.0
        bars = pd.DataFrame({"Close": [close]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=close
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-04",
                {"open": opening, "high": opening + 2.0, "low": low, "close": close},
                {**self.signal_buy, "signal": "HOLD"},
            )

        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], stop, places=6)
        self.assertIn("intraday_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-04"])

    def test_dashboard_prior_close_strategy_exit_precedes_gap_stop_and_fills_at_open(self):
        stop = self._open_position_for_exit_test()
        opening = stop - 3.0
        low = stop - 5.0
        close = stop - 2.0
        bars = pd.DataFrame({"Close": [close]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=close
        ):
            process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-04",
                {"open": opening, "high": opening + 2.0, "low": low, "close": close},
                {**self.signal_buy, "signal": "SELL"},
            )

        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], opening, places=6)
        self.assertIn("prior_close_strategy_exit", trade["reason"])
        self.assertNotIn("gap_through_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-04"])



    def test_same_session_entry_then_stop_uses_new_stop_and_reconciles_ledger(self):
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            result = process_dashboard_session(
                self.broker, self.state, "MSFT", "2026-12-05",
                {"open": 10.0, "high": 10.1, "low": 8.8, "close": 9.2},
                self.signal_buy,
            )

        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["entry"], 10.0, places=6)
        self.assertAlmostEqual(trade["exit"], 9.0, places=6)
        self.assertIn("intraday_stop", trade["reason"])
        self.assertEqual(result["action"], "Paper entry and same-session stop exit")
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=12)
        self.assertAlmostEqual(
            self.state["cash"], 50.0 + trade["pnl"], places=2
        )
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-05"])

    def test_same_session_stop_sell_rejection_rolls_back_entire_entry(self):
        bars = pd.DataFrame({"Close": [10.0]})
        before_state = {
            "cash": self.state["cash"],
            "positions": {key: dict(value) for key, value in self.state["positions"].items()},
            "trades": list(self.state["trades"]),
            "processed_candles": dict(self.state["processed_candles"]),
        }
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ), patch.object(self.broker, "sell", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "Same-session stop sell rejected"):
                process_dashboard_session(
                    self.broker, self.state, "MSFT", "2026-12-05",
                    {"open": 10.0, "high": 10.1, "low": 8.8, "close": 9.2},
                    self.signal_buy,
                )

        self.assertEqual(self.state["cash"], before_state["cash"])
        self.assertEqual(self.broker.cash, before_state["cash"])
        self.assertEqual(self.state["positions"], before_state["positions"])
        self.assertEqual(self.state["trades"], before_state["trades"])
        self.assertEqual(self.state["processed_candles"], before_state["processed_candles"])
        self.assertIs(self.broker.state, self.state)
        self.assertIs(self.broker.positions, self.state["positions"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
