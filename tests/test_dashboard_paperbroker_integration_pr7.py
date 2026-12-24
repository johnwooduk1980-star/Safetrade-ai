import unittest
from datetime import date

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
        self.buy_signal = {
            "signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02,
            "reason": "synthetic prior-close BUY",
        }

    def run_session(self, ticker, session, ohlc, signal):
        return process_dashboard_session(
            self.broker, self.state, ticker, session, ohlc, signal
        )

    def open_position(self):
        result = self.run_session(
            "MSFT", "2026-12-03",
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
            self.buy_signal,
        )
        self.assertIn("MSFT", self.state["positions"])
        self.assertIn("Paper buy opened", result["action"])
        return self.state["positions"]["MSFT"]["stop"]

    def test_dashboard_buy_reconciles_broker_cash_and_position_cost(self):
        result = self.run_session(
            "MSFT", "2026-12-03",
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
            self.buy_signal,
        )
        position = self.state["positions"]["MSFT"]
        self.assertGreater(position["quantity"], 0)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertAlmostEqual(self.state["cash"] + position["cost"], 50.0, places=8)
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-03"])
        self.assertIn("Paper buy opened", result["action"])

    def test_strategy_exit_reconciles_cash_fees_and_trade_history(self):
        self.open_position()
        before_cash = self.broker.cash
        result = self.run_session(
            "MSFT", "2026-12-04",
            {"open": 10.25, "high": 10.4, "low": 10.1, "close": 10.3},
            {**self.buy_signal, "signal": "SELL"},
        )
        self.assertNotIn("MSFT", self.state["positions"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], 10.25, places=4)
        self.assertGreater(self.broker.cash, before_cash)
        self.assertIn("prior_close_strategy_exit", trade["reason"])
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-04"])
        self.assertIn("Paper sell", result["action"])

    def test_execution_ledger_records_session_dates_and_itemised_fees(self):
        self.run_session(
            "MSFT", "2026-12-03",
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
            self.buy_signal,
        )
        position = self.state["positions"]["MSFT"]
        entry_gross = position["quantity"] * position["entry"]
        self.assertEqual(position["opened"], "2026-12-03")
        self.assertAlmostEqual(position["entry_gross"], entry_gross, places=10)
        self.assertAlmostEqual(position["entry_fee"], entry_gross * 0.001, places=10)

        self.run_session(
            "MSFT", "2026-12-04",
            {"open": 10.25, "high": 10.4, "low": 10.1, "close": 10.3},
            {**self.buy_signal, "signal": "SELL"},
        )
        trade = self.state["trades"][0]
        exit_gross = trade["quantity"] * trade["exit_fill_price"]
        self.assertEqual(trade["entry_date"], "2026-12-03")
        self.assertEqual(trade["exit_date"], "2026-12-04")
        self.assertEqual(trade["date"], "2026-12-04")
        self.assertEqual(len(trade["trade_id"]), 32)
        self.assertAlmostEqual(trade["entry_fee"], trade["entry_gross"] * 0.001, places=10)
        self.assertAlmostEqual(trade["exit_fee"], exit_gross * 0.001, places=10)
        self.assertAlmostEqual(trade["total_fees"], trade["entry_fee"] + trade["exit_fee"], places=10)
        self.assertAlmostEqual(trade["gross_pnl"], trade["exit_gross"] - trade["entry_gross"], places=10)
        self.assertAlmostEqual(
            trade["net_pnl"],
            trade["exit_gross"] - trade["exit_fee"] - trade["entry_gross"] - trade["entry_fee"],
            places=10,
        )
        self.assertAlmostEqual(trade["pnl"], trade["net_pnl"], places=10)

    def test_active_risk_lock_blocks_dashboard_entry_without_ledger_mutation(self):
        self.state["locked"] = True
        result = self.run_session(
            "MSFT", "2026-12-03",
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2},
            self.buy_signal,
        )
        self.assertEqual(result["action"], "Buy blocked by risk/cash limits")
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])
        self.assertEqual(self.broker.cash, 50.0)
        self.assertEqual(self.state["cash"], 50.0)
        self.assertTrue(self.state["locked"])

    def test_duplicate_dashboard_candle_is_idempotent(self):
        self.open_position()
        before_cash = self.broker.cash
        before_positions = {key: dict(value) for key, value in self.state["positions"].items()}
        before_trades = list(self.state["trades"])
        result = self.run_session(
            "MSFT", "2026-12-03",
            {"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0},
            None,
        )
        self.assertEqual(result["action"], "skip_duplicate")
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.state["positions"], before_positions)
        self.assertEqual(self.state["trades"], before_trades)
        self.assertEqual(len(self.state["processed_candles"]), 1)

    def test_overnight_gap_through_stop_fills_at_session_open(self):
        stop = self.open_position()
        opening = stop - 0.5
        result = self.run_session(
            "MSFT", "2026-12-04",
            {"open": opening, "high": opening + 0.3, "low": stop - 1.0, "close": opening + 0.1},
            {**self.buy_signal, "signal": "HOLD"},
        )
        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], opening, places=6)
        self.assertIn("gap_through_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertIn("Paper sell", result["action"])

    def test_intraday_stop_fills_at_stop_not_session_close(self):
        stop = self.open_position()
        opening = stop + 0.5
        result = self.run_session(
            "MSFT", "2026-12-04",
            {"open": opening, "high": opening + 0.3, "low": stop - 0.2, "close": stop + 0.1},
            {**self.buy_signal, "signal": "HOLD"},
        )
        self.assertNotIn("MSFT", self.state["positions"])
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], stop, places=6)
        self.assertIn("intraday_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertIn("Paper sell", result["action"])

    def test_prior_close_strategy_exit_precedes_gap_stop(self):
        stop = self.open_position()
        opening = stop - 0.5
        self.run_session(
            "MSFT", "2026-12-04",
            {"open": opening, "high": opening + 0.3, "low": stop - 1.0, "close": opening + 0.1},
            {**self.buy_signal, "signal": "SELL"},
        )
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["exit"], opening, places=6)
        self.assertIn("prior_close_strategy_exit", trade["reason"])
        self.assertNotIn("gap_through_stop", trade["reason"])
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)

    def test_same_session_entry_then_stop_reconciles_entire_ledger(self):
        result = self.run_session(
            "MSFT", "2026-12-05",
            {"open": 10.0, "high": 10.1, "low": 8.8, "close": 9.2},
            self.buy_signal,
        )
        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        trade = self.state["trades"][0]
        self.assertAlmostEqual(trade["entry"], 10.0, places=6)
        self.assertAlmostEqual(trade["exit"], 9.0, places=6)
        self.assertIn("intraday_stop", trade["reason"])
        self.assertEqual(result["action"], "Paper entry and same-session stop exit")
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=12)
        self.assertTrue(self.state["processed_candles"]["MSFT|2026-12-05"])

    def test_missing_or_invalid_ohlc_rejects_before_mutation(self):
        before_cash = self.broker.cash
        before_state = dict(self.state)
        invalid = [
            None,
            {"open": 10.0, "high": 10.5, "low": 9.5},
            {"open": 10.0, "high": 9.0, "low": 9.5, "close": 10.2},
            {"open": 10.0, "high": 10.5, "low": 9.5, "close": float("nan")},
        ]
        for index, ohlc in enumerate(invalid):
            session = f"2026-12-0{3 + index}"
            with self.subTest(ohlc=ohlc):
                with self.assertRaises(ValueError):
                    self.run_session("MSFT", session, ohlc, self.buy_signal)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_cash)
                self.assertEqual(self.state["positions"], before_state["positions"])
                self.assertEqual(self.state["trades"], before_state["trades"])
                self.assertNotIn(f"MSFT|{session}", self.state["processed_candles"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
