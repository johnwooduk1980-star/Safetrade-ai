"""V50: independent fee-aware cash and realized-P&L reconciliation."""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot

class FeeReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.original = dict(bot.CONFIG)
        bot.CONFIG.update({"risk_per_trade": 0.01, "max_position_fraction": 0.20,
                           "daily_loss_limit": 0.99, "max_drawdown": 0.99})

    def tearDown(self):
        bot.CONFIG.clear()
        bot.CONFIG.update(self.original)

    def test_cash_and_pnl_reconcile_at_zero_base_and_higher_two_sided_fees(self):
        state = {"starting_cash": 1000.0, "cash": 1000.0, "positions": {},
                 "trades": [], "day_start_equity": 1000.0, "day": str(date.today()),
                 "peak_equity": 1000.0, "locked": False}
        broker = bot.PaperBroker(state)
        fees = (0.0, 0.001, 0.0025)
        exact_realized = 0.0
        with patch.object(bot, "load_prices", side_effect=lambda symbol: pd.DataFrame({"Close": [100.0]})), \\
             patch.object(bot, "price_in_gbp", side_effect=lambda symbol, price: float(price)):
            for index, fee in enumerate(fees):
                bot.CONFIG["cost_per_side"] = fee
                ticker = f"FEE_CASE_{index}"
                cash_before = broker.cash
                self.assertTrue(broker.buy(ticker, 100.0, 0.10), ticker)
                position = dict(state["positions"][ticker])
                expected_entry_debit = position["quantity"] * 100.0 * (1.0 + fee)
                self.assertAlmostEqual(cash_before - broker.cash, expected_entry_debit, places=9)
                self.assertAlmostEqual(position["cost"], expected_entry_debit, places=9)
                cash_before_exit = broker.cash
                expected_proceeds = position["quantity"] * 105.0 * (1.0 - fee)
                exact_trade_pnl = expected_proceeds - expected_entry_debit
                self.assertTrue(broker.sell(ticker, 105.0, "V50 fee reconciliation"), ticker)
                self.assertAlmostEqual(broker.cash - cash_before_exit, expected_proceeds, places=9)
                self.assertAlmostEqual(state["trades"][-1]["pnl"], round(exact_trade_pnl, 2), places=2)
                exact_realized += exact_trade_pnl
                self.assertAlmostEqual(broker.cash, state["starting_cash"] + exact_realized, places=8)
                self.assertEqual(state["positions"], {})
                self.assertGreaterEqual(broker.cash, 0.0)

if __name__ == "__main__":
    unittest.main(verbosity=2)