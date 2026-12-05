"""Deterministic tests for research-only daily-bar exit sequencing."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.daily_bar_execution import resolve_daily_exit


class DailyBarExecutionTests(unittest.TestCase):
    def resolve(self, **overrides):
        values = {
            "stop_price": 90.0,
            "session_open": 100.0,
            "session_low": 95.0,
            "prior_close_strategy_exit": False,
        }
        values.update(overrides)
        return resolve_daily_exit(**values)

    def test_no_exit_when_session_stays_above_stop(self):
        self.assertIsNone(self.resolve(session_low=90.01))

    def test_intraday_stop_fills_at_stop_not_close(self):
        result = self.resolve(session_low=89.0)
        self.assertEqual(result, {"reason": "intraday_stop", "fill_price": 90.0})

    def test_gap_through_stop_fills_at_open(self):
        result = self.resolve(session_open=85.0, session_low=80.0)
        self.assertEqual(result, {"reason": "gap_through_stop", "fill_price": 85.0})

    def test_prior_close_strategy_exit_fills_at_open_before_stop_logic(self):
        result = self.resolve(
            session_open=105.0,
            session_low=80.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(
            result,
            {"reason": "prior_close_strategy_exit", "fill_price": 105.0},
        )

    def test_prior_close_exit_gap_fills_at_gap_open(self):
        result = self.resolve(
            session_open=85.0,
            session_low=80.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(result["fill_price"], 85.0)

    def test_invalid_ohlc_and_boolean_values_fail_closed(self):
        for overrides in (
            {"stop_price": 0.0},
            {"session_open": float("nan")},
            {"session_low": 101.0},
            {"session_open": True},
            {"prior_close_strategy_exit": 1},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    self.resolve(**overrides)



    def test_open_exactly_at_stop_is_gap_through_stop(self):
        result = self.resolve(session_open=90.0, session_low=88.0)
        self.assertEqual(result, {"reason": "gap_through_stop", "fill_price": 90.0})

    def test_low_exactly_at_stop_is_intraday_stop(self):
        result = self.resolve(session_open=100.0, session_low=90.0)
        self.assertEqual(result, {"reason": "intraday_stop", "fill_price": 90.0})

    def test_prior_close_exit_precedence_is_explicit_when_same_bar_also_hits_stop(self):
        result = self.resolve(
            session_open=100.0, session_low=80.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(
            result,
            {"reason": "prior_close_strategy_exit", "fill_price": 100.0},
        )


    def test_open_below_stop_and_low_geometry_are_validated(self):
        result = self.resolve(session_open=89.5, session_low=88.0)
        self.assertEqual(result, {"reason": "gap_through_stop", "fill_price": 89.5})
        with self.assertRaises(ValueError):
            self.resolve(session_open=100.0, session_low=101.0)

    def test_nonfinite_and_boolean_stop_inputs_fail_closed(self):
        for value in (float("inf"), float("-inf"), float("nan"), True, 0.0, -1.0):
            with self.subTest(stop_price=value):
                with self.assertRaises(ValueError):
                    self.resolve(stop_price=value)

    def test_nonfinite_and_boolean_session_prices_fail_closed(self):
        for field in ("session_open", "session_low"):
            for value in (float("inf"), float("nan"), True, 0.0, -1.0):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        self.resolve(**{field: value})


if __name__ == "__main__":
    unittest.main()
