"""End-to-end paper research pipeline: GBP conversion, decision, broker, persistence.

All prices are synthetic; state is confined to a temporary directory.
No production account file, external broker, or live order is used.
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

import bot
from research.daily_bar_position import evaluate_position_session
from research.revisioned_json_store import RevisionedJsonStore
from research.scan_idempotency import mark_candle_processed


class PaperScanPipelineTests(unittest.TestCase):
    def setUp(self):
        self.original_config = dict(bot.CONFIG)
        bot.CONFIG.update({
            "risk_per_trade": 0.005,
            "max_position_fraction": 0.20,
            "daily_loss_limit": 0.02,
            "max_drawdown": 0.05,
            "cost_per_side": 0.001,
            "trailing_atr_multiple": 3.0,
        })
        self.state = {
            "starting_cash": 1000.0,
            "cash": 1000.0,
            "positions": {},
            "trades": [],
            "watchlist": ["MSFT"],
            "day_start_equity": 1000.0,
            "day": str(date.today()),
            "peak_equity": 1000.0,
            "locked": False,
            "processed_candles": {},
        }

    def tearDown(self):
        bot.CONFIG.clear()
        bot.CONFIG.update(self.original_config)

    def test_usd_market_data_to_gbp_stop_exit_and_durable_restart(self):
        # A synthetic USD/GBP rate of 0.80 converts $100 to £80.
        fx = pd.DataFrame(
            {"Close": [0.80]},
            index=[pd.Timestamp.now(tz="UTC").floor("D")],
        )
        with patch.object(bot.yf, "Ticker") as ticker_factory, \
             patch.object(bot.yf, "download", return_value=fx):
            ticker_factory.return_value.fast_info = {"currency": "USD"}
            entry_gbp = bot.price_in_gbp("MSFT", 100.0)
            self.assertAlmostEqual(entry_gbp, 80.0, places=8)

        broker = bot.PaperBroker(self.state)
        self.assertTrue(broker.buy("MSFT", entry_gbp, 0.10))
        original_position = dict(self.state["positions"]["MSFT"])
        stop_gbp = float(original_position["stop"])
        self.assertAlmostEqual(stop_gbp, 72.0, places=8)

        # Convert this synthetic session's complete USD OHLC through the
        # same GBP rate before comparing it with the GBP-denominated stop.
        with patch.object(bot.yf, "Ticker") as ticker_factory, \
             patch.object(bot.yf, "download", return_value=fx):
            ticker_factory.return_value.fast_info = {"currency": "USD"}
            session = {
                "open": bot.price_in_gbp("MSFT", 99.0),
                "high": bot.price_in_gbp("MSFT", 101.0),
                "low": bot.price_in_gbp("MSFT", 88.0),
            }
        decision = evaluate_position_session(
            self.state,
            "MSFT",
            "2026-12-03",
            stop_price=stop_gbp,
            session_open=session["open"],
            session_high=session["high"],
            session_low=session["low"],
            prior_close_strategy_exit=False,
        )
        self.assertEqual(decision["action"], "exit")
        self.assertEqual(decision["reason"], "intraday_stop")
        self.assertAlmostEqual(decision["fill_price"], 72.0, places=8)

        self.assertTrue(broker.sell("MSFT", decision["fill_price"], decision["reason"]))
        mark_candle_processed(self.state, "MSFT", "2026-12-03")

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            _, revision = store.read()
            saved_revision = store.compare_and_swap(revision, self.state)
            recovered, loaded_revision = store.read()
            restarted = bot.PaperBroker(recovered)

            duplicate = evaluate_position_session(
                recovered,
                "MSFT",
                "2026-12-03",
                stop_price=stop_gbp,
                session_open=session["open"],
                session_high=session["high"],
                session_low=session["low"],
                prior_close_strategy_exit=False,
            )
            self.assertEqual(duplicate["action"], "skip_duplicate")
            self.assertFalse(restarted.sell("MSFT", 70.0, "duplicate attempt"))
            self.assertNotIn("MSFT", recovered["positions"])
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertAlmostEqual(recovered["trades"][0]["exit"], 72.0, places=8)
            self.assertEqual(loaded_revision, saved_revision)
            self.assertEqual(recovered["processed_candles"]["MSFT|2026-12-03"], True)

    def test_lse_pence_quote_is_converted_to_pounds_not_left_as_pence(self):
        with patch.object(bot.yf, "Ticker") as ticker_factory:
            ticker_factory.return_value.fast_info = {"currency": "GBp"}
            self.assertAlmostEqual(bot.price_in_gbp("VUSA.L", 10000.0), 100.0, places=8)

    def test_missing_fx_data_fails_closed(self):
        with patch.object(bot.yf, "Ticker") as ticker_factory, \
             patch.object(bot.yf, "download", return_value=pd.DataFrame()):
            ticker_factory.return_value.fast_info = {"currency": "USD"}
            with self.assertRaisesRegex(ValueError, "exchange rate"):
                bot.price_in_gbp("MSFT", 100.0)


    def test_interrupted_before_commit_recovers_old_position_and_unprocessed_candle(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            initial = {
                "cash": 40.0,
                "positions": {"MSFT": {"quantity": 1.0, "entry": 10.0}},
                "trades": [],
                "processed_candles": {},
            }
            revision = store.compare_and_swap(None, initial)
            # Simulate an in-memory sell and candle mark, followed by process
            # termination before the durable compare-and-swap.
            interrupted = {
                "cash": 49.0,
                "positions": {},
                "trades": [{"ticker": "MSFT", "exit": 9.0}],
                "processed_candles": {"MSFT|2026-12-03": True},
            }
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered, initial)
            self.assertEqual(recovered_revision, revision)
            self.assertIn("MSFT", recovered["positions"])
            self.assertNotIn("MSFT|2026-12-03", recovered["processed_candles"])
            self.assertNotEqual(interrupted, recovered)

    def test_commit_persists_trade_and_processed_candle_as_one_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            initial = {
                "cash": 40.0,
                "positions": {"MSFT": {"quantity": 1.0, "entry": 10.0}},
                "trades": [],
                "processed_candles": {},
            }
            revision = store.compare_and_swap(None, initial)
            committed = {
                "cash": 49.0,
                "positions": {},
                "trades": [{"ticker": "MSFT", "exit": 9.0}],
                "processed_candles": {"MSFT|2026-12-03": True},
            }
            next_revision = store.compare_and_swap(revision, committed)
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered_revision, next_revision)
            self.assertEqual(recovered, committed)
            self.assertNotIn("MSFT", recovered["positions"])
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertTrue(recovered["processed_candles"]["MSFT|2026-12-03"])

    def test_stale_commit_cannot_persist_trade_without_its_candle_marker(self):
        from research.revisioned_json_store import ConcurrentStateUpdate
        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            initial = {
                "cash": 40.0,
                "positions": {"MSFT": {"quantity": 1.0, "entry": 10.0}},
                "trades": [],
                "processed_candles": {},
            }
            stale_revision = store.compare_and_swap(None, initial)
            newer = dict(initial)
            newer["cash"] = 41.0
            current_revision = store.compare_and_swap(stale_revision, newer)
            stale_trade = {
                "cash": 49.0,
                "positions": {},
                "trades": [{"ticker": "MSFT", "exit": 9.0}],
                "processed_candles": {"MSFT|2026-12-03": True},
            }
            with self.assertRaises(ConcurrentStateUpdate):
                store.compare_and_swap(stale_revision, stale_trade)
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered_revision, current_revision)
            self.assertEqual(recovered, newer)
            self.assertIn("MSFT", recovered["positions"])
            self.assertEqual(recovered["trades"], [])
            self.assertEqual(recovered["processed_candles"], {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
