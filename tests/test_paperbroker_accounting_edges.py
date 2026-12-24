"""PaperBroker cash, fee and risk-lock regression tests."""
import math
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bot  # noqa: E402


def make_state(cash=50.0):
    return {
        "starting_cash": 50.0,
        "cash": cash,
        "positions": {},
        "trades": [],
        "day_start_equity": 50.0,
        "day": str(date.today()),
        "peak_equity": 50.0,
        "locked": False,
    }


class PaperBrokerAccountingEdgeTests(unittest.TestCase):
    def setUp(self):
        self.state = make_state()
        self.broker = bot.PaperBroker(self.state)

    def test_buy_applies_entry_fee_and_fee_aware_risk_sizing(self):
        with patch.dict(bot.CONFIG, {"risk_per_trade": 0.005, "max_position_fraction": 0.20, "cost_per_side": 0.001}):
            self.assertTrue(self.broker.buy("MSFT", 10.0, 0.10))
        position = self.state["positions"]["MSFT"]
        expected_quantity = (50.0 * 0.005) / (1.0 + 10.0 * 0.001 + 9.0 * 0.001)
        self.assertAlmostEqual(position["quantity"], expected_quantity, places=12)
        self.assertAlmostEqual(position["cost"], position["quantity"] * 10.0 * 1.001, places=12)
        self.assertAlmostEqual(self.state["cash"], 50.0 - position["cost"], places=12)
        self.assertGreaterEqual(self.state["cash"], 0.0)

    def test_buy_respects_gross_position_allocation_cap(self):
        with patch.dict(bot.CONFIG, {"risk_per_trade": 0.50, "max_position_fraction": 0.20, "cost_per_side": 0.001}):
            self.assertTrue(self.broker.buy("MSFT", 10.0, 0.10))
        position = self.state["positions"]["MSFT"]
        self.assertAlmostEqual(position["quantity"] * 10.0, 10.0, places=10)
        self.assertLessEqual(position["cost"], 10.01 + 1e-10)

    def test_buy_with_tiny_cash_never_creates_negative_cash(self):
        self.state["cash"] = 0.01
        self.state["day_start_equity"] = 0.01
        self.state["peak_equity"] = 0.01
        self.broker = bot.PaperBroker(self.state)
        with patch.dict(bot.CONFIG, {"risk_per_trade": 0.005, "max_position_fraction": 0.20, "cost_per_side": 0.001}):
            self.assertTrue(self.broker.buy("MSFT", 10.0, 0.10))
        self.assertGreaterEqual(self.broker.cash, -1e-10)
        self.assertGreater(self.state["positions"]["MSFT"]["quantity"], 0)

    def test_sell_deducts_exit_fee_and_reconciles_cash_and_realised_pnl(self):
        self.state["cash"] = 29.98
        self.state["positions"]["MSFT"] = {
            "quantity": 2.0, "entry": 10.0, "cost": 20.02,
            "stop": 9.0, "high_water": 10.0,
        }
        self.broker = bot.PaperBroker(self.state)
        with patch.dict(bot.CONFIG, {"cost_per_side": 0.001}):
            self.assertTrue(self.broker.sell("MSFT", 12.0, "test exit"))
        expected_proceeds = 2.0 * 12.0 * 0.999
        self.assertAlmostEqual(self.state["cash"], 29.98 + expected_proceeds, places=12)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=12)
        self.assertNotIn("MSFT", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        self.assertAlmostEqual(self.state["trades"][0]["pnl"], round(expected_proceeds - 20.02, 2), places=2)

    def test_invalid_sell_quotes_leave_position_cash_and_history_unchanged(self):
        invalid_quotes = [0, -1, float("nan"), float("inf"), -float("inf"), True, "not-a-price"]
        for quote in invalid_quotes:
            with self.subTest(quote=quote):
                state = make_state(cash=25.0)
                state["positions"]["MSFT"] = {
                    "quantity": 2.0, "entry": 10.0, "cost": 20.02,
                    "stop": 9.0, "high_water": 10.0,
                }
                broker = bot.PaperBroker(state)
                before_position = dict(state["positions"]["MSFT"])
                before_cash = broker.cash
                before_trades = list(state["trades"])
                with patch.dict(bot.CONFIG, {"cost_per_side": 0.001}):
                    self.assertFalse(broker.sell("MSFT", quote, "invalid quote"))
                self.assertEqual(state["positions"]["MSFT"], before_position)
                self.assertEqual(broker.cash, before_cash)
                self.assertEqual(state["cash"], before_cash)
                self.assertEqual(state["trades"], before_trades)

    def test_malformed_trade_history_fails_sell_without_mutation(self):
        self.state["cash"] = 25.0
        self.state["trades"] = {}
        self.state["positions"]["MSFT"] = {
            "quantity": 2.0, "entry": 10.0, "cost": 20.02,
            "stop": 9.0, "high_water": 10.0,
        }
        self.broker = bot.PaperBroker(self.state)
        self.assertFalse(self.broker.sell("MSFT", 12.0, "ledger error"))
        self.assertIn("MSFT", self.state["positions"])
        self.assertEqual(self.broker.cash, 25.0)
        self.assertEqual(self.state["cash"], 25.0)
        self.assertEqual(self.state["trades"], {})

    def test_invalid_fee_configuration_fails_sell_without_mutation(self):
        self.state["cash"] = 25.0
        self.state["positions"]["MSFT"] = {
            "quantity": 2.0, "entry": 10.0, "cost": 20.02,
            "stop": 9.0, "high_water": 10.0,
        }
        self.broker = bot.PaperBroker(self.state)
        with patch.dict(bot.CONFIG, {"cost_per_side": 1.0}):
            self.assertFalse(self.broker.sell("MSFT", 12.0, "bad fee"))
        self.assertIn("MSFT", self.state["positions"])
        self.assertEqual(self.state["cash"], 25.0)
        self.assertEqual(self.state["trades"], [])

    def test_daily_loss_lock_triggers_at_exact_one_percent(self):
        self.state["day_start_equity"] = 50.0
        with patch.object(self.broker, "equity", return_value=49.5):
            self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])

    def test_daily_loss_just_below_one_percent_does_not_trigger(self):
        self.state["day_start_equity"] = 50.0
        with patch.object(self.broker, "equity", return_value=49.500001):
            self.assertFalse(self.broker._risk_locked())
        self.assertFalse(self.state["locked"])

    def test_drawdown_lock_triggers_at_exact_five_percent(self):
        self.state["day_start_equity"] = 95.0
        self.state["peak_equity"] = 100.0
        with patch.object(self.broker, "equity", return_value=95.0):
            self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])

    def test_risk_lock_blocks_buy_without_changing_ledger(self):
        self.state["day_start_equity"] = 50.0
        with patch.object(self.broker, "equity", return_value=49.5):
            self.assertFalse(self.broker.buy("MSFT", 10.0, 0.10))
        self.assertTrue(self.state["locked"])
        self.assertEqual(self.state["cash"], 50.0)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])

    def test_invalid_risk_baselines_fail_closed(self):
        for field, value in [
            ("day_start_equity", float("nan")),
            ("day_start_equity", float("inf")),
            ("day_start_equity", 0.0),
            ("peak_equity", float("nan")),
            ("peak_equity", -1.0),
        ]:
            with self.subTest(field=field, value=value):
                state = make_state()
                state[field] = value
                broker = bot.PaperBroker(state)
                with patch.object(broker, "equity", return_value=50.0):
                    self.assertTrue(broker._risk_locked())
                self.assertTrue(state["locked"])
                self.assertFalse(broker.buy("MSFT", 10.0, 0.10))

    def test_nonfinite_or_negative_equity_fails_closed(self):
        for equity in [float("nan"), float("inf"), -0.01]:
            with self.subTest(equity=equity):
                state = make_state()
                broker = bot.PaperBroker(state)
                with patch.object(broker, "equity", return_value=equity):
                    self.assertTrue(broker._risk_locked())
                self.assertTrue(state["locked"])
                self.assertFalse(broker.buy("MSFT", 10.0, 0.10))

    def test_existing_lock_survives_broker_reconstruction(self):
        self.state["locked"] = True
        restarted = bot.PaperBroker(self.state)
        with patch.object(restarted, "equity", return_value=50.0):
            self.assertTrue(restarted._risk_locked())
        self.assertFalse(restarted.buy("MSFT", 10.0, 0.10))
        self.assertEqual(self.state["cash"], 50.0)
        self.assertEqual(self.state["positions"], {})

    def test_missing_position_sell_is_idempotent(self):
        self.assertFalse(self.broker.sell("MSFT", 10.0, "duplicate exit"))
        self.assertEqual(self.state["cash"], 50.0)
        self.assertEqual(self.state["trades"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
