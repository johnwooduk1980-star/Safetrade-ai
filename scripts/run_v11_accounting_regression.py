from __future__ import annotations

import json
import math
import sys
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bot

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)


def check_currency():
    with patch.object(bot.yf, "Ticker") as ticker:
        ticker.return_value.fast_info = {"currency": "GBp"}
        pence = bot.price_in_gbp("VUSA.L", 1234.5)
        ticker.return_value.fast_info = {"currency": "GBP"}
        pounds = bot.price_in_gbp("TEST.L", 12.345)
    assert math.isclose(pence, 12.345, abs_tol=1e-10), pence
    assert math.isclose(pounds, 12.345, abs_tol=1e-10), pounds
    return {"GBp_1234_5_to_GBP": pence, "GBP_12_345_unchanged": pounds}


def check_missing_price_blocks_equity():
    state = {
        "starting_cash": 50.0, "cash": 0.0,
        "positions": {"TEST": {"quantity": 1.0, "entry": 100.0, "cost": 100.1, "stop": 90.0, "high_water": 100.0}},
        "trades": [], "watchlist": [], "day_start_equity": 50.0,
        "day": str(date.today()), "peak_equity": 50.0, "locked": False,
    }
    broker = bot.PaperBroker(state)
    with patch.object(bot, "load_prices", side_effect=RuntimeError("offline")):
        try:
            broker.equity()
        except RuntimeError as exc:
            assert "Equity unavailable" in str(exc)
            return {"raises": True, "message": str(exc)}
    raise AssertionError("Missing market data must not be silently replaced by entry cost")


def check_fee_aware_risk_and_ledger():
    state = {
        "starting_cash": 1000.0, "cash": 1000.0, "positions": {}, "trades": [],
        "watchlist": [], "day_start_equity": 1000.0, "day": str(date.today()),
        "peak_equity": 1000.0, "locked": False,
    }
    broker = bot.PaperBroker(state)
    fee = float(bot.CONFIG["cost_per_side"])
    stop_pct = 0.10
    entry = 100.0
    stop_price = entry * (1 - stop_pct)
    risk_budget = 1000.0 * bot.CONFIG["risk_per_trade"]
    per_share_risk = (entry - stop_price) + entry * fee + stop_price * fee
    expected_qty = risk_budget / per_share_risk
    opened = broker.buy("TEST", entry, stop_pct)
    assert opened
    position = broker.positions["TEST"]
    qty = float(position["quantity"])
    assert math.isclose(qty, expected_qty, rel_tol=1e-9), (qty, expected_qty)
    # Simulate execution exactly at the planned stop. Fees are already reserved in sizing.
    assert broker.sell("TEST", stop_price, "audit stop")
    pnl = float(state["trades"][-1]["pnl"])
    assert pnl >= -risk_budget - 0.01, pnl
    assert math.isclose(broker.cash, 1000.0 + pnl, abs_tol=0.02), (broker.cash, pnl)
    return {
        "quantity": qty, "risk_budget": risk_budget,
        "planned_stop_loss_including_fees": round(-pnl, 4),
        "cash_after_roundtrip": round(broker.cash, 4),
        "recorded_pnl": pnl,
    }


def check_state_roundtrip():
    original_path = bot.STATE_FILE
    try:
        with tempfile.TemporaryDirectory() as td:
            bot.STATE_FILE = Path(td) / "paper_state.json"
            sample = {"cash": 42.0, "positions": {"TEST": {"quantity": 0.2}}, "trades": [{"pnl": 1.23}]}
            bot.save_state(sample)
            restored = bot.load_state()
            assert restored["cash"] == 42.0
            assert restored["positions"]["TEST"]["quantity"] == 0.2
            assert restored["trades"][0]["pnl"] == 1.23
    finally:
        bot.STATE_FILE = original_path
    return {"roundtrip": "exact"}


def main():
    checks = []
    for name, fn in [
        ("currency_conversion", check_currency),
        ("missing_price_blocks_valuation", check_missing_price_blocks_equity),
        ("fee_aware_risk_and_ledger", check_fee_aware_risk_and_ledger),
        ("isolated_state_roundtrip", check_state_roundtrip),
    ]:
        try:
            checks.append({"check": name, "status": "PASS", "details": fn()})
        except Exception as exc:
            checks.append({"check": name, "status": "FAIL", "error": repr(exc)})

    report = {
        "audit_version": "V11",
        "mode": "isolated regression tests; no live broker or user paper-state access",
        "checks": checks,
        "passed": sum(x["status"] == "PASS" for x in checks),
        "failed": sum(x["status"] == "FAIL" for x in checks),
    }
    (OUT / "v11-accounting-regression.json").write_text(json.dumps(report, indent=2))
    lines = ["# SAFETRADE V11 accounting regression tests", "",
             "Isolated tests only. No live broker or user paper-state access.", "",
             "| Check | Result | Details |", "|---|---|---|"]
    for item in checks:
        lines.append(f"| {item['check']} | {item['status']} | {json.dumps(item.get('details', item.get('error')), ensure_ascii=False)} |")
    lines += ["", f"**Passed:** {report['passed']}", f"**Failed:** {report['failed']}"]
    (OUT / "v11-accounting-regression.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    if report["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
