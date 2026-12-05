"""V49 isolated recovery, daily-bar, DST and quote-unit regressions.

Synthetic/in-memory/temporary-directory only. No production state or broker access.
"""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bot import PaperBroker, price_in_gbp
from research.daily_bar_position import evaluate_position_session
from research.dashboard_execution import process_dashboard_session
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state, save_session_state


def fresh_state():
    return {
        "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
        "day_start_equity": 50.0, "day": str(date.today()),
        "peak_equity": 50.0, "locked": False, "processed_candles": {},
    }


class DailyBarEdgeCaseTests(unittest.TestCase):
    def test_prior_close_strategy_exit_precedes_gap_and_intraday_stop(self):
        result = evaluate_position_session(
            {}, "MSFT", "2026-12-04", stop_price=90.0,
            session_open=80.0, session_high=85.0, session_low=75.0,
            prior_close_strategy_exit=True,
        )
        self.assertEqual(result["reason"], "prior_close_strategy_exit")
        self.assertEqual(result["fill_price"], 80.0)

    def test_overnight_gap_fills_at_open_not_stop(self):
        result = evaluate_position_session(
            {}, "MSFT", "2026-12-04", stop_price=90.0,
            session_open=84.0, session_high=87.0, session_low=80.0,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result["reason"], "gap_through_stop")
        self.assertEqual(result["fill_price"], 84.0)

    def test_intraday_stop_fills_at_stop(self):
        result = evaluate_position_session(
            {}, "MSFT", "2026-12-04", stop_price=90.0,
            session_open=100.0, session_high=105.0, session_low=88.0,
            prior_close_strategy_exit=False,
        )
        self.assertEqual(result["reason"], "intraday_stop")
        self.assertEqual(result["fill_price"], 90.0)

    def test_missing_or_invalid_ohlc_fails_closed(self):
        for values in (
            dict(session_open=100.0, session_high=99.0, session_low=95.0),
            dict(session_open=100.0, session_high=105.0, session_low=101.0),
            dict(session_open=float("nan"), session_high=105.0, session_low=95.0),
            dict(session_open=100.0, session_high=float("inf"), session_low=95.0),
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    evaluate_position_session(
                        {}, "MSFT", "2026-12-04", stop_price=90.0,
                        prior_close_strategy_exit=False, **values,
                    )

    def test_same_session_entry_can_hit_initial_stop_and_exit(self):
        state = fresh_state()
        broker = PaperBroker(state)
        bars = pd.DataFrame({"Close": [10.0]})
        with patch("bot.load_prices", return_value=bars), patch(
            "bot.price_in_gbp", return_value=10.0
        ):
            result = process_dashboard_session(
                broker, state, "MSFT", "2026-12-04",
                {"open": 10.0, "high": 10.2, "low": 8.5, "close": 9.0},
                {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02,
                 "reason": "synthetic same-session test"},
            )
        self.assertEqual(result["action"], "Paper entry and same-session stop exit")
        self.assertNotIn("MSFT", state["positions"])
        self.assertEqual(len(state["trades"]), 1)
        self.assertTrue(state["processed_candles"]["MSFT|2026-12-04"])
        self.assertAlmostEqual(broker.cash, state["cash"], places=10)


class RestartIdempotencyAndStaleSessionTests(unittest.TestCase):
    def test_duplicate_candle_after_restart_does_not_replay_trade_or_cash(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-state.json")
            first_session = {}
            state = load_session_state(store, first_session, fresh_state())
            broker = PaperBroker(state)
            bars = pd.DataFrame({"Close": [10.0]})
            ohlc = {"open": 10.0, "high": 10.5, "low": 9.5, "close": 10.2}
            signal = {"signal": "BUY", "stop_pct": 0.10, "atr_pct": 0.02,
                      "reason": "synthetic restart idempotency"}
            with patch("bot.load_prices", return_value=bars), patch(
                "bot.price_in_gbp", return_value=10.0
            ):
                process_dashboard_session(broker, state, "MSFT", "2026-12-04", ohlc, signal)
            save_session_state(store, first_session, state)
            committed, revision = store.read()
            cash_before = committed["cash"]
            trades_before = list(committed["trades"])

            # A new process/session reloads the committed candle marker. Duplicate
            # detection intentionally occurs before validating a now-unavailable signal.
            restarted_session = {}
            restarted = load_session_state(store, restarted_session, fresh_state())
            restarted_broker = PaperBroker(restarted)
            duplicate = process_dashboard_session(
                restarted_broker, restarted, "MSFT", "2026-12-04", ohlc, None
            )
            self.assertEqual(duplicate["action"], "skip_duplicate")
            self.assertEqual(restarted["cash"], cash_before)
            self.assertEqual(restarted["trades"], trades_before)
            self.assertEqual(store.read()[1], revision)

    def test_stale_dashboard_session_cannot_overwrite_new_trade_history(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-state.json")
            session_a, session_b = {}, {}
            state_a = load_session_state(store, session_a, fresh_state())
            state_b = load_session_state(store, session_b, fresh_state())
            state_a["cash"] = 47.0
            state_a["trades"].append({"ticker": "MSFT", "side": "BUY", "id": "trade-a"})
            save_session_state(store, session_a, state_a)
            committed_bytes = store.path.read_bytes()

            state_b["cash"] = 40.0
            state_b["trades"].append({"ticker": "AAPL", "side": "BUY", "id": "stale-trade"})
            with self.assertRaises(ConcurrentStateUpdate):
                save_session_state(store, session_b, state_b)

            final, revision = store.read()
            self.assertEqual(revision, 1)
            self.assertEqual(final["cash"], 47.0)
            self.assertEqual([trade["id"] for trade in final["trades"]], ["trade-a"])
            self.assertEqual(store.path.read_bytes(), committed_bytes)


class CalendarAndQuoteUnitTests(unittest.TestCase):
    def test_london_exchange_close_tracks_uk_daylight_saving_transition(self):
        import exchange_calendars as xcals
        calendar = xcals.get_calendar("XLON")
        winter_close = calendar.session_close(pd.Timestamp("2026-03-27"))
        summer_close = calendar.session_close(pd.Timestamp("2026-03-30"))
        self.assertEqual(winter_close.hour, 16)  # 16:30 UTC before UK clocks change
        self.assertEqual(summer_close.hour, 15)  # 15:30 UTC after UK clocks change
        self.assertEqual(winter_close.minute, 30)
        self.assertEqual(summer_close.minute, 30)

    def test_us_exchange_close_tracks_us_daylight_saving_transition(self):
        import exchange_calendars as xcals
        calendar = xcals.get_calendar("XNYS")
        winter_close = calendar.session_close(pd.Timestamp("2026-03-06"))
        summer_close = calendar.session_close(pd.Timestamp("2026-03-09"))
        self.assertEqual(winter_close.hour, 21)
        self.assertEqual(summer_close.hour, 20)

    def test_gbp_and_gbpence_quotes_are_not_confused(self):
        class FakeTicker:
            def __init__(self, currency):
                self.fast_info = {"currency": currency}
        with patch("bot.yf.Ticker", side_effect=lambda ticker: FakeTicker("GBp")):
            self.assertAlmostEqual(price_in_gbp("VUSA.L", 1234.5), 12.345)
        with patch("bot.yf.Ticker", side_effect=lambda ticker: FakeTicker("GBP")):
            self.assertAlmostEqual(price_in_gbp("TEST.L", 1234.5), 1234.5)

    def test_unsupported_quote_currency_fails_closed(self):
        class FakeTicker:
            fast_info = {"currency": "JPY"}
        with patch("bot.yf.Ticker", return_value=FakeTicker()):
            with self.assertRaisesRegex(ValueError, "Unsupported quote currency"):
                price_in_gbp("TEST", 100.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
