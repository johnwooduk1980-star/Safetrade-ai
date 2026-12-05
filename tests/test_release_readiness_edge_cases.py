"""Independent release-readiness edge cases for stops, restart-safe execution and FX time."""
import sys
from pathlib import Path
import unittest
from copy import deepcopy
from unittest.mock import patch

import pandas as pd

# Ensure root-level application modules resolve when this test is run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bot
from research.daily_bar_execution import resolve_daily_exit
from research.dashboard_execution import process_dashboard_session
from research.fx_timestamp_alignment import align_fx_observations


def account():
    return {
        "starting_cash": 50.0,
        "cash": 50.0,
        "positions": {},
        "trades": [],
        "processed_candles": {},
        "day_start_equity": 50.0,
        "day": "2026-12-04",
        "peak_equity": 50.0,
        "locked": False,
    }


class StopLossExecutionBoundaryTests(unittest.TestCase):
    def test_gap_below_stop_fills_at_open_not_stop_or_close(self):
        result = resolve_daily_exit(
            stop_price=9.0, session_open=7.5, session_low=7.0,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result, {"reason": "gap_through_stop", "fill_price": 7.5})

    def test_open_above_stop_with_intraday_touch_fills_at_stop(self):
        result = resolve_daily_exit(
            stop_price=9.0, session_open=10.0, session_low=8.9,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result, {"reason": "intraday_stop", "fill_price": 9.0})

    def test_exact_open_stop_boundary_is_gap_fill_at_open(self):
        result = resolve_daily_exit(
            stop_price=9.0, session_open=9.0, session_low=8.0,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result, {"reason": "gap_through_stop", "fill_price": 9.0})

    def test_prior_close_sell_signal_wins_over_same_session_stop_gap(self):
        result = resolve_daily_exit(
            stop_price=9.0, session_open=8.0, session_low=7.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(
            result, {"reason": "prior_close_strategy_exit", "fill_price": 8.0}
        )

    def test_paperbroker_gap_exit_reconciles_cash_fee_and_trade_ledger(self):
        state = account()
        broker = bot.PaperBroker(state)
        signal = {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02}
        with patch("bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
            position = deepcopy(state["positions"]["MSFT"])
            cash_before_exit = broker.cash
            result = process_dashboard_session(
                broker, state, "MSFT", "2026-12-05",
                {"open": 7.5, "high": 8.0, "low": 7.0, "close": 7.2},
                signal,
            )
        expected_proceeds = position["quantity"] * 7.5 * (1 - bot.CONFIG["cost_per_side"])
        self.assertEqual(result["reason"], "gap_through_stop")
        self.assertAlmostEqual(state["trades"][-1]["exit"], 7.5, places=10)
        self.assertAlmostEqual(broker.cash, cash_before_exit + expected_proceeds, places=10)
        self.assertAlmostEqual(state["cash"], broker.cash, places=10)
        self.assertAlmostEqual(state["trades"][-1]["pnl"], expected_proceeds - position["cost"], places=8)
        self.assertNotIn("MSFT", state["positions"])
        self.assertTrue(state["processed_candles"]["MSFT|2026-12-05"])

    def test_prior_close_sell_uses_next_open_even_when_open_is_below_stop(self):
        state = account()
        broker = bot.PaperBroker(state)
        with patch("bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
            result = process_dashboard_session(
                broker, state, "MSFT", "2026-12-05",
                {"open": 8.25, "high": 8.5, "low": 7.75, "close": 8.0},
                {"signal": "SELL", "stop_pct": 0.10, "atr_pct": 0.02},
            )
        self.assertEqual(result["reason"], "prior_close_strategy_exit")
        self.assertAlmostEqual(state["trades"][-1]["exit"], 8.25, places=10)

    def test_session_high_tightens_stop_only_for_the_following_session(self):
        state = account()
        broker = bot.PaperBroker(state)
        with patch("bot.load_prices", return_value=pd.DataFrame({"Close": [10.0]})), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
            first = process_dashboard_session(
                broker, state, "MSFT", "2026-12-05",
                {"open": 10.0, "high": 12.0, "low": 9.5, "close": 11.0},
                {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02},
            )
            self.assertIn("Holding", first["action"])
            self.assertEqual(state["trades"], [])
            next_stop = state["positions"]["MSFT"]["stop"]
            self.assertGreater(next_stop, 9.0)
            second = process_dashboard_session(
                broker, state, "MSFT", "2026-12-08",
                {"open": 10.0, "high": 10.5, "low": 9.8, "close": 10.1},
                {"signal": "HOLD", "stop_pct": 0.10, "atr_pct": 0.02},
            )
        self.assertEqual(second["reason"], "gap_through_stop")
        self.assertEqual(state["trades"][-1]["reason"], "gap_through_stop")
        self.assertAlmostEqual(state["trades"][-1]["exit"], 10.0, places=10)


class FxTimestampBoundaryTests(unittest.TestCase):
    def test_dst_mixed_offset_observations_never_select_future_rate(self):
        assets = pd.DatetimeIndex(["2026-03-30 09:00:00"], tz="Europe/London")
        observations = pd.DataFrame({
            "timestamp": [
                "2026-03-27T16:00:00+00:00",
                "2026-03-30T08:30:00+01:00",
                "2026-03-30T09:30:00+01:00",
            ],
            "rate": [1.27, 1.25, 1.20],
        })
        aligned = align_fx_observations(assets, observations, max_age="45min")
        self.assertEqual(float(aligned.iloc[0]["rate"]), 1.25)
        self.assertEqual(aligned.iloc[0]["timestamp"], pd.Timestamp("2026-03-30T07:30:00Z"))
        self.assertEqual(aligned.iloc[0]["age"], pd.Timedelta("30min"))

    def test_fx_observation_exactly_at_asset_timestamp_is_allowed(self):
        assets = pd.DatetimeIndex(["2026-12-07 09:00:00"], tz="Europe/London")
        observations = pd.DataFrame({
            "timestamp": ["2026-12-07T09:00:00+00:00"],
            "rate": [1.24],
        })
        aligned = align_fx_observations(assets, observations, max_age="0s")
        self.assertEqual(float(aligned.iloc[0]["rate"]), 1.24)
        self.assertEqual(aligned.iloc[0]["age"], pd.Timedelta(0))

    def test_fx_observation_after_asset_time_is_not_used(self):
        assets = pd.DatetimeIndex(["2026-12-07 09:00:00"], tz="Europe/London")
        observations = pd.DataFrame({
            "timestamp": ["2026-12-07T09:01:00+00:00"],
            "rate": [1.24],
        })
        with self.assertRaisesRegex(ValueError, "No sufficiently recent"):
            align_fx_observations(assets, observations, max_age="1D")


if __name__ == "__main__":
    unittest.main(verbosity=2)
