from __future__ import annotations

import copy
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bot
from bot import DEFAULT_WATCHLIST, load_prices, indicators, _simulate_backtest, _trade_stats

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)

# Fixed, pre-registered V7 rules. V9 does not tune parameters against holdout data.
COST_SCENARIOS = [
    {"name": "base_cost", "cost_per_side": 0.001},
    {"name": "moderate_stress", "cost_per_side": 0.0025},
    {"name": "severe_stress", "cost_per_side": 0.005},
]
FOLDS = 3
MIN_BARS = 600


def finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def run_fold(data, cost):
    bot.CONFIG["cost_per_side"] = cost
    curve, drawdown, trades = _simulate_backtest(data)
    start_equity = 10000.0
    end_equity = float(curve.iloc[-1])
    stats = _trade_stats(trades)
    buy_hold = (float(data["Close"].iloc[-1]) / float(data["Close"].iloc[0]) - 1) * 100
    return {
        "strategy_return_pct": (end_equity / start_equity - 1) * 100,
        "buy_hold_return_pct": buy_hold,
        "max_drawdown_pct": drawdown,
        "trades": stats["trade_count"],
        "win_rate_pct": stats["win_rate_pct"],
        "profit_factor": stats["profit_factor"] if finite(stats["profit_factor"]) else "infinity",
    }


def main():
    original = copy.deepcopy(bot.CONFIG)
    results = []
    try:
        for ticker in DEFAULT_WATCHLIST:
            try:
                raw = load_prices(ticker, period="5y")
                data = indicators(raw)
                if len(data) < MIN_BARS:
                    raise ValueError(f"Only {len(data)} valid indicator rows; require {MIN_BARS}.")
                # Three sequential, non-overlapping forward windows after a warm-up period.
                # Each fold starts flat with the same notional; no parameter selection occurs.
                first_test = int(len(data) * 0.40)
                remaining = len(data) - first_test
                fold_size = remaining // FOLDS
                ticker_result = {
                    "ticker": ticker,
                    "bars": len(data),
                    "first_test_date": str(data.index[first_test].date()),
                    "last_date": str(data.index[-1].date()),
                    "scenarios": [],
                }
                for scenario in COST_SCENARIOS:
                    folds = []
                    for fold in range(FOLDS):
                        start = first_test + fold * fold_size
                        end = len(data) if fold == FOLDS - 1 else first_test + (fold + 1) * fold_size
                        # Include one prior bar so the first test-day decision uses only prior data.
                        segment = data.iloc[max(0, start - 1):end].copy()
                        folds.append({
                            "fold": fold + 1,
                            "start": str(data.index[start].date()),
                            "end": str(data.index[end - 1].date()),
                            **run_fold(segment, scenario["cost_per_side"]),
                        })
                    returns = [f["strategy_return_pct"] for f in folds]
                    pfs = [f["profit_factor"] for f in folds]
                    pf_values = [float(v) for v in pfs if finite(v)]
                    total_trades = sum(f["trades"] for f in folds)
                    scenario_result = {
                        "name": scenario["name"],
                        "cost_per_side_pct": scenario["cost_per_side"] * 100,
                        "folds": folds,
                        "positive_folds": sum(v > 0 for v in returns),
                        "mean_return_pct": sum(returns) / len(returns),
                        "total_trades": total_trades,
                        "mean_profit_factor": sum(pf_values) / len(pf_values) if pf_values else "infinity",
                    }
                    ticker_result["scenarios"].append(scenario_result)
                results.append(ticker_result)
            except Exception as exc:
                results.append({"ticker": ticker, "status": "ERROR", "error": str(exc)})
    finally:
        bot.CONFIG.clear()
        bot.CONFIG.update(original)

    # No aggregate pass badge: report robustness evidence transparently.
    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "research only; no brokerage access, orders, or paper-state writes",
        "method": "fixed V7 parameters; three chronological forward folds; no tuning on test windows",
        "cost_scenarios": COST_SCENARIOS,
        "results": results,
        "limitations": [
            "Yahoo Finance daily data may be delayed, adjusted, incomplete, or revised.",
            "Costs are proportional stress assumptions, not observed spreads or actual broker fills.",
            "Daily OHLC bars cannot determine intraday order sequencing or guarantee stop fills.",
            "Each fold starts with a fresh simulated 10,000-unit account; cross-fold compounding is not modelled.",
            "A historical positive result is not proof of a durable future edge.",
        ],
    }
    (OUT / "v9-robustness.json").write_text(json.dumps(report, indent=2, default=str))
    lines = [
        "# SAFETRADE AI V9 — Robustness and cost-stress report",
        "",
        f"Generated UTC: {report['generated_utc']}",
        "",
        "**Research only:** no Trading 212 access, live orders, or paper-account writes.",
        "",
        "Fixed V7 parameters; three chronological forward folds; no tuning against test windows.",
        "",
        "| Ticker | Cost per side | Positive folds | Mean strategy return | Total trades |",
        "|---|---:|---:|---:|---:|",
    ]
    for item in results:
        if item.get("status") == "ERROR":
            lines.append(f"| {item['ticker']} | — | — | ERROR | — |")
            lines.append(f"\nData/test error: {item['error']}\n")
            continue
        for scenario in item["scenarios"]:
            lines.append(
                f"| {item['ticker']} | {scenario['cost_per_side_pct']:.2f}% | "
                f"{scenario['positive_folds']}/3 | {scenario['mean_return_pct']:.3f}% | "
                f"{scenario['total_trades']} |"
            )
            lines += ["", f"### {item['ticker']} — {scenario['name']}", "",
                      "| Fold | Dates | Strategy | Buy & hold | Max DD | Trades | PF |",
                      "|---|---|---:|---:|---:|---:|---:|"]
            for fold in scenario["folds"]:
                lines.append(
                    f"| {fold['fold']} | {fold['start']} to {fold['end']} | "
                    f"{fold['strategy_return_pct']:.3f}% | {fold['buy_hold_return_pct']:.3f}% | "
                    f"{fold['max_drawdown_pct']:.3f}% | {fold['trades']} | {fold['profit_factor']} |"
                )
    lines += ["", "## Limitations", *[f"- {x}" for x in report["limitations"]]]
    (OUT / "v9-robustness.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
