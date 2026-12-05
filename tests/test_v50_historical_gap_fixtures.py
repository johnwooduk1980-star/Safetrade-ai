"""V50: replay documented real SPY daily bars through the daily stop resolver.

Source: Yahoo Finance historical SPY table (raw Open/High/Low/Close columns),
March 2020. Values are kept in USD consistently; this test checks stop event
ordering and gap fill logic, not GBP conversion or strategy profitability.
"""
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.daily_bar_position import evaluate_position_session

# Date, prior close, open, high, low, close, pre-existing stop, gap percentage.
# Yahoo Finance SPY historical rows: https://finance.yahoo.com/quote/SPY/history/?period1=1577836800&period2=1609372800
# Opening-gap cross-check: https://index.dinsightlab.com/sp500-gap-days/
HISTORICAL_SPY_GAPS = [
    ("2020-03-09", 297.46, 275.30, 284.19, 273.45, 274.23, 285.00, -7.45),
    ("2020-03-12", 274.36, 256.00, 266.66, 247.68, 248.11, 260.00, -6.69),
    ("2020-03-16", 269.32, 241.18, 256.90, 237.36, 239.85, 250.00, -10.45),
]

class HistoricalMarketGapTests(unittest.TestCase):
    def test_documented_historical_spy_gaps_fill_at_executable_session_open(self):
        for row in HISTORICAL_SPY_GAPS:
            day, prior_close, opening, high, low, close, stop, expected_gap = row
            with self.subTest(day=day):
                observed_gap = (opening / prior_close - 1.0) * 100.0
                self.assertAlmostEqual(observed_gap, expected_gap, delta=0.015)
                self.assertLessEqual(opening, stop)
                self.assertLessEqual(low, opening)
                self.assertGreaterEqual(high, max(opening, low, close))
                result = evaluate_position_session(
                    {}, "SPY", day, stop_price=stop, session_open=opening,
                    session_high=high, session_low=low, prior_close_strategy_exit=False,
                )
                self.assertEqual(result["action"], "exit")
                self.assertEqual(result["reason"], "gap_through_stop")
                self.assertAlmostEqual(result["fill_price"], opening, places=8)
                self.assertLess(result["fill_price"], stop)

    def test_intraday_low_does_not_rewrite_historical_gap_open_fill(self):
        result = evaluate_position_session(
            {}, "SPY", "2020-03-16", stop_price=250.00, session_open=241.18,
            session_high=256.90, session_low=237.36, prior_close_strategy_exit=False,
        )
        self.assertEqual(result["fill_price"], 241.18)
        self.assertNotEqual(result["fill_price"], 237.36)

if __name__ == "__main__":
    unittest.main(verbosity=2)