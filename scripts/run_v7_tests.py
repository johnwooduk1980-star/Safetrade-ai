from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
import sys

# Ensure the repository root is importable when this script is run from scripts/.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from bot import DEFAULT_WATCHLIST, CONFIG, load_prices, run_backtest

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)

def finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False

def main():
    rows = []
    for ticker in DEFAULT_WATCHLIST:
        item = {"ticker": ticker, "status": "ERROR"}
        try:
            prices = load_prices(ticker, period="5y")
            result = run_backtest(prices)
            train = result["train_stats"]
            test = result["test_stats"]
            pf_train = train["profit_factor"]
            pf_test = test["profit_factor"]
            passed = (
                result["train_return_pct"] > 0
                and pf_train > 1.0
                and result["test_return_pct"] > 0
                and pf_test > 1.20
                and test["trade_count"] >= 20
                and abs(result["test_max_drawdown_pct"]) <= 5.0
            )
            item = {
                "ticker": ticker,
                "status": "PASS" if passed else "FAIL",
                "bars": int(len(prices)),
                "train_return_pct": round(result["train_return_pct"], 3),
                "train_profit_factor": pf_train if finite(pf_train) else "infinity",
                "oos_return_pct": round(result["test_return_pct"], 3),
                "oos_profit_factor": pf_test if finite(pf_test) else "infinity",
                "oos_closed_trades": int(test["trade_count"]),
                "oos_win_rate_pct": round(test["win_rate_pct"], 2),
                "oos_max_drawdown_pct": round(result["test_max_drawdown_pct"], 3),
                "train_end_date": result["train_end_date"],
                "test_start_date": result["test_start_date"],
            }
        except Exception as exc:
            item["error"] = str(exc)
        rows.append(item)

    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "historical research only; no brokerage or paper-account access",
        "config": CONFIG,
        "results": rows,
        "overall_gate_passed": bool(rows) and all(x["status"] == "PASS" for x in rows),
    }
    out_json = OUT / "v7-results.json"
    out_json.write_text(json.dumps(report, indent=2, default=str))

    lines = [
        "# SAFETRADE AI V7 — Automated historical test",
        "",
        f"Generated (UTC): {report['generated_utc']}",
        "",
        "**Research only:** no Trading 212 connection, real orders, or paper-account changes.",
        "",
        "| Ticker | Gate | Train return | OOS return | OOS PF | OOS trades | OOS max DD |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for x in rows:
        lines.append(
            f"| {x['ticker']} | {x['status']} | "
            f"{x.get('train_return_pct', '—')}% | "
            f"{x.get('oos_return_pct', '—')}% | "
            f"{x.get('oos_profit_factor', '—')} | "
            f"{x.get('oos_closed_trades', '—')} | "
            f"{x.get('oos_max_drawdown_pct', '—')}% |"
        )
        if x.get("error"):
            lines.append(f"\nError for {x['ticker']}: {x['error']}\n")
    lines += [
        "",
        f"**All-ticker research gate:** {'PASSED' if report['overall_gate_passed'] else 'NOT PASSED'}",
        "",
        "Gate: positive training return; training PF > 1.00; positive out-of-sample return; "
        "out-of-sample PF > 1.20; at least 20 out-of-sample closed trades; "
        "out-of-sample maximum drawdown no worse than 5%.",
        "",
        "Passing a historical screen is not evidence of future profitability and does not authorize live trading.",
    ]
    (OUT / "v7-results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    # Do not fail the workflow merely because a strategy does not pass.
    # The report records that outcome; only infrastructure/data errors are represented per ticker.

if __name__ == "__main__":
    main()
