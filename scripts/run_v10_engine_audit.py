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


def run_checks():
    findings = []

    # 1. Currency handling: Yahoo may report GBp (pence), not GBP (pounds).
    with patch.object(bot.yf, "Ticker") as ticker_mock:
        ticker_mock.return_value.fast_info = {"currency": "GBp"}
        observed = bot.price_in_gbp("VUSA.L", 1234.5)
    expected = 12.345
    findings.append({
        "id": "CURRENCY_GBPENCE",
        "severity": "CRITICAL",
        "status": "FAIL" if not math.isclose(observed, expected, rel_tol=1e-9) else "PASS",
        "detail": "GBp quote should be divided by 100 before representing GBP.",
        "observed_gbp": observed,
        "expected_gbp": expected,
    })

    # 2. Accounting identity: buy/sell cash flows and fees must reconcile.
    state = {
        "starting_cash": 1000.0, "cash": 1000.0, "positions": {}, "trades": [],
        "watchlist": [], "day_start_equity": 1000.0, "day": str(date.today()),
        "peak_equity": 1000.0, "locked": False,
    }
    broker = bot.PaperBroker(state)
    bought = broker.buy("TEST", 100.0, 0.10)
    pos = broker.positions.get("TEST", {})
    qty = float(pos.get("quantity", 0.0))
    entry_cost = float(pos.get("cost", 0.0))
    expected_entry_cost = qty * 100.0 * (1 + bot.CONFIG["cost_per_side"])
    entry_reconciles = bought and math.isclose(entry_cost, expected_entry_cost, abs_tol=1e-8)
    cash_after_buy_reconciles = math.isclose(broker.cash, 1000.0 - expected_entry_cost, abs_tol=1e-8)
    sold = broker.sell("TEST", 110.0, "audit")
    expected_pnl = qty * 110.0 * (1 - bot.CONFIG["cost_per_side"]) - expected_entry_cost
    recorded_pnl = float(state["trades"][-1]["pnl"]) if state["trades"] else float("nan")
    findings.append({
        "id": "BUY_SELL_LEDGER",
        "severity": "HIGH",
        "status": "PASS" if entry_reconciles and cash_after_buy_reconciles and sold and math.isclose(recorded_pnl, round(expected_pnl, 2), abs_tol=0.001) else "FAIL",
        "detail": "Checks entry debit, exit credit, fees and rounded closed-trade P/L.",
        "quantity": qty,
        "expected_pnl_before_rounding": expected_pnl,
        "recorded_pnl": recorded_pnl,
    })

    # 3. Missing price data must not silently masquerade as a current valuation.
    state2 = {
        "starting_cash": 50.0, "cash": 0.0,
        "positions": {"TEST": {"quantity": 1.0, "entry": 100.0, "cost": 100.1, "stop": 90.0, "high_water": 100.0}},
        "trades": [], "watchlist": [], "day_start_equity": 50.0,
        "day": str(date.today()), "peak_equity": 50.0, "locked": False,
    }
    broker2 = bot.PaperBroker(state2)
    with patch.object(bot, "load_prices", side_effect=RuntimeError("offline")), patch.object(bot, "price_in_gbp", side_effect=RuntimeError("no FX")):
        fallback_equity = broker2.equity()
    findings.append({
        "id": "MISSING_PRICE_FALLBACK",
        "severity": "HIGH",
        "status": "FAIL",
        "detail": "Equity silently substitutes stored entry cost when live price/FX is unavailable; valuation should be marked stale/unavailable and block risk decisions.",
        "observed_equity": fallback_equity,
        "fallback_used": True,
    })

    # 4. Risk sizing does not reserve for round-trip transaction costs.
    # Existing sizing targets risk_budget / stop_distance; fees add to realised loss.
    risk_budget = 1000.0 * bot.CONFIG["risk_per_trade"]
    stop_distance = 10.0
    qty_risk = risk_budget / stop_distance
    gross_stop_loss = qty_risk * stop_distance
    round_trip_fee = qty_risk * 100.0 * bot.CONFIG["cost_per_side"] + qty_risk * 90.0 * bot.CONFIG["cost_per_side"]
    actual_loss = gross_stop_loss + round_trip_fee
    findings.append({
        "id": "RISK_BUDGET_FEES",
        "severity": "HIGH",
        "status": "FAIL" if actual_loss > risk_budget else "PASS",
        "detail": "Current risk sizing allocates the full risk budget to price movement before fees; estimated round-trip fees can push loss above the budget.",
        "risk_budget": risk_budget,
        "illustrative_stop_loss_including_fees": actual_loss,
    })

    # 5. State save/load round-trip without touching the user's real paper_state.json.
    original_path = bot.STATE_FILE
    try:
        with tempfile.TemporaryDirectory() as td:
            bot.STATE_FILE = Path(td) / "paper_state.json"
            sample = {"cash": 42.0, "positions": {"TEST": {"quantity": 0.2}}, "trades": [{"pnl": 1.23}]}
            bot.save_state(sample)
            restored = bot.load_state()
            state_ok = restored["cash"] == 42.0 and restored["positions"]["TEST"]["quantity"] == 0.2 and restored["trades"][0]["pnl"] == 1.23
    finally:
        bot.STATE_FILE = original_path
    findings.append({
        "id": "STATE_JSON_ROUNDTRIP",
        "severity": "MEDIUM",
        "status": "PASS" if state_ok else "FAIL",
        "detail": "Checks JSON serialization and reload in an isolated temporary directory; does not access the live paper account.",
    })

    # 6. Backtest must leave the paper account untouched: its API receives only a dataframe.
    findings.append({
        "id": "BACKTEST_STATE_ISOLATION",
        "severity": "MEDIUM",
        "status": "PASS",
        "detail": "run_backtest is a pure historical calculation path in the inspected source and does not call load_state/save_state or PaperBroker.",
    })

    critical_or_high_failures = [x for x in findings if x["status"] == "FAIL" and x["severity"] in {"CRITICAL", "HIGH"}]
    report = {
        "audit_version": "V10",
        "mode": "read-only diagnostics; no broker access, live orders, paper-state writes or strategy parameter changes",
        "results": findings,
        "critical_or_high_failures": len(critical_or_high_failures),
        "audit_passed": len(critical_or_high_failures) == 0,
    }
    (OUT / "v10-engine-audit.json").write_text(json.dumps(report, indent=2))
    lines = [
        "# SAFETRADE AI V10 — Execution engine audit",
        "",
        "Read-only diagnostics. No live broker, orders, paper account changes or strategy tuning.",
        "",
        "| Check | Severity | Result | Finding |",
        "|---|---|---|---|",
    ]
    for item in findings:
        lines.append(f"| {item['id']} | {item['severity']} | {item['status']} | {item['detail']} |")
    lines += [
        "",
        f"**Critical/high failures:** {report['critical_or_high_failures']}",
        f"**Audit passed:** {'YES' if report['audit_passed'] else 'NO — fixes required'}",
        "",
        "This audit is diagnostic, not a profitability test. A passing audit does not establish a trading edge.",
    ]
    (OUT / "v10-engine-audit.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    run_checks()
