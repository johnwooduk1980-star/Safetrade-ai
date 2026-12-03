"""Sandbox-only PaperBroker accounting and risk regression tests.

CI trigger refreshed 2026-12-03; test logic unchanged.

All tests use in-memory state. They never call load_state/save_state and never
read or write paper_state.json or connect to a broker.
"""
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import bot

class PaperBrokerSandboxTests(unittest.TestCase):
    def setUp(self):
        self.config=dict(bot.CONFIG)
        bot.CONFIG.update({
            "risk_per_trade":0.005,
            "max_position_fraction":0.20,
            "daily_loss_limit":0.01,
            "max_drawdown":0.05,
            "cost_per_side":0.001,
            "initial_atr_multiple":2.0,
            "trailing_atr_multiple":3.0,
        })
        self.state={
            "starting_cash":50.0,"cash":50.0,"positions":{},"trades":[],
            "watchlist":["VUSA.L"],"day_start_equity":50.0,
            "day":str(date.today()),"peak_equity":50.0,"locked":False,
        }
        self.broker=bot.PaperBroker(self.state)

    def tearDown(self):
        bot.CONFIG.clear()
        bot.CONFIG.update(self.config)

    def test_buy_respects_fee_aware_risk_and_position_cap(self):
        opened=self.broker.buy("VUSA.L",10.0,0.10)
        self.assertTrue(opened)
        p=self.state["positions"]["VUSA.L"]
        self.assertGreater(p["quantity"],0)
        self.assertLessEqual(p["quantity"]*10.0,10.0+1e-9)
        self.assertAlmostEqual(self.broker.cash+p["cost"],50.0,places=8)
        self.assertAlmostEqual(p["stop"],9.0,places=8)

    def test_sell_reconciles_cash_and_realised_trade_pnl(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        p=self.state["positions"]["VUSA.L"]
        expected=(p["quantity"]*11.0*(1-bot.CONFIG["cost_per_side"]))-p["cost"]
        self.assertTrue(self.broker.sell("VUSA.L",11.0,"synthetic exit"))
        self.assertNotIn("VUSA.L",self.state["positions"])
        self.assertAlmostEqual(self.broker.cash,50.0+expected,places=8)
        self.assertAlmostEqual(self.state["trades"][-1]["pnl"],round(expected,2),places=2)

    def test_daily_loss_limit_blocks_new_entry(self):
        self.state["cash"]=49.4
        self.broker.cash=49.4
        self.state["day"]=str(date.today())
        self.state["day_start_equity"]=50.0
        self.assertFalse(self.broker.buy("VUSA.L",10.0,0.10))
        self.assertTrue(self.state["locked"])

    def test_peak_drawdown_limit_blocks_new_entry(self):
        self.state["peak_equity"]=53.0
        self.assertFalse(self.broker.buy("VUSA.L",10.0,0.10))
        self.assertTrue(self.state["locked"])

    def test_missing_position_price_blocks_equity_valuation(self):
        self.state["positions"]["VUSA.L"]={
            "quantity":1.0,"entry":10.0,"cost":10.0,"stop":9.0,"high_water":10.0
        }
        with patch.object(bot,"load_prices",side_effect=ValueError("synthetic feed outage")):
            with self.assertRaisesRegex(RuntimeError,"Equity unavailable"):
                self.broker.equity()

if __name__=="__main__":
    unittest.main(verbosity=2)
