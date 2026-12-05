"""Tests for point-in-time FX conversion of the dashboard's daily OHLC."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot


class DashboardFxConversionTests(unittest.TestCase):
    def test_usd_ohlc_uses_previous_fx_close_not_same_session_close(self):
        prices = pd.DataFrame(
            {"Open":[100.0],"High":[105.0],"Low":[95.0],"Close":[102.0]},
            index=pd.DatetimeIndex(["2026-12-04"], tz="UTC"),
        )
        fx = pd.DataFrame(
            {"Close":[0.79,0.81]},
            index=pd.DatetimeIndex(["2026-12-03","2026-12-04"], tz="UTC"),
        )
        with patch.object(bot.yf,"Ticker") as ticker, patch.object(bot.yf,"download",return_value=fx):
            ticker.return_value.fast_info={"currency":"USD"}
            result=bot.latest_session_ohlc_in_gbp("MSFT",prices)
        self.assertAlmostEqual(result["open"],79.0)
        self.assertAlmostEqual(result["high"],82.95)
        self.assertAlmostEqual(result["low"],75.05)
        self.assertAlmostEqual(result["close"],80.58)

    def test_boolean_ohlc_source_price_is_rejected_before_conversion(self):
        prices = pd.DataFrame(
            {"Open":[100.0],"High":[105.0],"Low":[95.0],"Close":[True]},
            index=pd.DatetimeIndex(["2026-12-04"], tz="UTC"),
        )
        with patch.object(bot.yf,"Ticker") as ticker:
            ticker.return_value.fast_info={"currency":"GBP"}
            with self.assertRaisesRegex(ValueError, "finite positive numbers"):
                bot.latest_session_ohlc_in_gbp("MSFT",prices)

    def test_non_finite_and_non_positive_source_ohlc_are_rejected(self):
        for bad in [float("nan"), float("inf"), 0.0, -1.0]:
            with self.subTest(bad=bad):
                prices = pd.DataFrame(
                    {"Open":[100.0],"High":[105.0],"Low":[95.0],"Close":[bad]},
                    index=pd.DatetimeIndex(["2026-12-04"], tz="UTC"),
                )
                with patch.object(bot.yf,"Ticker") as ticker:
                    ticker.return_value.fast_info={"currency":"GBP"}
                    with self.assertRaises(ValueError):
                        bot.latest_session_ohlc_in_gbp("MSFT",prices)

    def test_gbp_and_gbp_pence_ohlc_are_converted_without_fx(self):
        prices = pd.DataFrame(
            {"Open":[10000.0],"High":[10500.0],"Low":[9500.0],"Close":[10200.0]},
            index=pd.DatetimeIndex(["2026-12-04"],tz="UTC"),
        )
        with patch.object(bot.yf,"Ticker") as ticker, patch.object(bot.yf,"download") as download:
            ticker.return_value.fast_info={"currency":"GBp"}
            result=bot.latest_session_ohlc_in_gbp("VUSA.L",prices)
        self.assertAlmostEqual(result["open"],100.0)
        download.assert_not_called()


    def test_stale_fx_close_is_rejected_instead_of_forward_filled(self):
        prices = pd.DataFrame(
            {"Open":[100.0],"High":[105.0],"Low":[95.0],"Close":[102.0]},
            index=pd.DatetimeIndex(["2026-12-04"], tz="UTC"),
        )
        stale_fx = pd.DataFrame(
            {"Close":[0.79]},
            index=pd.DatetimeIndex(["2026-11-28"], tz="UTC"),
        )
        with patch.object(bot.yf, "Ticker") as ticker, patch.object(bot.yf, "download", return_value=stale_fx):
            ticker.return_value.fast_info = {"currency":"USD"}
            with self.assertRaises(ValueError):
                bot.latest_session_ohlc_in_gbp("MSFT", prices)


if __name__=="__main__": unittest.main(verbosity=2)
