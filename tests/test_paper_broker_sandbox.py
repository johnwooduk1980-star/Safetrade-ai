"""Sandbox-only PaperBroker accounting and risk regression tests.

CI trigger refreshed 2026-12-04; expanded in-memory regression suite.

All broker tests use in-memory state. No test reads or writes the repository or
production paper_state.json and none connects to a broker. The save_state
regressions explicitly redirect STATE_FILE to a temporary directory; revisioned
store tests use temporary files only.
"""
import multiprocessing
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import bot


def _paper_dashboard_restart_worker(store_path, command, results):
    """Run an isolated dashboard account action in a separate OS process."""
    from research.revisioned_json_store import RevisionedJsonStore
    from research.streamlit_state_adapter import load_session_state, save_session_state

    bot.CONFIG.update({
        "risk_per_trade": 0.01,
        "max_position_fraction": 0.20,
        "daily_loss_limit": 0.01,
        "max_drawdown": 0.05,
        "cost_per_side": 0.001,
    })
    defaults = {
        "starting_cash": 50.0,
        "cash": 50.0,
        "positions": {},
        "trades": [],
        "watchlist": ["VUSA.L"],
        "day_start_equity": 50.0,
        "day": str(date.today()),
        "peak_equity": 50.0,
        "locked": False,
    }
    store = RevisionedJsonStore(store_path)
    session = {}
    state = load_session_state(store, session, defaults)
    broker = bot.PaperBroker(state)

    if command == "open":
        if not broker.buy("VUSA.L", 10.0, 0.10):
            raise AssertionError("isolated dashboard worker could not open paper position")
        revision = save_session_state(store, session, state)
        results.put({"command": command, "revision": revision})
    elif command == "inspect":
        results.put({
            "command": command,
            "revision": session.get("_safetrade_paper_state_revision"),
            "cash": broker.cash,
            "equity": broker.equity(),
            "positions": state.get("positions"),
            "trades": state.get("trades"),
        })
    else:
        raise ValueError(f"unknown worker command: {command}")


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

    def test_broker_buy_uses_shared_fee_aware_sizing_and_exact_cost_ledger(self):
        bot.CONFIG["risk_per_trade"] = 0.01
        bot.CONFIG["max_position_fraction"] = 0.20
        price = 10.0
        stop_fraction = 0.10
        fee = bot.CONFIG["cost_per_side"]
        expected_quantity = bot._risk_sized_quantity(
            50.0, 50.0, price, price * stop_fraction, fee
        )
        self.assertTrue(self.broker.buy("VUSA.L", price, stop_fraction))
        position = self.state["positions"]["VUSA.L"]
        expected_cost = expected_quantity * price * (1 + fee)
        self.assertAlmostEqual(position["quantity"], expected_quantity, places=12)
        self.assertAlmostEqual(position["cost"], expected_cost, places=12)
        self.assertAlmostEqual(self.broker.cash, 50.0 - expected_cost, places=12)
        self.assertAlmostEqual(self.state["cash"], self.broker.cash, places=12)

    def test_tiny_fractional_sell_preserves_nonzero_quantity_in_trade_history(self):
        quantity = 1e-8
        entry = 10.0
        fee = bot.CONFIG["cost_per_side"]
        cost = quantity * entry * (1 + fee)
        self.state["cash"] = 50.0 - cost
        self.state["positions"]["VUSA.L"] = {
            "quantity": quantity,
            "entry": entry,
            "cost": cost,
            "stop": 9.0,
            "high_water": entry,
        }
        self.broker = bot.PaperBroker(self.state)

        self.assertTrue(self.broker.sell("VUSA.L", entry, "tiny fractional close"))
        self.assertEqual(len(self.state["trades"]), 1)
        self.assertEqual(self.state["trades"][0]["quantity"], quantity)
        self.assertGreater(self.state["trades"][0]["quantity"], 0.0)
        self.assertAlmostEqual(self.state["cash"], self.broker.cash, places=12)

    def test_separate_broker_instances_cannot_double_sell_shared_position(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        second_broker = bot.PaperBroker(self.state)
        start = threading.Barrier(3)
        outcomes = []
        errors = []

        def sell(broker, reason):
            try:
                start.wait(timeout=5)
                outcomes.append(broker.sell("VUSA.L", 11.0, reason))
            except BaseException as exc:
                errors.append(exc)

        first = threading.Thread(target=sell, args=(self.broker, "concurrent exit A"))
        second = threading.Thread(target=sell, args=(second_broker, "concurrent exit B"))
        first.start()
        second.start()
        start.wait(timeout=5)
        first.join(5)
        second.join(5)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(sorted(outcomes), [False, True])
        self.assertNotIn("VUSA.L", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertAlmostEqual(second_broker.cash, self.state["cash"], places=10)
        self.assertGreater(self.state["cash"], 50.0)

    def test_separate_broker_instances_serialize_shared_account_entries(self):
        second_broker = bot.PaperBroker(self.state)
        first_entered_risk = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        second_finished = threading.Event()
        outcomes = {}
        errors = []
        original_risk_check = self.broker._risk_locked

        def pause_first_risk_check(equity=None):
            first_entered_risk.set()
            if not release_first.wait(5):
                raise TimeoutError("test did not release first broker risk check")
            return original_risk_check(equity)

        def first_entry():
            try:
                outcomes["first"] = self.broker.buy("VUSA.L", 10.0, 0.10)
            except BaseException as exc:
                errors.append(exc)

        def second_entry():
            second_started.set()
            try:
                outcomes["second"] = second_broker.buy("MSFT", 10.0, 0.10)
            except BaseException as exc:
                errors.append(exc)
            finally:
                second_finished.set()

        with patch.object(self.broker, "_risk_locked", side_effect=pause_first_risk_check):
            first = threading.Thread(target=first_entry)
            second = threading.Thread(target=second_entry)
            first.start()
            self.assertTrue(first_entered_risk.wait(5))
            second.start()
            self.assertTrue(second_started.wait(5))
            # The shared lock must keep the second broker outside the ledger
            # until the first transaction has either committed or rolled back.
            self.assertFalse(second_finished.wait(0.1))
            release_first.set()
            first.join(5)
            second.join(5)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertTrue(outcomes["first"])
        # The second, different-symbol entry runs only after the first commit.
        # With the shared cash view refreshed it should size against the actual
        # remaining cash and succeed without overspending.
        self.assertTrue(outcomes["second"])
        self.assertEqual(set(self.state["positions"]), {"VUSA.L", "MSFT"})
        total_position_cost = sum(
            position["cost"] for position in self.state["positions"].values()
        )
        self.assertAlmostEqual(self.state["cash"] + total_position_cost, 50.0, places=10)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertAlmostEqual(second_broker.cash, self.state["cash"], places=10)

    def test_two_dashboard_sessions_reject_stale_save_without_lost_update(self):
        from research.revisioned_json_store import (
            ConcurrentStateUpdate, RevisionedJsonStore,
        )
        from research.streamlit_state_adapter import (
            load_session_state, save_session_state,
        )

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "dashboard-paper-state.json")
            defaults = {
                "starting_cash": 50.0, "cash": 50.0, "positions": {},
                "trades": [], "watchlist": ["VUSA.L"], "day_start_equity": 50.0,
                "day": str(date.today()), "peak_equity": 50.0, "locked": False,
            }
            first_session = {}
            second_session = {}
            first_state = load_session_state(store, first_session, defaults)
            second_state = load_session_state(store, second_session, defaults)
            # A missing store starts at revision None; the first CAS
            # upgrades it to revision one.
            self.assertIsNone(first_session["_safetrade_paper_state_revision"])
            self.assertIsNone(second_session["_safetrade_paper_state_revision"])

            first_state["cash"] = 47.5
            first_state["watchlist"] = ["VUSA.L", "MSFT"]
            self.assertEqual(save_session_state(store, first_session, first_state), 1)

            # The second browser tab still holds revision zero. Its stale
            # snapshot must not erase the first tab's committed account change.
            second_state["cash"] = 45.0
            second_state["watchlist"] = ["AAPL"]
            with self.assertRaises(ConcurrentStateUpdate):
                save_session_state(store, second_session, second_state)

            persisted, revision = store.read()
            self.assertEqual(revision, 1)
            self.assertEqual(persisted["cash"], 47.5)
            self.assertEqual(persisted["watchlist"], ["VUSA.L", "MSFT"])
            self.assertEqual(
                second_session["_safetrade_paper_state_revision"], None
            )

    def test_dashboard_account_survives_real_process_restart(self):
        from research.revisioned_json_store import RevisionedJsonStore
        from research.streamlit_state_adapter import load_session_state, save_session_state

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dashboard-paper-state.json"
            context = multiprocessing.get_context("spawn")
            results = context.Queue()
            writer = context.Process(
                target=_paper_dashboard_restart_worker,
                args=(str(path), "open", results),
            )
            writer.start()
            writer.join(15)
            if writer.is_alive():
                writer.terminate()
                writer.join()
                self.fail("dashboard writer process did not exit")
            self.assertEqual(writer.exitcode, 0)
            self.assertEqual(results.get(timeout=5), {"command": "open", "revision": 1})

            # This test process is a fresh dashboard process relative to the
            # writer: reload the persisted balance and open position via adapter.
            store = RevisionedJsonStore(path)
            defaults = {
                "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
                "watchlist": ["VUSA.L"], "day_start_equity": 50.0,
                "day": str(date.today()), "peak_equity": 50.0, "locked": False,
            }
            session = {}
            state = load_session_state(store, session, defaults)
            broker = bot.PaperBroker(state)
            self.assertLess(broker.cash, 50.0)
            self.assertIn("VUSA.L", broker.positions)
            self.assertGreater(broker.positions["VUSA.L"]["quantity"], 0)
            self.assertEqual(state["trades"], [])
            import pandas as pd
            with patch.object(bot, "load_prices", return_value=pd.DataFrame({"Close": [10.0]})), \
                    patch.object(bot, "price_in_gbp", return_value=10.0):
                marked_equity = broker.equity()
            expected_marked_equity = (
                broker.cash + broker.positions["VUSA.L"]["quantity"] * 10.0
            )
            self.assertAlmostEqual(marked_equity, expected_marked_equity, places=10)

            self.assertTrue(broker.sell("VUSA.L", 11.0, "restart verification exit"))
            revision = save_session_state(store, session, state)
            self.assertEqual(revision, 2)

            # A second, newly spawned process must see the closed position,
            # reconciled cash and exactly one durable trade-history record.
            inspector = context.Process(
                target=_paper_dashboard_restart_worker,
                args=(str(path), "inspect", results),
            )
            inspector.start()
            inspector.join(15)
            if inspector.is_alive():
                inspector.terminate()
                inspector.join()
                self.fail("dashboard inspection process did not exit")
            self.assertEqual(inspector.exitcode, 0)
            recovered = results.get(timeout=5)
            self.assertEqual(recovered["command"], "inspect")
            self.assertEqual(recovered["revision"], 2)
            self.assertEqual(recovered["positions"], {})
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertGreater(recovered["cash"], 50.0)
            self.assertAlmostEqual(recovered["equity"], recovered["cash"], places=10)
            self.assertEqual(
                recovered["trades"][0]["reason"], "restart verification exit"
            )

    def test_restart_after_committed_buy_does_not_duplicate_entry(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            _, revision = store.read()
            self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
            store.compare_and_swap(revision, self.state)

            recovered, recovered_revision = store.read()
            restarted_broker = bot.PaperBroker(recovered)
            cash_after_first_entry = restarted_broker.cash
            original_position = dict(recovered["positions"]["VUSA.L"])

            # Simulates a process/UI restart after the buy was committed but
            # before the scan response was rendered to the user.
            self.assertFalse(restarted_broker.buy("VUSA.L", 10.5, 0.10))
            self.assertEqual(recovered["positions"]["VUSA.L"], original_position)
            self.assertAlmostEqual(restarted_broker.cash, cash_after_first_entry)
            self.assertEqual(recovered_revision, 1)

    def test_restart_after_committed_sell_does_not_duplicate_exit(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "paper-state.json")
            _, revision = store.read()
            self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
            revision = store.compare_and_swap(revision, self.state)

            self.assertTrue(self.broker.sell("VUSA.L", 11.0, "synthetic exit"))
            revision = store.compare_and_swap(revision, self.state)
            cash_after_exit = self.broker.cash
            trades_after_exit = list(self.state["trades"])

            # Simulates restart after the sell is durable but before the
            # dashboard has shown its result.
            recovered, recovered_revision = store.read()
            restarted_broker = bot.PaperBroker(recovered)
            self.assertFalse(restarted_broker.sell("VUSA.L", 12.0, "duplicate exit"))
            self.assertAlmostEqual(restarted_broker.cash, cash_after_exit)
            self.assertEqual(recovered["trades"], trades_after_exit)
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertEqual(recovered_revision, revision)

    def test_sell_reconciles_cash_and_realised_trade_pnl(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        p=self.state["positions"]["VUSA.L"]
        expected=(p["quantity"]*11.0*(1-bot.CONFIG["cost_per_side"]))-p["cost"]
        self.assertTrue(self.broker.sell("VUSA.L",11.0,"synthetic exit"))
        self.assertNotIn("VUSA.L",self.state["positions"])
        self.assertAlmostEqual(self.broker.cash,50.0+expected,places=8)
        self.assertAlmostEqual(self.state["trades"][-1]["pnl"],round(expected,2),places=2)

    def test_exit_fee_rounding_reconciles_exact_cash_and_trade(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = dict(self.state["positions"]["VUSA.L"])
        exit_price = 10.123456
        expected_proceeds = position["quantity"] * exit_price * (1 - bot.CONFIG["cost_per_side"])
        expected_pnl = expected_proceeds - position["cost"]
        self.assertTrue(self.broker.sell("VUSA.L", exit_price, "rounding regression"))
        self.assertAlmostEqual(self.broker.cash, 50.0 - position["cost"] + expected_proceeds, places=10)
        self.assertAlmostEqual(self.state["trades"][-1]["pnl"], round(expected_pnl, 2), places=2)
        self.assertEqual(self.state["trades"][-1]["exit"], round(exit_price, 4))

    def test_stale_daily_lock_resets_on_new_day_without_erasing_peak(self):
        self.state["day"] = "1900-01-01"
        self.state["locked"] = True
        self.state["peak_equity"] = 50.0
        self.assertFalse(self.broker._risk_locked())
        self.assertFalse(self.state["locked"])
        self.assertEqual(self.state["day"], str(date.today()))
        self.assertEqual(self.state["day_start_equity"], 50.0)
        self.assertEqual(self.state["peak_equity"], 50.0)

    def test_peak_drawdown_lock_survives_day_rollover(self):
        self.state["day"] = "1900-01-01"
        self.state["locked"] = False
        self.state["peak_equity"] = 60.0
        self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])
        self.assertEqual(self.state["peak_equity"], 60.0)
        self.assertEqual(self.state["day_start_equity"], 50.0)

    def test_missing_position_price_blocks_buy_without_ledger_mutation(self):
        self.state["positions"]["EXISTING"] = {
            "quantity": 1.0, "entry": 10.0, "cost": 10.0,
            "stop": 9.0, "high_water": 10.0,
        }
        self.state["cash"] = self.broker.cash = 40.0
        before_positions = {key: dict(value) for key, value in self.state["positions"].items()}
        before_trades = list(self.state["trades"])
        with patch.object(bot, "load_prices", side_effect=ValueError("synthetic missing quote")):
            with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                self.broker.buy("VUSA.L", 10.0, 0.10)
        self.assertEqual(self.state["positions"], before_positions)
        self.assertEqual(self.broker.cash, 40.0)
        self.assertEqual(self.state["cash"], 40.0)
        self.assertEqual(self.state["trades"], before_trades)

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


    def test_buy_rejects_nonpositive_and_nonfinite_prices_and_stops(self):
        for price,stop in [(0.0,0.10),(-1.0,0.10),(float("nan"),0.10),
                           (float("inf"),0.10),(10.0,0.0),(10.0,-0.1),
                           (10.0,1.0),(10.0,float("nan"))]:
            with self.subTest(price=price,stop=stop):
                self.assertFalse(self.broker.buy("VUSA.L",price,stop))
                self.assertEqual(self.state["positions"],{})
                self.assertAlmostEqual(self.broker.cash,50.0,places=8)

    def test_insufficient_cash_blocks_entry_without_ledger_change(self):
        self.state["cash"]=0.01
        self.broker.cash=0.01
        self.assertFalse(self.broker.buy("VUSA.L",10.0,0.10))
        self.assertEqual(self.state["positions"],{})
        self.assertAlmostEqual(self.broker.cash,0.01,places=8)

    def test_duplicate_buy_is_rejected_without_changing_position(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        original=dict(self.state["positions"]["VUSA.L"])
        cash=self.broker.cash
        self.assertFalse(self.broker.buy("VUSA.L",10.5,0.10))
        self.assertEqual(self.state["positions"]["VUSA.L"],original)
        self.assertAlmostEqual(self.broker.cash,cash,places=8)

    def test_repeated_sell_does_not_change_cash_twice(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        self.assertTrue(self.broker.sell("VUSA.L",11.0,"first exit"))
        cash=self.broker.cash
        self.assertFalse(self.broker.sell("VUSA.L",12.0,"duplicate exit"))
        self.assertAlmostEqual(self.broker.cash,cash,places=8)
        self.assertEqual(len(self.state["trades"]),1)

    def test_invalid_sell_price_is_rejected_without_mutating_position(self):
        # A fresh broker gives each invalid quote an independent ledger.
        # This also avoids accidentally testing a stale positions alias.
        for price in [0.0, -1.0, float("nan"), float("inf")]:
            with self.subTest(price=price):
                state = {
                    "starting_cash": 50.0, "cash": 50.0, "positions": {},
                    "trades": [], "watchlist": ["VUSA.L"],
                    "day_start_equity": 50.0, "day": str(date.today()),
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
                original = dict(state["positions"]["VUSA.L"])
                cash_before = broker.cash
                trades_before = list(state["trades"])
                self.assertFalse(broker.sell("VUSA.L", price, "invalid price"))
                self.assertEqual(state["positions"]["VUSA.L"], original)
                self.assertEqual(broker.cash, cash_before)
                self.assertEqual(state["cash"], cash_before)
                self.assertEqual(state["trades"], trades_before)

    def test_sell_rejects_boolean_position_numbers_without_mutation(self):
        # bool is a subclass of int in Python; persisted ledger fields must
        # reject it rather than silently treating True as 1.0.
        for field in ("quantity", "entry", "cost"):
            with self.subTest(field=field):
                self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
                position = self.state["positions"]["VUSA.L"]
                position[field] = True
                before_position = dict(position)
                before_cash = self.broker.cash
                before_trades = list(self.state["trades"])

                self.assertFalse(self.broker.sell("VUSA.L", 11.0, "boolean ledger test"))
                self.assertEqual(self.state["positions"]["VUSA.L"], before_position)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["trades"], before_trades)

                self.state["positions"].clear()
                self.broker.cash = 50.0
                self.state["cash"] = 50.0
                self.state["trades"] = []

    def test_invalid_sell_fee_config_preserves_ledger(self):
        for fee in [-0.01, 1.0, float("nan"), float("inf")]:
            with self.subTest(fee=fee):
                bot.CONFIG["cost_per_side"] = 0.001
                self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
                original=dict(self.state["positions"]["VUSA.L"])
                cash=self.broker.cash
                bot.CONFIG["cost_per_side"] = fee
                self.assertFalse(self.broker.sell("VUSA.L",11.0,"invalid fee"))
                self.assertEqual(self.state["positions"]["VUSA.L"],original)
                self.assertAlmostEqual(self.broker.cash,cash,places=8)
                self.assertEqual(self.state["trades"],[])
                self.state["positions"].clear()
                self.broker.cash=50.0
                self.state["cash"]=50.0
                bot.CONFIG["cost_per_side"]=0.001

    def test_malformed_position_fields_preserve_ledger(self):
        malformed = [
            None,
            1,
            "corrupt-position",
            [],
            {"entry":10.0,"cost":10.0},
            {"quantity":0.0,"entry":10.0,"cost":10.0},
            {"quantity":-1.0,"entry":10.0,"cost":10.0},
            {"quantity":float("nan"),"entry":10.0,"cost":10.0},
            {"quantity":1.0,"entry":float("inf"),"cost":10.0},
            {"quantity":1.0,"entry":10.0,"cost":-1.0},
        ]
        for position in malformed:
            with self.subTest(position=position):
                self.state["positions"].clear()
                self.state["positions"]["VUSA.L"] = position
                self.broker.positions = self.state["positions"]
                self.broker.cash=40.0
                self.state["cash"]=40.0
                before = position.copy() if isinstance(position, (dict, list)) else position
                self.assertFalse(self.broker.sell("VUSA.L",11.0,"malformed position"))
                self.assertEqual(self.state["positions"]["VUSA.L"],before)
                self.assertAlmostEqual(self.broker.cash,40.0,places=8)
                self.assertEqual(self.state["trades"],[])

    def test_boolean_sell_price_is_rejected_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        original=dict(self.state["positions"]["VUSA.L"])
        cash=self.broker.cash
        self.assertFalse(self.broker.sell("VUSA.L",True,"boolean price"))
        self.assertEqual(self.state["positions"]["VUSA.L"],original)
        self.assertAlmostEqual(self.broker.cash,cash,places=8)
        self.assertEqual(self.state["trades"],[])

    def test_malformed_trade_history_blocks_sell_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
        original=dict(self.state["positions"]["VUSA.L"])
        cash=self.broker.cash
        self.state["trades"]="corrupt"
        self.assertFalse(self.broker.sell("VUSA.L",11.0,"corrupt history"))
        self.assertEqual(self.state["positions"]["VUSA.L"],original)
        self.assertAlmostEqual(self.broker.cash,cash,places=8)
        self.assertEqual(self.state["trades"],"corrupt")


    def test_buy_rejects_boolean_and_malformed_inputs_without_mutation(self):
        invalid = [
            (True, 0.10), (10.0, True), (None, 0.10), (10.0, None),
            ("not-a-price", 0.10), (10.0, "not-a-stop"),
            (float("nan"), 0.10), (float("inf"), 0.10),
        ]
        for price, stop in invalid:
            with self.subTest(price=price, stop=stop):
                before_cash = self.broker.cash
                before_state_cash = self.state["cash"]
                before_positions = dict(self.state["positions"])
                before_locked = self.state["locked"]
                self.assertFalse(self.broker.buy("VUSA.L", price, stop))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_state_cash)
                self.assertEqual(self.state["locked"], before_locked)

    def test_buy_rejects_invalid_fee_config_without_mutation(self):
        for fee in [-0.01, 1.0, float("nan"), float("inf"), None, True]:
            with self.subTest(fee=fee):
                bot.CONFIG["cost_per_side"] = fee
                before_cash = self.broker.cash
                before_state_cash = self.state["cash"]
                before_positions = dict(self.state["positions"])
                before_locked = self.state["locked"]
                self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_state_cash)
                self.assertEqual(self.state["locked"], before_locked)
                bot.CONFIG["cost_per_side"] = 0.001

    def test_buy_rejects_invalid_risk_and_allocation_config_without_mutation(self):
        for key, value in [
            ("risk_per_trade", float("nan")),
            ("risk_per_trade", float("inf")),
            ("risk_per_trade", -0.01),
            ("max_position_fraction", float("nan")),
            ("max_position_fraction", float("inf")),
            ("max_position_fraction", 0.0),
        ]:
            with self.subTest(key=key, value=value):
                bot.CONFIG["risk_per_trade"] = 0.005
                bot.CONFIG["max_position_fraction"] = 0.20
                bot.CONFIG[key] = value
                before_cash = self.broker.cash
                before_positions = dict(self.state["positions"])
                self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_cash)


    def test_shared_sizing_rejects_boolean_and_malformed_inputs(self):
        invalid = [
            (True, 50.0, 10.0, 1.0, 0.001),
            (50.0, False, 10.0, 1.0, 0.001),
            (50.0, 50.0, True, 1.0, 0.001),
            (50.0, 50.0, 10.0, False, 0.001),
            (50.0, 50.0, 10.0, 1.0, True),
            (None, 50.0, 10.0, 1.0, 0.001),
            ("bad", 50.0, 10.0, 1.0, 0.001),
        ]
        for args in invalid:
            with self.subTest(args=args):
                self.assertEqual(bot._risk_sized_quantity(*args), 0.0)

    def test_shared_sizing_rejects_boolean_risk_configuration(self):
        for key in ("risk_per_trade", "max_position_fraction"):
            with self.subTest(key=key):
                bot.CONFIG[key] = True
                self.assertEqual(
                    bot._risk_sized_quantity(50.0, 50.0, 10.0, 1.0, 0.001),
                    0.0,
                )
                bot.CONFIG["risk_per_trade"] = 0.005
                bot.CONFIG["max_position_fraction"] = 0.20


    def test_trailing_stop_rejects_invalid_inputs_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        p = self.state["positions"]["VUSA.L"]
        for price, atr in [
            (True, 0.02), (10.5, True), (None, 0.02), (10.5, None),
            (float("nan"), 0.02), (10.5, float("inf")), (10.5, 0.0),
        ]:
            with self.subTest(price=price, atr=atr):
                before = dict(p)
                self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", price, atr))
                self.assertEqual(p, before)

    def test_trailing_stop_rejects_corrupt_position_without_mutation(self):
        corrupt_positions = [
            {"entry": 10.0, "stop": 9.0, "high_water": float("nan")},
            {"entry": 10.0, "stop": float("inf"), "high_water": 10.0},
            {"entry": True, "stop": 9.0, "high_water": 10.0},
            {"entry": 10.0, "stop": 0.0, "high_water": 10.0},
            "corrupt",
        ]
        for position in corrupt_positions:
            with self.subTest(position=position):
                self.state["positions"] = {"VUSA.L": position}
                self.broker.positions = self.state["positions"]
                before = dict(position) if isinstance(position, dict) else position
                self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", 11.0, 0.02))
                current = self.state["positions"]["VUSA.L"]
                self.assertEqual(current, before)

    def test_trailing_stop_only_ratchets_up(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        p = self.state["positions"]["VUSA.L"]
        original_stop = p["stop"]
        raised = self.broker.update_trailing_stop("VUSA.L", 12.0, 0.02)
        self.assertGreaterEqual(raised, original_stop)
        high_water = p["high_water"]
        self.broker.update_trailing_stop("VUSA.L", 11.0, 0.02)
        self.assertEqual(p["high_water"], high_water)
        self.assertGreaterEqual(p["stop"], raised)


    def test_constructor_rejects_invalid_cash_without_mutating_state(self):
        for cash in (True, None, "bad", float("nan"), float("inf"), -0.01):
            with self.subTest(cash=cash):
                state = {"cash": cash, "positions": {}}
                before = dict(state)
                with self.assertRaises(ValueError):
                    bot.PaperBroker(state)
                self.assertEqual(state, before)

    def test_constructor_rejects_invalid_positions_container(self):
        for positions in (None, [], "bad"):
            with self.subTest(positions=positions):
                state = {"cash": 50.0, "positions": positions}
                before = dict(state)
                with self.assertRaises(ValueError):
                    bot.PaperBroker(state)
                self.assertEqual(state, before)


    def test_lse_currency_metadata_missing_fails_closed(self):
        with patch.object(bot.yf, "Ticker", return_value=type("T", (), {"fast_info": {}})()):
            with self.assertRaisesRegex(ValueError, "Could not determine quote currency"):
                bot.price_in_gbp("VUSA.L", 10000.0)

    def test_gbp_pence_quote_is_converted_to_pounds(self):
        with patch.object(bot.yf, "Ticker", return_value=type("T", (), {"fast_info": {"currency": "GBp"}})()):
            self.assertAlmostEqual(bot.price_in_gbp("VUSA.L", 12345.0), 123.45, places=8)

    def test_fx_rate_must_be_fresh_and_finite(self):
        import pandas as pd
        ticker = type("T", (), {"fast_info": {"currency": "USD"}})()
        with patch.object(bot.yf, "Ticker", return_value=ticker):
            stale = pd.DataFrame({"Close": [0.79]}, index=[pd.Timestamp.now().normalize() - pd.Timedelta(days=10)])
            with patch.object(bot.yf, "download", return_value=stale):
                with self.assertRaisesRegex(ValueError, "stale or future-dated"):
                    bot.price_in_gbp("MSFT", 100.0)
            fresh_nan = pd.DataFrame({"Close": [float("nan")]}, index=[pd.Timestamp.now().normalize()])
            with patch.object(bot.yf, "download", return_value=fresh_nan):
                with self.assertRaisesRegex(ValueError, "no valid closing rate"):
                    bot.price_in_gbp("MSFT", 100.0)
            fresh_inf = pd.DataFrame({"Close": [float("inf")]}, index=[pd.Timestamp.now().normalize()])
            with patch.object(bot.yf, "download", return_value=fresh_inf):
                with self.assertRaisesRegex(ValueError, "Invalid foreign-exchange rate"):
                    bot.price_in_gbp("MSFT", 100.0)


    def test_load_prices_rejects_inconsistent_ohlc(self):
        import pandas as pd
        index = pd.date_range("2025-01-01", periods=220, freq="B")
        valid = pd.DataFrame({
            "Open": 100.0, "High": 102.0, "Low": 99.0, "Close": 101.0,
        }, index=index)
        invalid = valid.copy()
        invalid.iloc[-1, invalid.columns.get_loc("High")] = 98.0
        with patch.object(bot.yf, "download", return_value=invalid):
            with self.assertRaisesRegex(ValueError, "inconsistent OHLC"):
                bot.load_prices("VUSA.L")

    def test_load_prices_rejects_nonfinite_ohlc(self):
        import pandas as pd
        index = pd.date_range("2025-01-01", periods=220, freq="B")
        invalid = pd.DataFrame({
            "Open": 100.0, "High": 102.0, "Low": 99.0, "Close": 101.0,
        }, index=index)
        invalid.iloc[-1, invalid.columns.get_loc("Close")] = float("inf")
        with patch.object(bot.yf, "download", return_value=invalid):
            with self.assertRaisesRegex(ValueError, "non-finite or non-positive"):
                bot.load_prices("VUSA.L")

    def test_load_prices_rejects_duplicate_or_unsorted_timestamps(self):
        import pandas as pd
        index = pd.date_range("2025-01-01", periods=220, freq="B")
        valid = pd.DataFrame({
            "Open": 100.0, "High": 102.0, "Low": 99.0, "Close": 101.0,
        }, index=index)
        duplicate = valid.copy()
        duplicate.index = duplicate.index.where(duplicate.index != duplicate.index[-1], duplicate.index[-2])
        unsorted = valid.iloc[::-1]
        for frame in (duplicate, unsorted):
            with self.subTest(index=frame.index):
                with patch.object(bot.yf, "download", return_value=frame):
                    with self.assertRaisesRegex(ValueError, "duplicate|not chronological"):
                        bot.load_prices("VUSA.L")


    def test_daily_loss_lock_resets_on_new_risk_date(self):
        class FixedDate:
            @staticmethod
            def today():
                return date(2026, 12, 4)
        self.state["day"] = "2026-12-03"
        self.state["locked"] = True
        self.state["day_start_equity"] = 45.0
        self.state["cash"] = 50.0
        self.broker.cash = 50.0
        with patch.object(bot, "date", FixedDate):
            self.assertFalse(self.broker._risk_locked())
        self.assertEqual(self.state["day"], "2026-12-04")
        self.assertEqual(self.state["day_start_equity"], 50.0)
        self.assertFalse(self.state["locked"])

    def test_daily_loss_lock_does_not_reset_within_same_risk_date(self):
        self.state["day"] = "2026-12-03"
        self.state["locked"] = True
        self.state["day_start_equity"] = 50.0
        with patch.object(bot, "date", type("FixedDate", (), {
            "today": staticmethod(lambda: date(2026, 12, 3))
        })):
            self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])
        self.assertEqual(self.state["day_start_equity"], 50.0)


    def test_daily_loss_lock_triggers_at_exact_configured_threshold(self):
        self.state["day"] = str(date.today())
        self.state["day_start_equity"] = 50.0
        self.state["cash"] = 49.5
        self.broker.cash = 49.5
        bot.CONFIG["daily_loss_limit"] = 0.01
        self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])

    def test_drawdown_lock_remains_after_daily_rollover(self):
        class FixedDate:
            @staticmethod
            def today():
                return date(2026, 12, 4)
        self.state["day"] = "2026-12-03"
        self.state["day_start_equity"] = 50.0
        self.state["peak_equity"] = 50.0
        self.state["cash"] = 47.0
        self.broker.cash = 47.0
        self.state["locked"] = True
        with patch.object(bot, "date", FixedDate):
            self.assertTrue(self.broker._risk_locked())
        self.assertEqual(self.state["day"], "2026-12-04")
        self.assertTrue(self.state["locked"])


    def test_save_state_atomically_writes_complete_json(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            state = {"cash": 50.0, "positions": {}, "trades": []}
            with patch.object(bot, "STATE_FILE", target):
                bot.save_state(state)
                self.assertEqual(bot.json.loads(target.read_text()), state)
                self.assertEqual(set(Path(directory).iterdir()), {target, target.with_name(target.name + ".lock")})

    def test_fx_timestamp_alignment_never_uses_future_observation(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": pd.to_datetime([
                "2026-12-01T15:00:00Z", "2026-12-01T17:00:00Z",
            ]),
            "rate": [1.30, 1.31],
        })
        result = align_fx_observations(
            pd.to_datetime(["2026-12-01T16:00:00Z"]), observations
        )
        self.assertEqual(result.loc[0, "rate"], 1.30)
        self.assertEqual(result.loc[0, "timestamp"], pd.Timestamp("2026-12-01T15:00:00Z"))

    def test_fx_timestamp_alignment_accepts_exact_timestamp(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": pd.to_datetime(["2026-12-01T15:00:00Z"]),
            "rate": [1.30],
        })
        result = align_fx_observations(
            pd.to_datetime(["2026-12-01T15:00:00Z"]), observations
        )
        self.assertEqual(result.loc[0, "rate"], 1.30)
        self.assertEqual(result.loc[0, "age"], pd.Timedelta(0))

    def test_fx_timestamp_alignment_rejects_stale_observation(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": pd.to_datetime(["2026-12-01T15:00:00Z"]),
            "rate": [1.30],
        })
        with self.assertRaisesRegex(ValueError, "sufficiently recent"):
            align_fx_observations(
                pd.to_datetime(["2026-12-05T15:00:00Z"]), observations,
                max_age="2D",
            )

    def test_fx_timestamp_alignment_rejects_naive_asset_timestamps(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": pd.to_datetime(["2026-12-01T15:00:00Z"]),
            "rate": [1.30],
        })
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            align_fx_observations(pd.to_datetime(["2026-12-01 15:00:00"]), observations)

    def test_fx_alignment_normalizes_london_and_new_york_offsets_to_utc(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": [
                pd.Timestamp("2026-03-09T10:00:00-04:00"),
                pd.Timestamp("2026-03-06T10:00:00-05:00"),
            ],
            "rate": [1.31, 1.30],
        })
        assets = pd.to_datetime([
            "2026-03-09T15:00:00+00:00",
            "2026-03-06T15:00:00+00:00",
        ])
        result = align_fx_observations(assets, observations, max_age="2h")
        self.assertEqual(result["rate"].tolist(), [1.31, 1.30])
        self.assertTrue((result["timestamp"].dt.tz is not None))
        self.assertEqual(str(result["timestamp"].dt.tz), "UTC")

    def test_fx_alignment_handles_london_and_new_york_summer_offsets(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": [
                pd.Timestamp("2026-03-30T15:00:00+01:00"),
                pd.Timestamp("2026-03-30T09:30:00-04:00"),
            ],
            "rate": [1.32, 1.33],
        })
        assets = pd.to_datetime([
            "2026-03-30T14:30:00+00:00",
            "2026-03-30T13:45:00+00:00",
        ])
        result = align_fx_observations(assets, observations, max_age="1h")
        self.assertEqual(result["rate"].tolist(), [1.32, 1.33])
        self.assertEqual(str(result["timestamp"].dt.tz), "UTC")

    def test_fx_alignment_preserves_unsorted_asset_input_order(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": pd.to_datetime([
                "2026-12-01T15:00:00Z", "2026-12-01T16:00:00Z",
            ]),
            "rate": [1.30, 1.31],
        })
        assets = pd.to_datetime([
            "2026-12-01T16:30:00Z", "2026-12-01T15:30:00Z",
        ])
        result = align_fx_observations(assets, observations)
        self.assertEqual(result["rate"].tolist(), [1.31, 1.30])
        self.assertEqual(result["asset_time"].tolist(), list(assets))

    def test_fx_timestamp_alignment_rejects_naive_fx_observations(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        observations = pd.DataFrame({
            "timestamp": [pd.Timestamp("2026-12-01 15:00:00")],
            "rate": [1.30],
        })
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            align_fx_observations(
                pd.to_datetime(["2026-12-01T16:00:00Z"]), observations
            )

    def test_fx_timestamp_alignment_rejects_duplicate_observations(self):
        import pandas as pd
        from research.fx_timestamp_alignment import align_fx_observations
        stamp = pd.Timestamp("2026-12-01T15:00:00Z")
        observations = pd.DataFrame({"timestamp": [stamp, stamp], "rate": [1.30, 1.31]})
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            align_fx_observations(pd.DatetimeIndex([stamp]), observations)

    def test_legacy_save_reports_uncertain_outcome_after_replace_directory_sync_failure(self):
        import tempfile
        from pathlib import Path
        from research.revisioned_json_store import CommitOutcomeUnknown
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            original = {"cash": 50.0, "positions": {}, "trades": []}
            replacement = {"cash": 47.0, "positions": {}, "trades": []}
            with patch.object(bot, "STATE_FILE", target):
                bot.save_state(original)
                with patch.object(
                    bot, "_fsync_parent_directory",
                    side_effect=CommitOutcomeUnknown(target, 0),
                ):
                    with self.assertRaises(CommitOutcomeUnknown):
                        bot.save_state(replacement)
                # Replacement happened before the directory sync failed.
                # Recovery must reload this visible state, never blindly retry.
                self.assertEqual(bot.json.loads(target.read_text()), replacement)
                self.assertEqual(
                    set(Path(directory).iterdir()),
                    {target, target.with_name(target.name + ".lock")},
                )

    def test_save_state_rejects_non_dictionary_without_replacing_previous_file(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            original = {"cash": 50.0, "positions": {}, "trades": []}
            with patch.object(bot, "STATE_FILE", target):
                bot.save_state(original)
                before = target.read_bytes()
                with self.assertRaisesRegex(ValueError, "dictionary"):
                    bot.save_state([{"cash": 0.0}])
                self.assertEqual(target.read_bytes(), before)
                self.assertEqual(set(Path(directory).iterdir()), {target, target.with_name(target.name + ".lock")})

    def test_save_state_replace_failure_preserves_previous_file_and_cleans_temp(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            original = {"cash": 50.0, "positions": {}, "trades": []}
            replacement = {"cash": 45.0, "positions": {}, "trades": []}
            with patch.object(bot, "STATE_FILE", target):
                bot.save_state(original)
                with patch.object(bot.os, "replace", side_effect=OSError("synthetic replace failure")):
                    with self.assertRaisesRegex(OSError, "synthetic replace failure"):
                        bot.save_state(replacement)
                self.assertEqual(bot.json.loads(target.read_text()), original)
                self.assertEqual(set(Path(directory).iterdir()), {target, target.with_name(target.name + ".lock")})

    def test_save_state_rejects_nan_without_corrupting_previous_file(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            original = {"cash": 50.0, "positions": {}}
            with patch.object(bot, "STATE_FILE", target):
                bot.save_state(original)
                with self.assertRaises(ValueError):
                    bot.save_state({"cash": float("nan"), "positions": {}})
                self.assertEqual(bot.json.loads(target.read_text()), original)
                self.assertEqual(set(Path(directory).iterdir()), {target, target.with_name(target.name + ".lock")})


    def test_risk_lock_rejects_corrupt_state_without_mutation(self):
        for key, value in [
            ("peak_equity", float("nan")),
            ("day_start_equity", True),
            ("locked", "false"),
        ]:
            with self.subTest(key=key):
                original = dict(self.state)
                self.state[key] = value
                before = dict(self.state)
                with self.assertRaises(ValueError):
                    self.broker._risk_locked()
                self.assertEqual(self.state, before)
                self.state.clear()
                self.state.update(original)

    def test_risk_lock_rejects_invalid_limits_without_mutation(self):
        for key, value in [
            ("daily_loss_limit", float("inf")),
            ("max_drawdown", -0.01),
            ("daily_loss_limit", True),
        ]:
            with self.subTest(key=key, value=value):
                original_state = dict(self.state)
                original_config = bot.CONFIG[key]
                bot.CONFIG[key] = value
                try:
                    with self.assertRaises(ValueError):
                        self.broker._risk_locked()
                    self.assertEqual(self.state, original_state)
                finally:
                    bot.CONFIG[key] = original_config


    def test_completed_daily_candles_rejects_unmapped_exchange(self):
        import pandas as pd
        frame = pd.DataFrame(
            {"Close": [100.0]},
            index=pd.to_datetime(["2026-12-04"]),
        )
        with self.assertRaisesRegex(ValueError, "No verified exchange-calendar mapping"):
            bot._completed_daily_candles(
                frame, "UNKNOWN.X", now="2026-12-07T20:00:00Z"
            )

    def test_completed_daily_candles_excludes_in_progress_london_bar(self):
        frame = bot.pd.DataFrame(
            {"Close": [100.0, 101.0]},
            index=bot.pd.to_datetime(["2026-12-04", "2026-12-07"]),
        )
        result = bot._completed_daily_candles(
            frame, "VUSA.L", now="2026-12-07T15:00:00Z"
        )
        self.assertEqual([x.date().isoformat() for x in result.index], ["2026-12-04"])

    def test_completed_daily_candles_respects_us_market_holiday(self):
        frame = bot.pd.DataFrame(
            {"Close": [100.0, 101.0]},
            index=bot.pd.to_datetime(["2026-11-25", "2026-11-26"]),
        )
        result = bot._completed_daily_candles(
            frame, "MSFT", now="2026-11-26T20:00:00Z"
        )
        self.assertEqual([x.date().isoformat() for x in result.index], ["2026-11-25"])

    def test_completed_daily_candles_rejects_history_over_one_session_stale(self):
        frame = bot.pd.DataFrame(
            {"Close": [100.0]},
            index=bot.pd.to_datetime(["2026-12-03"]),
        )
        with self.assertRaisesRegex(ValueError, "stale by 2 completed sessions"):
            bot._completed_daily_candles(
                frame, "MSFT", now="2026-12-07T22:00:00Z"
            )


    def test_sell_rejects_boolean_and_malformed_prices_without_mutation(self):
        for price in [True, None, "bad"]:
            with self.subTest(price=price):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 50.0
                self.broker.cash = 50.0
                self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
                original = dict(self.state["positions"]["VUSA.L"])
                cash = self.broker.cash
                self.assertFalse(self.broker.sell("VUSA.L", price, "bad price"))
                self.assertEqual(self.state["positions"]["VUSA.L"], original)
                self.assertEqual(self.broker.cash, cash)
                self.assertEqual(self.state["trades"], [])

    def test_round_trip_fee_and_cash_ledger_reconcile_to_cent(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = self.state["positions"]["VUSA.L"]
        quantity = position["quantity"]
        entry_cost = position["cost"]
        expected_exit_proceeds = quantity * 12.345 * (1 - bot.CONFIG["cost_per_side"])
        expected_pnl = expected_exit_proceeds - entry_cost
        self.assertTrue(self.broker.sell("VUSA.L", 12.345, "rounding regression"))
        self.assertAlmostEqual(self.broker.cash, 50.0 + expected_pnl, places=8)
        self.assertAlmostEqual(self.state["trades"][-1]["pnl"], round(expected_pnl, 2), places=2)
        self.assertAlmostEqual(self.broker.cash, round(self.broker.cash, 2), places=2)

    def test_repeated_fractional_round_trips_reconcile_every_ledger_transaction(self):
        starting_cash = self.broker.cash
        realised_pnl = 0.0
        for cycle in range(20):
            with self.subTest(cycle=cycle, phase="buy"):
                price = 10.0 + cycle * 0.001
                self.assertTrue(self.broker.buy("VUSA.L", price, 0.10))
                position = dict(self.state["positions"]["VUSA.L"])
                self.assertGreater(position["quantity"], 0)
                self.assertNotEqual(position["quantity"], round(position["quantity"]))
                self.assertAlmostEqual(self.state["cash"], self.broker.cash, places=12)
                self.assertAlmostEqual(
                    self.broker.cash + sum(p["cost"] for p in self.state["positions"].values()),
                    starting_cash + realised_pnl, places=8,
                )
            with self.subTest(cycle=cycle, phase="sell"):
                exit_price = price * 1.02
                proceeds = position["quantity"] * exit_price * (1 - bot.CONFIG["cost_per_side"])
                cycle_pnl = proceeds - position["cost"]
                self.assertTrue(self.broker.sell("VUSA.L", exit_price, "fractional stress cycle"))
                realised_pnl += cycle_pnl
                self.assertNotIn("VUSA.L", self.state["positions"])
                self.assertEqual(len(self.state["trades"]), cycle + 1)
                self.assertAlmostEqual(self.state["cash"], self.broker.cash, places=12)
                self.assertAlmostEqual(self.broker.cash, starting_cash + realised_pnl, places=8)
                # Trade-history P&L is intentionally rounded to cents for
                # display; cash retains full execution precision. Bound the
                # cumulative display-rounding difference, rather than treating
                # rounded history as the authoritative cash ledger.
                displayed_pnl = sum(float(t["pnl"]) for t in self.state["trades"])
                self.assertLessEqual(
                    abs(self.broker.cash - starting_cash - displayed_pnl),
                    0.005 * len(self.state["trades"]) + 1e-8,
                )
                self.assertAlmostEqual(
                    self.broker.cash + sum(p["cost"] for p in self.state["positions"].values()),
                    starting_cash + realised_pnl, places=8,
                )

    def test_sub_pound_equity_uses_true_percentage_for_daily_and_peak_locks(self):
        # A £0.50 account losing 1.5% must breach a 1% daily limit. Flooring
        # the denominator at £1 incorrectly reports only a 0.75% loss.
        self.state["day_start_equity"] = 0.50
        self.state["peak_equity"] = 0.50
        self.state["cash"] = 0.4925
        self.broker.cash = 0.4925
        with patch.object(self.broker, "equity", return_value=0.4925):
            self.assertTrue(self.broker._risk_locked())

        # Independently verify the peak-to-trough guard at the same balance.
        self.state["day"] = str(date.today())
        self.state["day_start_equity"] = 0.50
        self.state["peak_equity"] = 0.50
        self.state["locked"] = False
        bot.CONFIG["daily_loss_limit"] = 0.05
        bot.CONFIG["max_drawdown"] = 0.01
        with patch.object(self.broker, "equity", return_value=0.4925):
            self.assertTrue(self.broker._risk_locked())

    def test_daily_lock_resets_on_new_day_but_peak_drawdown_is_retained(self):
        self.state["day_start_equity"] = 50.0
        self.state["cash"] = 49.4
        self.broker.cash = 49.4
        self.assertTrue(self.broker._risk_locked())
        previous_peak = self.state["peak_equity"]
        with patch.object(bot, "date") as mocked_date:
            mocked_date.today.return_value = date.fromisoformat("2026-12-04")
            self.state["day"] = "2026-12-03"
            self.state["day_start_equity"] = 50.0
            self.state["cash"] = 50.0
            self.broker.cash = 50.0
            # The date rollover may clear the daily lock, but must not erase
            # the historical peak used by the independent drawdown guard.
            self.state["peak_equity"] = previous_peak
            locked = self.broker._risk_locked()
        self.assertFalse(locked)
        self.assertEqual(self.state["peak_equity"], previous_peak)

    def test_missing_market_price_blocks_new_buy_when_existing_holding_cannot_be_valued(self):
        self.state["positions"]["AAPL"] = {
            "quantity": 1.0, "entry": 10.0, "cost": 10.01,
            "stop": 9.0, "high_water": 10.0,
        }
        before = {
            "cash": self.state["cash"],
            "positions": {key: dict(value) for key, value in self.state["positions"].items()},
            "trades": list(self.state["trades"]),
            "locked": self.state["locked"],
        }
        with patch.object(bot, "load_prices", side_effect=ValueError("synthetic feed outage")):
            with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                self.broker.buy("VUSA.L", 10.0, 0.10)
        self.assertEqual(self.state["cash"], before["cash"])
        self.assertEqual(self.state["positions"], before["positions"])
        self.assertEqual(self.state["trades"], before["trades"])
        self.assertEqual(self.state["locked"], before["locked"])
        self.assertEqual(self.broker.cash, 50.0)

    def test_sell_rejects_zero_negative_nan_and_infinite_prices_without_mutation(self):
        for price in [0, -0.01, float("nan"), float("inf"), float("-inf")]:
            with self.subTest(price=price):
                state = {
                    "starting_cash": 50.0, "cash": 50.0, "positions": {},
                    "trades": [], "watchlist": ["VUSA.L"],
                    "day_start_equity": 50.0, "day": str(date.today()),
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
                position_before = dict(state["positions"]["VUSA.L"])
                cash_before = broker.cash
                trades_before = list(state["trades"])
                self.assertFalse(broker.sell("VUSA.L", price, "invalid quote"))
                self.assertEqual(state["positions"]["VUSA.L"], position_before)
                self.assertEqual(broker.cash, cash_before)
                self.assertEqual(state["cash"], cash_before)
                self.assertEqual(state["trades"], trades_before)


    def test_sell_rejects_non_string_reason_without_mutation(self):
        for reason in [None, object(), {"unexpected": "mapping"}, "", "   "]:
            with self.subTest(reason_type=type(reason).__name__):
                state = {
                    "starting_cash": 50.0, "cash": 50.0, "positions": {},
                    "trades": [], "watchlist": ["VUSA.L"],
                    "day_start_equity": 50.0, "day": str(date.today()),
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
                position_before = dict(state["positions"]["VUSA.L"])
                cash_before = broker.cash
                trades_before = list(state["trades"])
                self.assertFalse(broker.sell("VUSA.L", 11.0, reason))
                self.assertEqual(state["positions"]["VUSA.L"], position_before)
                self.assertEqual(broker.cash, cash_before)
                self.assertEqual(state["cash"], cash_before)
                self.assertEqual(state["trades"], trades_before)



    def test_valid_trade_history_round_trips_and_blocks_duplicate_sell_after_restart(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-paper-state.json")
            _, revision = store.read()
            self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
            revision = store.compare_and_swap(revision, self.state)
            self.assertTrue(self.broker.sell("VUSA.L", 11.0, "validated exit"))
            revision = store.compare_and_swap(revision, self.state)

            recovered, recovered_revision = store.read()
            restarted = bot.PaperBroker(recovered)
            cash_after_recovery = restarted.cash
            self.assertEqual(recovered["trades"][-1]["reason"], "validated exit")
            self.assertFalse(restarted.sell("VUSA.L", 12.0, "duplicate after restart"))
            self.assertEqual(restarted.cash, cash_after_recovery)
            self.assertEqual(len(recovered["trades"]), 1)
            self.assertEqual(recovered_revision, revision)

    def test_revisioned_store_rejects_nonserialisable_state_without_replacing_valid_snapshot(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-paper-state.json")
            revision = store.compare_and_swap(None, {"cash": 50.0, "trades": []})
            original_bytes = store.path.read_bytes()
            with self.assertRaises((TypeError, ValueError)):
                store.compare_and_swap(revision, {"cash": 49.0, "trades": [object()]})
            self.assertEqual(store.path.read_bytes(), original_bytes)
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered, {"cash": 50.0, "trades": []})
            self.assertEqual(recovered_revision, revision)

    def test_revisioned_store_rejects_stale_snapshot_without_overwriting_newer_state(self):
        from research.revisioned_json_store import RevisionedJsonStore, ConcurrentStateUpdate

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-paper-state.json")
            stale_state, stale_revision = store.read()
            first_revision = store.compare_and_swap(stale_revision, {"cash": 50.0})
            newer_revision = store.compare_and_swap(first_revision, {"cash": 49.0})
            with self.assertRaises(ConcurrentStateUpdate):
                store.compare_and_swap(first_revision, {"cash": 48.0})
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered, {"cash": 49.0})
            self.assertEqual(recovered_revision, newer_revision)

    def test_revisioned_store_rejects_corrupt_envelope_without_rewriting_it(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "research-paper-state.json"
            corrupt = b'{"_store_revision": 0, "_store_state": {"cash": 50.0}}'
            path.write_bytes(corrupt)
            store = RevisionedJsonStore(path)
            with self.assertRaisesRegex(ValueError, "malformed"):
                store.read()
            self.assertEqual(path.read_bytes(), corrupt)



    def test_legacy_save_refuses_to_overwrite_revisioned_state_envelope(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "paper_state.json"
            store = RevisionedJsonStore(target)
            revision = store.compare_and_swap(None, {"cash": 50.0, "positions": {}, "trades": []})
            original_bytes = target.read_bytes()
            with patch.object(bot, "STATE_FILE", target):
                with self.assertRaisesRegex(RuntimeError, "revisioned paper account"):
                    bot.save_state({"cash": 1.0, "positions": {}, "trades": []})
            self.assertEqual(target.read_bytes(), original_bytes)
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered["cash"], 50.0)
            self.assertEqual(recovered_revision, revision)



    def test_revisioned_store_replace_failure_preserves_last_committed_snapshot(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research-paper-state.json"
            store = RevisionedJsonStore(target)
            revision = store.compare_and_swap(None, {"cash": 50.0, "positions": {}})
            original_bytes = target.read_bytes()
            with patch("research.revisioned_json_store.os.replace", side_effect=OSError("synthetic replace failure")):
                with self.assertRaisesRegex(OSError, "synthetic replace failure"):
                    store.compare_and_swap(revision, {"cash": 49.0, "positions": {}})
            self.assertEqual(target.read_bytes(), original_bytes)
            self.assertEqual(
                {path.name for path in Path(directory).iterdir()},
                {target.name, target.name + ".lock"},
            )
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered, {"cash": 50.0, "positions": {}})
            self.assertEqual(recovered_revision, revision)

    def test_concurrent_revisioned_updates_allow_only_one_writer_from_same_revision(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from research.revisioned_json_store import RevisionedJsonStore, ConcurrentStateUpdate

        with tempfile.TemporaryDirectory() as directory:
            store = RevisionedJsonStore(Path(directory) / "research-paper-state.json")
            revision = store.compare_and_swap(None, {"cash": 50.0})
            gate = Barrier(2)

            def attempt(new_cash):
                gate.wait()
                try:
                    return ("committed", store.compare_and_swap(revision, {"cash": new_cash}))
                except ConcurrentStateUpdate:
                    return ("stale", None)

            with ThreadPoolExecutor(max_workers=2) as executor:
                outcomes = list(executor.map(attempt, (49.0, 48.0)))

            self.assertEqual(sum(result[0] == "committed" for result in outcomes), 1)
            self.assertEqual(sum(result[0] == "stale" for result in outcomes), 1)
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered_revision, revision + 1)
            self.assertIn(recovered["cash"], (48.0, 49.0))



    def test_truncated_revisioned_json_is_rejected_without_rewriting_corrupt_bytes(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research-paper-state.json"
            corrupt = b'{"_store_revision": 4, "_store_state": {"cash":'
            target.write_bytes(corrupt)
            store = RevisionedJsonStore(target)
            with self.assertRaises(Exception):
                store.read()
            self.assertEqual(target.read_bytes(), corrupt)
            with self.assertRaises(Exception):
                store.compare_and_swap(4, {"cash": 49.0})
            self.assertEqual(target.read_bytes(), corrupt)



    def test_legacy_plain_json_snapshot_upgrades_with_content_bound_revision(self):
        import json
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research-paper-state.json"
            legacy_state = {"cash": 50.0, "positions": {}, "trades": []}
            target.write_text(json.dumps(legacy_state, sort_keys=True), encoding="utf-8")
            store = RevisionedJsonStore(target)
            recovered, legacy_revision = store.read()
            self.assertEqual(recovered, legacy_state)
            self.assertTrue(str(legacy_revision).startswith("legacy:"))
            next_revision = store.compare_and_swap(legacy_revision, {"cash": 49.0, "positions": {}, "trades": []})
            self.assertEqual(next_revision, 1)
            upgraded, actual_revision = store.read()
            self.assertEqual(upgraded["cash"], 49.0)
            self.assertEqual(actual_revision, 1)

    def test_invalid_utf8_revisioned_file_is_rejected_without_rewriting_bytes(self):
        from research.revisioned_json_store import RevisionedJsonStore

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research-paper-state.json"
            corrupt = b'{"_store_revision": 1, "_store_state": {"cash": 50}}\xff'
            target.write_bytes(corrupt)
            store = RevisionedJsonStore(target)
            with self.assertRaises(UnicodeDecodeError):
                store.read()
            self.assertEqual(target.read_bytes(), corrupt)


    def test_concurrent_duplicate_buy_and_sell_allow_only_one_ledger_mutation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        buy_gate = Barrier(2)
        def attempt_buy(_):
            buy_gate.wait()
            return self.broker.buy("VUSA.L", 10.0, 0.10)

        with ThreadPoolExecutor(max_workers=2) as executor:
            buy_results = list(executor.map(attempt_buy, range(2)))

        self.assertEqual(sum(bool(result) for result in buy_results), 1)
        self.assertEqual(list(self.state["positions"]), ["VUSA.L"])
        position = dict(self.state["positions"]["VUSA.L"])
        cash_after_buy = self.broker.cash
        self.assertAlmostEqual(self.state["cash"], cash_after_buy)
        self.assertAlmostEqual(cash_after_buy + position["cost"], 50.0, places=8)

        sell_gate = Barrier(2)
        def attempt_sell(_):
            sell_gate.wait()
            return self.broker.sell("VUSA.L", 11.0, "concurrent exit")

        with ThreadPoolExecutor(max_workers=2) as executor:
            sell_results = list(executor.map(attempt_sell, range(2)))

        self.assertEqual(sum(bool(result) for result in sell_results), 1)
        self.assertNotIn("VUSA.L", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        expected_cash = cash_after_buy + position["quantity"] * 11.0 * (
            1 - bot.CONFIG["cost_per_side"]
        )
        self.assertAlmostEqual(self.broker.cash, expected_cash, places=8)
        self.assertAlmostEqual(self.state["cash"], expected_cash, places=8)


    def test_concurrent_different_symbol_buys_cannot_double_spend_cash(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        bot.CONFIG["risk_per_trade"] = 1.0
        bot.CONFIG["max_position_fraction"] = 1.0
        bot.CONFIG["cost_per_side"] = 0.0
        gate = Barrier(2)
        def attempt(ticker):
            gate.wait()
            return ticker, self.broker.buy(ticker, 10.0, 0.10)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, ("VUSA.L", "VUAG.L")))
        successful = [ticker for ticker, result in results if result]
        self.assertEqual(len(successful), 1)
        self.assertEqual(set(self.state["positions"]), set(successful))
        total_position_cost = sum(p["cost"] for p in self.state["positions"].values())
        self.assertGreaterEqual(self.broker.cash, 0.0)
        self.assertAlmostEqual(self.state["cash"], self.broker.cash, places=12)
        self.assertAlmostEqual(self.broker.cash + total_position_cost, 50.0, places=8)
        self.assertEqual(self.state["trades"], [])

    def test_invalid_sizing_config_on_day_rollover_does_not_mutate_risk_state(self):
        from copy import deepcopy

        self.state["day"] = "1900-01-01"
        self.state["day_start_equity"] = 48.0
        self.state["peak_equity"] = 55.0
        self.state["locked"] = True
        before = deepcopy(self.state)
        bot.CONFIG["risk_per_trade"] = float("nan")

        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(self.state, before)
        self.assertEqual(self.broker.cash, 50.0)
        self.assertIs(self.broker.positions, self.state["positions"])


    def test_replaced_positions_state_reference_blocks_all_broker_mutations(self):
        # Replacing state["positions"] after broker construction must not let
        # the broker mutate a detached dictionary that persistence will miss.
        original_positions = self.broker.positions
        self.state["positions"] = {}
        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(original_positions, {})
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.broker.cash, 50.0)

        # Repeat with a real open position, then replace the state reference.
        self.state["positions"] = original_positions
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position_before = dict(original_positions["VUSA.L"])
        cash_before = self.broker.cash
        self.state["positions"] = {}
        self.assertFalse(self.broker.sell("VUSA.L", 11.0, "detached ledger"))
        self.assertEqual(original_positions["VUSA.L"], position_before)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.broker.cash, cash_before)
        self.assertEqual(self.state["trades"], [])

        with self.assertRaisesRegex(RuntimeError, "positions ledger"):
            self.broker.equity()
        self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", 11.0, 0.02))
        self.assertEqual(original_positions["VUSA.L"], position_before)


    def test_concurrent_trailing_stop_updates_preserve_highest_watermark(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        gate = Barrier(2)

        def update(price):
            gate.wait()
            return self.broker.update_trailing_stop("VUSA.L", price, 0.02)

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(update, (11.0, 12.0)))

        position = self.state["positions"]["VUSA.L"]
        self.assertTrue(all(result is not None for result in results))
        self.assertAlmostEqual(position["high_water"], 12.0, places=8)
        self.assertAlmostEqual(position["stop"], 12.0 * (1 - 3.0 * 0.02), places=8)
        self.assertGreaterEqual(position["stop"], 10.0 * (1 - 0.10))

    def test_trailing_stop_update_uses_shared_broker_ledger_lock(self):
        class TrackingLock:
            def __init__(self):
                import threading
                self.lock = threading.RLock()
                self.entries = 0

            def __enter__(self):
                self.lock.acquire()
                self.entries += 1
                return self

            def __exit__(self, exc_type, exc, traceback):
                self.lock.release()

        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        tracking_lock = TrackingLock()
        self.broker._ledger_lock = tracking_lock
        self.assertIsNotNone(self.broker.update_trailing_stop("VUSA.L", 11.0, 0.02))
        self.assertEqual(tracking_lock.entries, 1)


    def test_concurrent_trailing_stop_and_sell_leave_one_consistent_closed_position(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = dict(self.state["positions"]["VUSA.L"])
        cash_after_buy = self.broker.cash
        expected_cash = cash_after_buy + position["quantity"] * 11.0 * (
            1 - bot.CONFIG["cost_per_side"]
        )
        gate = Barrier(2)

        def update_stop():
            gate.wait()
            return self.broker.update_trailing_stop("VUSA.L", 12.0, 0.02)

        def close_position():
            gate.wait()
            return self.broker.sell("VUSA.L", 11.0, "concurrent stop/exit regression")

        with ThreadPoolExecutor(max_workers=2) as executor:
            stop_future = executor.submit(update_stop)
            sell_future = executor.submit(close_position)
            stop_result = stop_future.result()
            sell_result = sell_future.result()

        self.assertTrue(sell_result)
        self.assertTrue(stop_result is None or isinstance(stop_result, float))
        self.assertNotIn("VUSA.L", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=10)
        self.assertAlmostEqual(self.broker.cash, expected_cash, places=8)


    def test_trailing_stop_refuses_mutation_when_cash_or_position_ledger_is_corrupt(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = self.state["positions"]["VUSA.L"]

        for field, value in [("quantity", float("nan")), ("cost", -1.0), ("quantity", True)]:
            with self.subTest(field=field, value=value):
                original = dict(position)
                position[field] = value
                before = dict(position)
                self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", 12.0, 0.02))
                self.assertEqual(position, before)
                position.clear()
                position.update(original)

        original = dict(position)
        self.state["cash"] = self.broker.cash + 1.0
        self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", 12.0, 0.02))
        self.assertEqual(position, original)


    def test_sell_and_trailing_stop_reject_unhashable_tickers_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = dict(self.state["positions"]["VUSA.L"])
        cash = self.broker.cash
        trades = list(self.state["trades"])

        for ticker in ([], {}, set()):
            with self.subTest(ticker_type=type(ticker).__name__):
                self.assertFalse(self.broker.sell(ticker, 11.0, "invalid ticker"))
                self.assertIsNone(self.broker.update_trailing_stop(ticker, 11.0, 0.02))
                self.assertEqual(self.state["positions"]["VUSA.L"], position)
                self.assertEqual(self.broker.cash, cash)
                self.assertEqual(self.state["cash"], cash)
                self.assertEqual(self.state["trades"], trades)


    def test_buy_rolls_back_all_ledgers_when_cash_state_write_is_interrupted(self):
        class FailOnceCashDict(dict):
            fail_cash_write = False
            def __setitem__(self, key, value):
                if key == "cash" and self.fail_cash_write:
                    self.fail_cash_write = False
                    raise RuntimeError("synthetic cash write interruption")
                return super().__setitem__(key, value)

        state = FailOnceCashDict(self.state)
        broker = bot.PaperBroker(state)
        original_cash = broker.cash
        original_positions = dict(state["positions"])
        state.fail_cash_write = True

        with self.assertRaisesRegex(RuntimeError, "cash write interruption"):
            broker.buy("MSFT", 10.0, 0.10)

        self.assertEqual(broker.cash, original_cash)
        self.assertEqual(state["cash"], original_cash)
        self.assertEqual(state["positions"], original_positions)
        self.assertNotIn("MSFT", state["positions"])
        self.assertEqual(state["trades"], [])


    def test_sell_rolls_back_cash_position_and_trade_history_when_state_write_is_interrupted(self):
        class FailOnceCashDict(dict):
            fail_cash_write = False
            def __setitem__(self, key, value):
                if key == "cash" and self.fail_cash_write:
                    self.fail_cash_write = False
                    raise RuntimeError("synthetic cash write interruption")
                return super().__setitem__(key, value)

        state = FailOnceCashDict(self.state)
        broker = bot.PaperBroker(state)
        self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
        original_cash = broker.cash
        original_position = dict(state["positions"]["VUSA.L"])
        original_trades = list(state["trades"])
        original_trades_object = state["trades"]
        state.fail_cash_write = True

        with self.assertRaisesRegex(RuntimeError, "cash write interruption"):
            broker.sell("VUSA.L", 11.0, "interrupted sell commit")

        self.assertEqual(broker.cash, original_cash)
        self.assertEqual(state["cash"], original_cash)
        self.assertEqual(state["positions"]["VUSA.L"], original_position)
        self.assertEqual(state["trades"], original_trades)
        self.assertIs(state["trades"], original_trades_object)



    def test_sell_fails_closed_on_malformed_trade_history_without_mutating_any_ledger(self):
        from copy import deepcopy

        malformed_histories = [
            [object()],
            [{"date": "2026-12-04", "ticker": "AAPL", "entry": float("nan"),
              "exit": 10.0, "quantity": 1.0, "pnl": 0.0, "reason": "legacy"}],
            [{"date": "2026-12-04", "ticker": "AAPL", "entry": 10.0,
              "exit": 11.0, "quantity": 1.0, "pnl": 1.0}],
            ["not-a-trade-row"],
        ]
        for history in malformed_histories:
            with self.subTest(history_type=type(history[0]).__name__):
                state = {
                    "cash": 50.0, "positions": {}, "trades": [],
                    "day": str(bot.date.today()), "day_start_equity": 50.0,
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("MSFT", 10.0, 0.10))
                state["trades"] = history
                before_cash = broker.cash
                before_positions = deepcopy(state["positions"])
                before_history = list(history)
                self.assertFalse(broker.sell("MSFT", 11.0, "must not commit"))
                self.assertEqual(broker.cash, before_cash)
                self.assertEqual(state["cash"], before_cash)
                self.assertEqual(state["positions"], before_positions)
                self.assertIs(state["positions"], broker.positions)
                self.assertEqual(state["trades"], before_history)
                self.assertIs(state["trades"], history)


    def test_sell_rolls_back_when_trade_history_destination_write_is_interrupted(self):
        class FailOnceTradesDict(dict):
            fail_trades_write = False
            def __setitem__(self, key, value):
                if key == "trades" and self.fail_trades_write:
                    self.fail_trades_write = False
                    raise RuntimeError("synthetic trades destination interruption")
                return super().__setitem__(key, value)

        state = FailOnceTradesDict(self.state)
        broker = bot.PaperBroker(state)
        self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
        original_cash = broker.cash
        original_position = dict(state["positions"]["VUSA.L"])
        original_trades_object = state["trades"]
        original_trades = list(original_trades_object)
        state.fail_trades_write = True

        with self.assertRaisesRegex(RuntimeError, "trades destination interruption"):
            broker.sell("VUSA.L", 11.0, "interrupted history assignment")

        self.assertEqual(broker.cash, original_cash)
        self.assertEqual(state["cash"], original_cash)
        self.assertEqual(state["positions"]["VUSA.L"], original_position)
        self.assertEqual(state["trades"], original_trades)
        self.assertIs(state["trades"], original_trades_object)


    def test_sell_rejects_malformed_price_and_reason_without_any_mutation(self):
        invalid_inputs = [
            ("not-a-price", "bad quote"),
            (None, "missing quote"),
            (11.0, ""),
            (11.0, None),
            (11.0, True),
        ]
        for price, reason in invalid_inputs:
            with self.subTest(price=price, reason=reason):
                state = {
                    "starting_cash": 50.0, "cash": 50.0, "positions": {},
                    "trades": [], "watchlist": ["VUSA.L"],
                    "day_start_equity": 50.0, "day": str(date.today()),
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
                original_position = dict(state["positions"]["VUSA.L"])
                original_cash = broker.cash
                original_trades = list(state["trades"])
                self.assertFalse(broker.sell("VUSA.L", price, reason))
                self.assertEqual(state["positions"]["VUSA.L"], original_position)
                self.assertEqual(broker.cash, original_cash)
                self.assertEqual(state["cash"], original_cash)
                self.assertEqual(state["trades"], original_trades)

    def test_sell_fee_rounding_handles_small_and_fractional_cash_values(self):
        for exit_price in (10.0001, 10.123456, 99.9999):
            with self.subTest(exit_price=exit_price):
                state = {
                    "starting_cash": 50.0, "cash": 50.0, "positions": {},
                    "trades": [], "watchlist": ["VUSA.L"],
                    "day_start_equity": 50.0, "day": str(date.today()),
                    "peak_equity": 50.0, "locked": False,
                }
                broker = bot.PaperBroker(state)
                self.assertTrue(broker.buy("VUSA.L", 10.0, 0.10))
                position = dict(state["positions"]["VUSA.L"])
                expected_proceeds = position["quantity"] * exit_price * (
                    1 - bot.CONFIG["cost_per_side"]
                )
                expected_cash = broker.cash + expected_proceeds
                self.assertTrue(broker.sell("VUSA.L", exit_price, "rounding edge"))
                self.assertAlmostEqual(broker.cash, expected_cash, places=10)
                self.assertAlmostEqual(state["cash"], expected_cash, places=10)
                self.assertEqual(len(state["trades"]), 1)


    def test_risk_lock_blocks_new_buy_but_does_not_block_risk_reducing_sell(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.state["locked"] = True
        cash_before = self.broker.cash
        self.assertTrue(self.broker.sell("VUSA.L", 9.0, "risk reduction while locked"))
        self.assertNotIn("VUSA.L", self.state["positions"])
        self.assertEqual(len(self.state["trades"]), 1)
        self.assertGreater(self.broker.cash, cash_before)
        self.assertLess(self.state["trades"][-1]["pnl"], 0)
        self.assertTrue(self.state["locked"])

    def test_active_risk_lock_survives_rejected_entry_without_state_drift(self):
        from copy import deepcopy
        self.state["locked"] = True
        before = deepcopy(self.state)
        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(self.state, before)
        self.assertTrue(self.state["locked"])
        self.assertEqual(self.broker.cash, 50.0)
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])

    def test_cash_ledger_divergence_blocks_buy_and_sell_without_mutation(self):
        from copy import deepcopy
        self.state["cash"] = 49.99
        before = deepcopy(self.state)
        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(self.state, before)
        self.assertEqual(self.broker.cash, 50.0)

        self.state["cash"] = 50.0
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.state["cash"] = self.broker.cash - 0.01
        before = deepcopy(self.state)
        cash_before = self.broker.cash
        self.assertFalse(self.broker.sell("VUSA.L", 11.0, "cash ledger mismatch"))
        self.assertEqual(self.state, before)
        self.assertEqual(self.broker.cash, cash_before)
        self.assertIn("VUSA.L", self.state["positions"])

    def test_equity_refuses_divergent_paper_cash_ledger(self):
        from copy import deepcopy

        self.state["cash"] = 49.99
        before = deepcopy(self.state)
        with self.assertRaisesRegex(RuntimeError, "cash or positions ledger is inconsistent"):
            self.broker.equity()
        self.assertEqual(self.state, before)
        self.assertEqual(self.broker.cash, 50.0)

        self.state["cash"] = 50.0
        self.broker.cash = 49.99
        before = deepcopy(self.state)
        with self.assertRaisesRegex(RuntimeError, "cash or positions ledger is inconsistent"):
            self.broker.equity()
        self.assertEqual(self.state, before)
        self.assertEqual(self.broker.cash, 49.99)

    def test_equity_snapshot_uses_shared_ledger_lock(self):
        class TrackingLock:
            entered = False

            def __enter__(self):
                self.entered = True
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                self.entered = False
                return False

        lock = TrackingLock()
        self.broker._ledger_lock = lock

        def inspect_locked_snapshot():
            self.assertTrue(lock.entered)
            return 50.0

        self.broker._equity_unlocked = inspect_locked_snapshot
        self.assertEqual(self.broker.equity(), 50.0)
        self.assertFalse(lock.entered)

    def test_zero_fee_buy_and_sell_reconcile_without_hidden_charges(self):
        bot.CONFIG["cost_per_side"] = 0.0
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = dict(self.state["positions"]["VUSA.L"])
        self.assertAlmostEqual(position["cost"], position["quantity"] * 10.0, places=10)
        cash_after_buy = self.broker.cash
        self.assertTrue(self.broker.sell("VUSA.L", 11.0, "zero-fee round trip"))
        self.assertAlmostEqual(self.broker.cash, cash_after_buy + position["quantity"] * 11.0, places=10)
        self.assertAlmostEqual(self.state["trades"][-1]["pnl"], round(position["quantity"] * 1.0, 2), places=2)

    def test_zero_cash_and_zero_equity_never_open_a_position(self):
        self.state["cash"] = 0.0
        self.state["day_start_equity"] = 1.0
        self.state["peak_equity"] = 1.0
        self.broker.cash = 0.0
        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(self.state["positions"], {})
        self.assertEqual(self.state["trades"], [])
        self.assertEqual(self.broker.cash, 0.0)

    def test_fee_inclusive_cash_ceiling_never_overspends_at_float_boundary(self):
        import math
        fee = bot.CONFIG["cost_per_side"]
        maximum_quantity = 50.0 / (10.0 * (1.0 + fee))
        just_inside_cash_limit = math.nextafter(maximum_quantity, 0.0)
        with patch("bot._risk_sized_quantity", return_value=just_inside_cash_limit):
            self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        position = self.state["positions"]["VUSA.L"]
        self.assertGreater(position["cost"], 0.0)
        self.assertGreaterEqual(self.broker.cash, 0.0)
        self.assertLessEqual(position["cost"], 50.0)
        self.assertAlmostEqual(self.broker.cash + position["cost"], 50.0, places=12)

    def test_fee_extremes_keep_sizing_finite_and_within_cash_ceiling(self):
        for fee in (0.0, 1e-12, 0.5, 0.999999):
            with self.subTest(fee=fee):
                quantity = bot._risk_sized_quantity(50.0, 50.0, 10.0, 1.0, fee)
                self.assertTrue(__import__("math").isfinite(quantity))
                self.assertGreater(quantity, 0.0)
                self.assertLessEqual(quantity * 10.0 * (1.0 + fee), 50.0 + 1e-10)

    def test_daily_loss_lock_stays_clear_just_below_threshold(self):
        self.state["day"] = str(date.today())
        self.state["day_start_equity"] = 50.0
        self.state["cash"] = 49.500001
        self.broker.cash = 49.500001
        bot.CONFIG["daily_loss_limit"] = 0.01
        self.assertFalse(self.broker._risk_locked())
        self.assertFalse(self.state["locked"])

    def test_daily_loss_lock_triggers_just_above_threshold(self):
        self.state["day"] = str(date.today())
        self.state["day_start_equity"] = 50.0
        self.state["cash"] = 49.499999
        self.broker.cash = 49.499999
        bot.CONFIG["daily_loss_limit"] = 0.01
        self.assertTrue(self.broker._risk_locked())
        self.assertTrue(self.state["locked"])

    def test_shared_sizing_respects_each_independent_quantity_ceiling(self):
        cases = [
            ("risk", 0.005, 0.20, 50.0, 10.0, 1.0),
            ("allocation", 1.0, 0.20, 50.0, 10.0, 0.01),
            ("cash", 1.0, 1.0, 0.05, 10.0, 0.01),
        ]
        for name, risk_fraction, allocation_fraction, cash, price, stop_distance in cases:
            with self.subTest(binding_limit=name):
                bot.CONFIG["risk_per_trade"] = risk_fraction
                bot.CONFIG["max_position_fraction"] = allocation_fraction
                quantity = bot._risk_sized_quantity(50.0, cash, price, stop_distance, 0.001)
                self.assertGreater(quantity, 0.0)
                risk_ceiling = (50.0 * risk_fraction) / (stop_distance + price * 0.001 + (price - stop_distance) * 0.001)
                allocation_ceiling = (50.0 * allocation_fraction) / price
                cash_ceiling = cash / (price * 1.001)
                self.assertLessEqual(quantity, risk_ceiling + 1e-12)
                self.assertLessEqual(quantity, allocation_ceiling + 1e-12)
                self.assertLessEqual(quantity, cash_ceiling + 1e-12)
                expected = min(risk_ceiling, allocation_ceiling, cash_ceiling)
                self.assertAlmostEqual(quantity, expected, places=12)

    def test_buy_uses_one_equity_snapshot_for_risk_and_position_sizing(self):
        # A second market/FX valuation is deliberately made to fail. A valid
        # entry must use the first snapshot consistently rather than mutate
        # risk metadata and then fail on a second external data read.
        with patch.object(
            self.broker, "equity",
            side_effect=[50.0, RuntimeError("unexpected second valuation")],
        ) as valuation:
            self.assertTrue(self.broker.buy("MSFT", 10.0, 0.10))
        valuation.assert_called_once_with()
        self.assertIn("MSFT", self.state["positions"])
        self.assertEqual(self.state["day_start_equity"], 50.0)
        self.assertEqual(self.state["peak_equity"], 50.0)
        self.assertAlmostEqual(self.broker.cash, self.state["cash"], places=12)


if __name__=="__main__":
    unittest.main(verbosity=2)

