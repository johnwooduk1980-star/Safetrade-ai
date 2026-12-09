"""Sandbox-only PaperBroker accounting and risk regression tests.

CI trigger refreshed 2026-12-03; test logic unchanged.

All tests use in-memory state. They never call load_state/save_state and never
read or write paper_state.json or connect to a broker.
"""
import sys
import tempfile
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


    def test_equity_rejects_invalid_or_detached_position_ledger(self):
        with self.subTest(ledger="non-dictionary"):
            original = self.broker.positions
            self.broker.positions = []
            with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                self.broker.equity()
            self.broker.positions = original
        with self.subTest(ledger="detached"):
            self.state["positions"] = {}
            with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                self.broker.equity()

    def test_equity_rejects_corrupt_runtime_cash_and_overflow(self):
        import pandas as pd
        for cash in (True, -1.0, float("nan"), float("inf"), "broken"):
            with self.subTest(cash=repr(cash)):
                self.broker.cash = cash
                with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                    self.broker.equity()
        self.broker.cash = 50.0
        self.state["positions"]["VUSA.L"] = {
            "quantity": 1e308, "entry": 1.0, "cost": 1.0,
            "stop": 0.9, "high_water": 1.0,
        }
        with patch.object(bot, "load_prices", return_value=pd.DataFrame({"Close": [1e308]})):
            with patch.object(bot, "price_in_gbp", return_value=1e308):
                with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                    self.broker.equity()

    def test_equity_rejects_corrupt_position_records_and_quantities(self):
        import pandas as pd
        invalid_positions = [
            [], None,
        ]
        for malformed in invalid_positions:
            with self.subTest(position=repr(malformed)):
                self.state["positions"]["VUSA.L"] = malformed
                with patch.object(bot, "load_prices", return_value=pd.DataFrame({"Close": [10.0]})):
                    with patch.object(bot, "price_in_gbp", return_value=10.0):
                        with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
                            self.broker.equity()
        for quantity in (True, False, 0, -1, None, "broken", float("nan"), float("inf"), float("-inf")):
            with self.subTest(quantity=repr(quantity)):
                self.state["positions"]["VUSA.L"] = {
                    "quantity": quantity, "entry": 10.0, "cost": 10.0,
                    "stop": 9.0, "high_water": 10.0,
                }
                with patch.object(bot, "load_prices", return_value=pd.DataFrame({"Close": [10.0]})):
                    with patch.object(bot, "price_in_gbp", return_value=10.0):
                        with self.assertRaisesRegex(RuntimeError, "Equity unavailable"):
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

    def test_sell_rejects_malformed_ticker_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        original = dict(self.state["positions"]["VUSA.L"])
        cash = self.broker.cash
        for ticker in (None, [], {}, "", "   "):
            with self.subTest(ticker=ticker):
                self.assertFalse(self.broker.sell(ticker, 11.0, "invalid ticker"))
                self.assertEqual(self.state["positions"]["VUSA.L"], original)
                self.assertAlmostEqual(self.broker.cash, cash, places=8)
                self.assertEqual(self.state["trades"], [])

    def test_sell_rejects_non_string_reason_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        original = dict(self.state["positions"]["VUSA.L"])
        cash = self.broker.cash
        for reason in (None, {}, [], object()):
            with self.subTest(reason_type=type(reason).__name__):
                self.assertFalse(self.broker.sell("VUSA.L", 11.0, reason))
                self.assertEqual(self.state["positions"]["VUSA.L"], original)
                self.assertAlmostEqual(self.broker.cash, cash, places=8)
                self.assertEqual(self.state["trades"], [])
        # The unchanged account remains serialisable for durable persistence.
        bot.json.dumps(self.state, allow_nan=False)

    def test_invalid_sell_price_is_rejected_without_mutating_position(self):
        for price in [0.0,-1.0,float("nan"),float("inf")]:
            with self.subTest(price=price):
                self.state["cash"]=50.0
                self.broker.cash=50.0
                self.broker.positions.clear()
                self.state["positions"]=self.broker.positions
                self.state["trades"]=[]
                self.assertTrue(self.broker.buy("VUSA.L",10.0,0.10))
                original=dict(self.state["positions"]["VUSA.L"])
                cash=self.broker.cash
                self.assertFalse(self.broker.sell("VUSA.L",price,"invalid price"))
                self.assertEqual(self.state["positions"]["VUSA.L"],original)
                self.assertAlmostEqual(self.broker.cash,cash,places=8)
                self.assertEqual(self.state["trades"],[])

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
                before=dict(position)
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
            stale = pd.DataFrame({"Close": [0.79]}, index=[pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=10)])
            with patch.object(bot.yf, "download", return_value=stale):
                with self.assertRaisesRegex(ValueError, "sufficiently recent|stale or future-dated|Exactly one FX observation"):
                    bot.price_in_gbp("MSFT", 100.0, asset_timestamp=pd.Timestamp.now(tz="UTC"))
            fresh_nan = pd.DataFrame({"Close": [float("nan")]}, index=[pd.Timestamp.now(tz="UTC").normalize()])
            with patch.object(bot.yf, "download", return_value=fresh_nan):
                with self.assertRaisesRegex(ValueError, "missing closing rates|no complete closing rates|no valid closing rate"):
                    bot.price_in_gbp("MSFT", 100.0, asset_timestamp=pd.Timestamp.now(tz="UTC"))
            fresh_inf = pd.DataFrame({"Close": [float("inf")]}, index=[pd.Timestamp.now(tz="UTC").normalize()])
            with patch.object(bot.yf, "download", return_value=fresh_inf):
                with self.assertRaisesRegex(ValueError, "invalid rate|Invalid foreign-exchange rate"):
                    bot.price_in_gbp("MSFT", 100.0, asset_timestamp=pd.Timestamp.now(tz="UTC"))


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
                    with self.assertRaisesRegex(ValueError, "duplicate|not chronological|out of order"):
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

    def test_sell_rejects_finite_inputs_that_overflow_proceeds_without_mutation(self):
        self.state["positions"]["VUSA.L"] = {
            "quantity": 1e308, "entry": 1.0, "cost": 1.0,
            "stop": 0.9, "high_water": 1.0,
        }
        self.broker.positions = self.state["positions"]
        before_position = dict(self.state["positions"]["VUSA.L"])
        before_cash = self.broker.cash
        self.assertFalse(self.broker.sell("VUSA.L", 1e308, "overflow"))
        self.assertEqual(self.state["positions"]["VUSA.L"], before_position)
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.state["trades"], [])

    def test_sell_rejects_corrupt_runtime_cash_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        before_position = dict(self.state["positions"]["VUSA.L"])
        before_trades = list(self.state["trades"])
        self.broker.cash = float("nan")
        self.assertFalse(self.broker.sell("VUSA.L", 11.0, "corrupt cash"))
        self.assertEqual(self.state["positions"]["VUSA.L"], before_position)
        self.assertTrue(__import__("math").isnan(self.broker.cash))
        self.assertEqual(self.state["trades"], before_trades)

    def test_sell_rejects_boolean_position_numerics_without_mutation(self):
        for field in ("quantity", "entry", "cost"):
            with self.subTest(field=field):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 50.0
                self.broker.cash = 50.0
                self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
                original = dict(self.state["positions"]["VUSA.L"])
                self.state["positions"]["VUSA.L"][field] = True
                corrupted = dict(self.state["positions"]["VUSA.L"])
                before_cash = self.broker.cash
                self.assertFalse(self.broker.sell("VUSA.L", 11.0, "boolean position field"))
                self.assertEqual(self.state["positions"]["VUSA.L"], corrupted)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_cash)
                self.assertEqual(self.state["trades"], [])

    def test_sell_rejects_non_numeric_and_non_finite_position_fields_without_mutation(self):
        import math
        invalid_values = [None, "not-a-number", float("nan"), float("inf"), float("-inf")]
        for field in ("quantity", "entry", "cost"):
            for invalid in invalid_values:
                with self.subTest(field=field, invalid=repr(invalid)):
                    self.state["positions"].clear()
                    self.state["trades"] = []
                    self.state["cash"] = 50.0
                    self.broker.cash = 50.0
                    self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
                    self.state["positions"]["VUSA.L"][field] = invalid
                    corrupted = dict(self.state["positions"]["VUSA.L"])
                    before_cash = self.broker.cash
                    self.assertFalse(self.broker.sell("VUSA.L", 11.0, "corrupt position"))
                    self.assertEqual(self.state["positions"]["VUSA.L"], corrupted)
                    self.assertEqual(self.broker.cash, before_cash)
                    self.assertEqual(self.state["cash"], before_cash)
                    self.assertEqual(self.state["trades"], [])

    def test_sell_rejects_malformed_position_container_without_mutation(self):
        for malformed in (["not", "a", "position"], "corrupt-position", 17):
            with self.subTest(malformed=repr(malformed)):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 50.0
                self.broker.cash = 50.0
                self.state["positions"]["VUSA.L"] = malformed
                before_positions = dict(self.state["positions"])
                before_cash = self.broker.cash
                before_trades = list(self.state["trades"])
                self.assertFalse(self.broker.sell("VUSA.L", 11.0, "malformed position"))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.broker.cash, before_cash)
                self.assertEqual(self.state["cash"], before_cash)
                self.assertEqual(self.state["trades"], before_trades)

    def test_sell_rejects_non_list_trade_ledger_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        before_position = dict(self.state["positions"]["VUSA.L"])
        before_cash = self.broker.cash
        self.state["trades"] = {"corrupt": "ledger"}
        self.assertFalse(self.broker.sell("VUSA.L", 11.0, "bad ledger"))
        self.assertEqual(self.state["positions"]["VUSA.L"], before_position)
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.state["trades"], {"corrupt": "ledger"})

    def test_buy_rejects_detached_position_ledger_without_mutation(self):
        detached = {}
        self.state["positions"] = detached
        before_runtime_positions = dict(self.broker.positions)
        before_cash = self.broker.cash
        self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
        self.assertEqual(self.broker.positions, before_runtime_positions)
        self.assertEqual(self.state["positions"], detached)
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.state["trades"], [])

    def test_trailing_stop_rejects_detached_position_ledger_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        before_position = dict(self.broker.positions["VUSA.L"])
        detached = {"VUSA.L": dict(before_position)}
        self.state["positions"] = detached
        self.assertIsNone(self.broker.update_trailing_stop("VUSA.L", 12.0, 0.02))
        self.assertEqual(self.broker.positions["VUSA.L"], before_position)
        self.assertEqual(self.state["positions"], detached)

    def test_sell_rejects_detached_position_ledger_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        before_position = dict(self.broker.positions["VUSA.L"])
        before_cash = self.broker.cash
        before_trades = list(self.state["trades"])
        detached = {"VUSA.L": dict(before_position)}
        self.state["positions"] = detached
        self.assertFalse(self.broker.sell("VUSA.L", 11.0, "detached ledger"))
        self.assertEqual(self.broker.positions["VUSA.L"], before_position)
        self.assertEqual(self.state["positions"], detached)
        self.assertEqual(self.broker.cash, before_cash)
        self.assertEqual(self.state["cash"], before_cash)
        self.assertEqual(self.state["trades"], before_trades)

    def test_buy_rejects_boolean_or_negative_runtime_cash_without_mutation(self):
        for bad_runtime_cash in (True, -1.0):
            with self.subTest(runtime_cash=repr(bad_runtime_cash)):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 1.0 if bad_runtime_cash is True else -1.0
                self.broker.cash = bad_runtime_cash
                before_positions = dict(self.state["positions"])
                before_trades = list(self.state["trades"])
                before_cash = self.state["cash"]
                self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.state["trades"], before_trades)
                self.assertEqual(self.state["cash"], before_cash)
                self.assertEqual(self.broker.cash, bad_runtime_cash)

    def test_sell_rejects_boolean_or_negative_runtime_cash_without_mutation(self):
        self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
        for bad_runtime_cash in (True, -1.0):
            with self.subTest(runtime_cash=repr(bad_runtime_cash)):
                position = dict(self.state["positions"]["VUSA.L"])
                self.state["cash"] = 1.0 if bad_runtime_cash is True else -1.0
                self.broker.cash = bad_runtime_cash
                before_trades = list(self.state["trades"])
                self.assertFalse(self.broker.sell("VUSA.L", 11.0, "bad runtime cash"))
                self.assertEqual(self.state["positions"]["VUSA.L"], position)
                self.assertEqual(self.state["trades"], before_trades)
                self.assertEqual(self.state["cash"], 1.0 if bad_runtime_cash is True else -1.0)
                self.assertEqual(self.broker.cash, bad_runtime_cash)

    def test_buy_rejects_diverged_or_corrupt_persisted_cash_without_mutation(self):
        for bad_cash in (True, None, "broken", float("nan"), float("inf"), 49.0):
            with self.subTest(persisted_cash=repr(bad_cash)):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 50.0
                self.broker.cash = 50.0
                self.state["cash"] = bad_cash
                before_positions = dict(self.state["positions"])
                before_trades = list(self.state["trades"])
                before_runtime_cash = self.broker.cash
                self.assertFalse(self.broker.buy("VUSA.L", 10.0, 0.10))
                self.assertEqual(self.state["positions"], before_positions)
                self.assertEqual(self.state["trades"], before_trades)
                self.assertEqual(self.broker.cash, before_runtime_cash)
                if isinstance(bad_cash, float) and bad_cash != bad_cash:
                    self.assertTrue(self.state["cash"] != self.state["cash"])
                else:
                    self.assertEqual(self.state["cash"], bad_cash)

    def test_sell_rejects_diverged_or_corrupt_persisted_cash_without_mutation(self):
        for bad_cash in (True, None, "broken", float("nan"), float("inf"), 49.0):
            with self.subTest(persisted_cash=repr(bad_cash)):
                self.state["positions"].clear()
                self.state["trades"] = []
                self.state["cash"] = 50.0
                self.broker.cash = 50.0
                self.assertTrue(self.broker.buy("VUSA.L", 10.0, 0.10))
                before_position = dict(self.state["positions"]["VUSA.L"])
                before_runtime_cash = self.broker.cash
                before_trades = list(self.state["trades"])
                self.state["cash"] = bad_cash
                self.assertFalse(self.broker.sell("VUSA.L", 11.0, "cash mismatch"))
                self.assertEqual(self.state["positions"]["VUSA.L"], before_position)
                self.assertEqual(self.broker.cash, before_runtime_cash)
                if isinstance(bad_cash, float) and bad_cash != bad_cash:
                    self.assertTrue(bad_cash != bad_cash and self.state["cash"] != self.state["cash"])
                else:
                    self.assertEqual(self.state["cash"], bad_cash)
                self.assertEqual(self.state["trades"], before_trades)

if __name__=="__main__":
    unittest.main(verbosity=2)
