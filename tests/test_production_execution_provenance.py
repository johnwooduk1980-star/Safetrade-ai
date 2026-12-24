import ast
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd

from bot import CONFIG, PaperBroker, paper_bar_metadata


def fresh_state():
    return {
        "starting_cash": 50.0,
        "cash": 50.0,
        "positions": {},
        "trades": [],
        "day_start_equity": 50.0,
        "day": str(date.today()),
        "peak_equity": 50.0,
        "locked": False,
    }


def test_bar_metadata_preserves_provider_date_and_timestamp():
    session_date, timestamp = paper_bar_metadata(pd.Timestamp("2026-12-22 00:00:00"))
    assert session_date == "2026-12-22"
    assert timestamp == "2026-12-22T00:00:00"


def test_production_app_passes_source_bar_metadata_to_every_broker_fill():
    source = (Path(__file__).parents[1] / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "broker"
        and node.func.attr in {"buy", "sell"}
    ]
    assert len(calls) == 3
    for call in calls:
        keywords = {item.arg for item in call.keywords}
        assert "execution_date" in keywords
        assert "source_bar_timestamp" in keywords


def test_isolated_paper_fill_ledger_has_reproducible_dates_and_fee_math():
    state = fresh_state()
    broker = PaperBroker(state)
    entry_date, entry_timestamp = paper_bar_metadata(pd.Timestamp("2026-12-22"))
    exit_date, exit_timestamp = paper_bar_metadata(pd.Timestamp("2026-12-23"))

    assert broker.buy(
        "MSFT", 10.0, 0.10,
        execution_date=entry_date,
        source_bar_timestamp=entry_timestamp,
    )
    entry_trade_id = state["positions"]["MSFT"]["trade_id"]
    assert len(entry_trade_id) == 32
    assert broker.sell(
        "MSFT", 11.0, "synthetic test exit",
        execution_date=exit_date,
        source_bar_timestamp=exit_timestamp,
    )

    trade = state["trades"][0]
    assert trade["entry_date"] == entry_date
    assert trade["exit_date"] == exit_date
    assert trade["entry_bar_timestamp"] == entry_timestamp
    assert trade["exit_bar_timestamp"] == exit_timestamp
    assert trade["execution_model"] == "paper_simulated_fill"
    assert trade["fee_basis"] == "estimated; CONFIG.cost_per_side per fill"
    assert len(trade["trade_id"]) == 32
    assert trade["trade_id"] == entry_trade_id
    assert trade["trade_id_origin"] == "entry_fill"
    assert trade["price_source"] == "Yahoo Finance daily bar via yfinance"
    assert trade["fill_price_basis"] == "latest daily close converted to GBP"

    quantity = Decimal(str(trade["quantity"]))
    entry_gross = quantity * Decimal(str(trade["entry_fill_price"]))
    exit_gross = quantity * Decimal(str(trade["exit_fill_price"]))
    entry_fee = entry_gross * Decimal(str(trade["entry_fee_rate"]))
    exit_fee = exit_gross * Decimal(str(trade["exit_fee_rate"]))
    expected_net = exit_gross - exit_fee - entry_gross - entry_fee

    assert trade["entry_fee_rate"] == CONFIG["cost_per_side"]
    assert trade["exit_fee_rate"] == CONFIG["cost_per_side"]
    assert abs(Decimal(str(trade["entry_gross"])) - entry_gross) < Decimal("0.00000001")
    assert abs(Decimal(str(trade["exit_gross"])) - exit_gross) < Decimal("0.00000001")
    assert abs(Decimal(str(trade["entry_fee"])) - entry_fee) < Decimal("0.00000001")
    assert abs(Decimal(str(trade["exit_fee"])) - exit_fee) < Decimal("0.00000001")
    assert abs(Decimal(str(trade["net_pnl"])) - expected_net) < Decimal("0.00000001")
    assert abs(Decimal(str(state["cash"])) - (Decimal("50") - entry_gross - entry_fee + exit_gross - exit_fee)) < Decimal("0.00000001")
