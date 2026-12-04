"""Regression tests for position-session decision ordering."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.daily_bar_position import evaluate_position_session


class DailyBarPositionTests(unittest.TestCase):
    def evaluate(self, state=None, **overrides):
        values = {
            "stop_price": 90.0,
            "session_open": 100.0,
            "session_high": 110.0,
            "session_low": 95.0,
            "prior_close_strategy_exit": False,
        }
        values.update(overrides)
        return evaluate_position_session(
            state if state is not None else {"processed_candles": {}},
            "MSFT", "2026-12-03", **values
        )

    def test_existing_stop_used_before_any_new_trailing_reference(self):
        result = self.evaluate(session_high=120, session_low=91)
        self.assertEqual(result["action"], "hold")
        self.assertEqual(result["effective_stop"], 90)
        self.assertEqual(result["next_session_trailing_reference"], 120)

    def test_same_session_intraday_stop_uses_pre_session_stop(self):
        result = self.evaluate(session_high=120, session_low=89)
        self.assertEqual(result["reason"], "intraday_stop")
        self.assertEqual(result["fill_price"], 90)

    def test_gap_stop_uses_open(self):
        result = self.evaluate(session_open=85, session_high=88, session_low=80)
        self.assertEqual(result["reason"], "gap_through_stop")
        self.assertEqual(result["fill_price"], 85)

    def test_stop_touched_exactly_at_open_is_filled_at_open(self):
        result = self.evaluate(
            session_open=90.0, session_high=94.0, session_low=88.0
        )
        self.assertEqual(result["reason"], "gap_through_stop")
        self.assertEqual(result["fill_price"], 90.0)

    def test_strategy_exit_at_open_takes_precedence_over_intraday_stop(self):
        result = self.evaluate(
            session_open=103.0, session_high=106.0, session_low=80.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(result["reason"], "prior_close_strategy_exit")
        self.assertEqual(result["fill_price"], 103.0)

    def test_strategy_exit_flag_must_be_boolean(self):
        with self.assertRaises(ValueError):
            self.evaluate(prior_close_strategy_exit=1)

    def test_prior_close_signal_executes_at_open(self):
        result = self.evaluate(
            session_open=103, session_high=106, session_low=88,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(result["reason"], "prior_close_strategy_exit")
        self.assertEqual(result["fill_price"], 103)

    def test_duplicate_session_is_skipped(self):
        state = {"processed_candles": {"MSFT|2026-12-03": True}}
        result = self.evaluate(state)
        self.assertEqual(result["action"], "skip_duplicate")

    def test_invalid_ohlc_rejected(self):
        with self.assertRaises(ValueError):
            self.evaluate(session_high=98, session_open=100, session_low=95)

    def test_does_not_mutate_state(self):
        state = {"processed_candles": {}}
        before = {"processed_candles": {}}
        self.evaluate(state)
        self.assertEqual(state, before)


if __name__ == "__main__":
    unittest.main()
