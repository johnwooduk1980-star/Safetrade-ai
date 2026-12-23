import math

import pandas as pd
import pytest

from bot import CONFIG, _simulate_backtest, run_backtest


def test_backtest_ledger_records_entry_exit_dates_and_both_fees():
    dates = pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-05"])
    frame = pd.DataFrame(
        [
            {
                "Open": 11.0, "High": 11.5, "Low": 10.5, "Close": 11.0,
                "ema_fast": 11.0, "ema_slow": 10.0, "ema_trend": 9.0,
                "ema_trend_rising": True, "adx": 25.0, "rsi": 55.0, "atr": 1.0,
            },
            {
                "Open": 12.0, "High": 12.5, "Low": 11.5, "Close": 12.0,
                "ema_fast": 12.0, "ema_slow": 11.0, "ema_trend": 10.0,
                "ema_trend_rising": True, "adx": 25.0, "rsi": 55.0, "atr": 1.0,
            },
            {
                "Open": 9.0, "High": 9.5, "Low": 8.0, "Close": 9.0,
                "ema_fast": 9.0, "ema_slow": 10.0, "ema_trend": 10.5,
                "ema_trend_rising": False, "adx": 10.0, "rsi": 35.0, "atr": 1.0,
            },
        ],
        index=dates,
    )

    _, _, ledger = _simulate_backtest(frame)

    assert len(ledger) == 1
    trade = ledger[0]
    assert trade["entry_date"] == "2026-01-02"
    assert trade["exit_date"] == "2026-01-05"
    assert trade["entry_fill_price"] == 12.0
    assert trade["exit_fill_price"] == 9.0
    assert trade["entry_fee"] == trade["entry_gross"] * CONFIG["cost_per_side"]
    assert trade["exit_fee"] == trade["exit_gross"] * CONFIG["cost_per_side"]
    assert trade["total_fees"] == trade["entry_fee"] + trade["exit_fee"]
    assert trade["net_pnl"] == pytest.approx(
        trade["exit_gross"] - trade["exit_fee"] - trade["entry_gross"] - trade["entry_fee"]
    )


def test_run_backtest_exposes_date_complete_full_train_and_test_ledgers():
    dates = pd.bdate_range("2025-01-01", periods=320)
    closes = [100.0 + 0.08 * i + 2.0 * math.sin(i / 7.0) for i in range(len(dates))]
    frame = pd.DataFrame(
        {
            "Open": [close + 0.1 * math.sin(i) for i, close in enumerate(closes)],
            "High": [close + 1.0 for close in closes],
            "Low": [close - 1.0 for close in closes],
            "Close": closes,
        },
        index=dates,
    )

    result = run_backtest(frame)

    for stats_key, ledger_key in (
        ("full_stats", "trade_ledger"),
        ("train_stats", "train_trade_ledger"),
        ("test_stats", "test_trade_ledger"),
    ):
        ledger = result[ledger_key]
        assert result[stats_key]["trade_count"] == len(ledger)
        for trade in ledger:
            assert trade["entry_date"] in {d.date().isoformat() for d in dates}
            assert trade["exit_date"] in {d.date().isoformat() for d in dates}
            assert trade["entry_fill_price"] > 0
            assert trade["exit_fill_price"] > 0
            assert trade["total_fees"] == pytest.approx(trade["entry_fee"] + trade["exit_fee"])
            assert trade["net_pnl"] == pytest.approx(
                trade["exit_gross"] - trade["exit_fee"] - trade["entry_gross"] - trade["entry_fee"]
            )

    assert result["trade_ledger"]
