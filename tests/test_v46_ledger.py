import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("v45",ROOT/"scripts"/"run_v45_research.py")
v45=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v45)

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.dates=pd.date_range("2026-01-01",periods=6,freq="B")
        cols=pd.MultiIndex.from_product([v45.ASSETS,["Open","Close"]])
        self.p=pd.DataFrame(index=self.dates,columns=cols,dtype=float)
        for j,t in enumerate(v45.ASSETS):
            self.p[(t,"Open")]=100.0+j
            self.p[(t,"Close")]=100.0+j
        self.enter=pd.DataFrame(False,index=self.dates,columns=v45.ASSETS)
        self.exit=pd.DataFrame(False,index=self.dates,columns=v45.ASSETS)

    def test_close_signal_is_not_applied_to_prior_open_interval(self):
        self.enter.loc[self.dates[2],v45.ASSETS[0]]=True
        with patch.object(v45,"make_signals",return_value=(self.enter,self.exit)):
            curve,stats=v45.simulate(self.p,2,6,0.0)
        # The signal at date[2] can only affect date[3]'s open, not date[2]'s open.
        self.assertEqual(stats["rebalance_events"],1)
        self.assertGreater(stats["invested_days_pct"],0)

    def test_fee_costs_increase_with_fee_rate(self):
        self.enter.loc[self.dates[1],v45.ASSETS[0]]=True
        with patch.object(v45,"make_signals",return_value=(self.enter,self.exit)):
            _,low=v45.simulate(self.p,1,6,0.001)
            _,high=v45.simulate(self.p,1,6,0.01)
        self.assertGreater(high["trading_cost_gbp"],low["trading_cost_gbp"])

    def test_final_liquidation_clears_units(self):
        self.enter.loc[self.dates[1],v45.ASSETS[0]]=True
        with patch.object(v45,"make_signals",return_value=(self.enter,self.exit)):
            _,stats=v45.simulate(self.p,1,6,0.0025)
        self.assertTrue(stats["final_units_zero"])
        self.assertGreater(stats["final_cash_gbp"],0)

    def test_benchmark_entry_cost_is_funded_from_cash_reserve(self):
        values=v45.benchmark(self.p,1,6,0.0025)
        self.assertEqual(len(values),5)
        self.assertTrue(all(x>0 for x in values))
        self.assertLess(values[1],10000.0)


    def test_exact_open_to_open_return_and_drift_rebalance(self):
        ticker=v45.ASSETS[0]
        # Signal is known at date[1] close; it may only enter at date[2] open.
        self.enter.loc[self.dates[1],ticker]=True
        self.p[(ticker,"Open")]=100.0
        self.p.loc[self.dates[3],(ticker,"Open")]=110.0
        with patch.object(v45,"make_signals",return_value=(self.enter,self.exit)):
            curve,stats=v45.simulate(self.p,2,5,0.0)
        # £10,000 starts with £8,000 invested at date[2] open.
        # A 10% rise to date[3] open yields £10,800 equity.
        self.assertAlmostEqual(curve[1],10800.0,places=6)
        # The 10% price rise causes a real £160 drift rebalance back to 80%.
        self.assertEqual(stats["rebalance_events"],2)
        self.assertEqual(stats["trading_cost_gbp"],0.0)
        self.assertTrue(stats["final_units_zero"])

    def test_reconciliation_detects_bad_price_data(self):
        ticker=v45.ASSETS[0]
        self.enter.loc[self.dates[1],ticker]=True
        self.p.loc[self.dates[2],(ticker,"Open")]=0.0
        with patch.object(v45,"make_signals",return_value=(self.enter,self.exit)):
            with self.assertRaises(ValueError):
                v45.simulate(self.p,2,5,0.001)

if __name__=="__main__":
    unittest.main()
