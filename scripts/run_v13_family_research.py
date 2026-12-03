from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
from bot import DEFAULT_WATCHLIST, load_prices

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)
COSTS = [0.001, 0.0025, 0.005]
FAMILIES = ["trend_50_200", "breakout_20_10", "momentum_126"]
FOLDS = 3
WARMUP = 260


def make_signals(df):
    c = df["Close"]
    ma50, ma200 = c.rolling(50).mean(), c.rolling(200).mean()
    prior_high20 = c.shift(1).rolling(20).max()
    prior_low10 = c.shift(1).rolling(10).min()
    momentum126 = c / c.shift(126) - 1
    # Signals are known only after each daily close and are acted on at the next open.
    return {
        "trend_50_200": ((ma50 > ma200) & (c > ma200), (ma50 < ma200) | (c < ma200)),
        "breakout_20_10": (c > prior_high20, c < prior_low10),
        "momentum_126": (momentum126 > 0, momentum126 <= 0),
    }


def simulate(segment, entry_signal, exit_signal, fee, eval_start):
    cash, units, in_market = 10000.0, 0.0, False
    curve, trade_pnls = [], []
    entry_value = None
    for i in range(eval_start, len(segment)):
        prev, row = segment.iloc[i - 1], segment.iloc[i]
        op, close = float(row["Open"]), float(row["Close"])
        if in_market and bool(exit_signal.loc[prev.name]):
            proceeds = units * op * (1 - fee)
            trade_pnls.append(proceeds - float(entry_value))
            cash, units, in_market, entry_value = proceeds, 0.0, False, None
        elif (not in_market) and bool(entry_signal.loc[prev.name]):
            units = cash / (op * (1 + fee))
            entry_value = units * op * (1 + fee)
            cash -= entry_value
            in_market = True
        equity = cash + units * close
        curve.append(equity)
    if in_market:
        last_close = float(segment.iloc[-1]["Close"])
        proceeds = units * last_close * (1 - fee)
        trade_pnls.append(proceeds - float(entry_value))
        curve[-1] = proceeds
    if not curve:
        raise ValueError("Fold has no evaluable bars")
    s = pd.Series(curve, dtype=float)
    dd = float(((s / s.cummax()) - 1).min() * 100)
    wins = [x for x in trade_pnls if x > 0]
    losses = [x for x in trade_pnls if x < 0]
    gross_loss = abs(sum(losses))
    pf = sum(wins) / gross_loss if gross_loss else (float("inf") if wins else 0.0)
    return {
        "return_pct": (float(s.iloc[-1]) / 10000 - 1) * 100,
        "max_drawdown_pct": dd,
        "trades": len(trade_pnls),
        "win_rate_pct": len(wins) / len(trade_pnls) * 100 if trade_pnls else 0.0,
        "profit_factor": round(pf, 4) if math.isfinite(pf) else "infinity",
    }


def buy_hold(segment, fee, eval_start):
    entry = float(segment.iloc[eval_start]["Open"])
    final = float(segment.iloc[-1]["Close"])
    return ((final * (1 - fee)) / (entry * (1 + fee)) - 1) * 100


def main():
    results = []
    for ticker in DEFAULT_WATCHLIST:
        try:
            data = load_prices(ticker, period="5y").copy()
            signals = make_signals(data)
            start = max(WARMUP, int(len(data) * 0.40))
            fold_size = (len(data) - start) // FOLDS
            ticker_result = {"ticker": ticker, "bars": len(data), "families": {}}
            for family in FAMILIES:
                entries, exits = signals[family]
                by_cost = []
                for fee in COSTS:
                    folds = []
                    for k in range(FOLDS):
                        lo = start + k * fold_size
                        hi = len(data) if k == FOLDS - 1 else start + (k + 1) * fold_size
                        segment = data.iloc[lo - WARMUP:hi]
                        res = simulate(segment, entries, exits, fee, WARMUP)
                        res["buy_hold_return_pct"] = buy_hold(segment, fee, WARMUP)
                        res["start"] = str(segment.index[WARMUP].date())
                        res["end"] = str(segment.index[-1].date())
                        folds.append(res)
                    returns = [x["return_pct"] for x in folds]
                    by_cost.append({
                        "cost_per_side_pct": fee * 100,
                        "folds": folds,
                        "mean_return_pct": sum(returns) / len(returns),
                        "positive_folds": sum(x > 0 for x in returns),
                        "total_trades": sum(x["trades"] for x in folds),
                    })
                ticker_result["families"][family] = by_cost
            results.append(ticker_result)
        except Exception as exc:
            results.append({"ticker": ticker, "error": str(exc)})
    report = {
        "version": "V13",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "exploratory strategy-family screen; not a tuned candidate or profitability claim",
        "method": "three chronological forward folds; fixed rules; signal at prior close and fill next open; long-only fully-invested; no leverage",
        "costs_per_side": COSTS,
        "families": {
            "trend_50_200": "Enter when 50-day SMA > 200-day SMA and close > 200-day SMA; exit when 50-day SMA < 200-day SMA or close < 200-day SMA.",
            "breakout_20_10": "Enter on close above prior 20-day high; exit on close below prior 10-day low.",
            "momentum_126": "Enter when 126-day close-to-close momentum is positive; exit when it is non-positive.",
        },
        "results": results,
        "limitations": [
            "This is a broad screen with only three folds and may still be affected by selection bias.",
            "Fully-invested returns are not directly comparable with the risk-sized V7 strategy.",
            "No dividends, tax, FX conversion costs, spread variation, slippage, or partial fills are modelled.",
            "Daily OHLC cannot guarantee execution at the next open or model intraday stop ordering.",
            "A positive historical screen requires a new untouched holdout and forward paper test.",
        ],
    }
    (OUT / "v13-family-research.json").write_text(json.dumps(report, indent=2, default=str))
    lines = ["# SAFETRADE V13 — Strategy family screen", "", f"Generated UTC: {report['generated_utc']}", "",
             "Exploratory research only. No broker connection, no live orders, no paper-state writes.", "",
             "| Ticker | Family | Cost/side | Mean return | Mean buy/hold | Relative | Positive folds | Trades |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    for item in results:
        if "error" in item:
            lines.append(f"| {item['ticker']} | — | — | ERROR | — | — |")
            continue
        for family, scenarios in item["families"].items():
            for scenario in scenarios:
                bh = sum(x["buy_hold_return_pct"] for x in scenario["folds"]) / len(scenario["folds"])
                relative = scenario["mean_return_pct"] - bh
                lines.append(f"| {item['ticker']} | {family} | {scenario['cost_per_side_pct']:.2f}% | {scenario['mean_return_pct']:.3f}% | {bh:.3f}% | {relative:+.3f}% | {scenario['positive_folds']}/3 | {scenario['total_trades']} |")
    lines += ["", "## Fixed strategy definitions"]
    lines += [f"- **{k}:** {v}" for k, v in report["families"].items()]
    lines += ["", "## Limitations"] + [f"- {x}" for x in report["limitations"]]
    (OUT / "v13-family-research.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    errors = [x for x in results if "error" in x]
    if errors:
        raise RuntimeError(f"V13 research incomplete; ticker errors: {errors}")


if __name__ == "__main__":
    main()
