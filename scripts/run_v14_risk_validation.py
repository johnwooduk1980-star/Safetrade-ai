from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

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
TRADING_DAYS = 252


def make_signals(df):
    close = df["Close"]
    ma50, ma200 = close.rolling(50).mean(), close.rolling(200).mean()
    high20 = close.shift(1).rolling(20).max()
    low10 = close.shift(1).rolling(10).min()
    momentum126 = close / close.shift(126) - 1
    return {
        "trend_50_200": ((ma50 > ma200) & (close > ma200), (ma50 < ma200) | (close < ma200)),
        "breakout_20_10": (close > high20, close < low10),
        "momentum_126": (momentum126 > 0, momentum126 <= 0),
    }


def risk_metrics(equity):
    values = pd.Series(equity, dtype=float)
    daily = values.pct_change().dropna()
    total_return = (values.iloc[-1] / values.iloc[0] - 1) * 100
    years = max(len(daily) / TRADING_DAYS, 1 / TRADING_DAYS)
    cagr = ((values.iloc[-1] / values.iloc[0]) ** (1 / years) - 1) * 100
    volatility = float(daily.std(ddof=1) * math.sqrt(TRADING_DAYS) * 100) if len(daily) > 1 else 0.0
    sharpe = float((daily.mean() / daily.std(ddof=1)) * math.sqrt(TRADING_DAYS)) if len(daily) > 1 and daily.std(ddof=1) > 0 else 0.0
    downside = daily[daily < 0]
    downside_dev = float(downside.std(ddof=1) * math.sqrt(TRADING_DAYS)) if len(downside) > 1 else 0.0
    sortino = float((daily.mean() * TRADING_DAYS) / downside_dev) if downside_dev > 0 else 0.0
    drawdown = (values / values.cummax() - 1) * 100
    max_dd = float(drawdown.min())
    calmar = float(cagr / abs(max_dd)) if max_dd < 0 else 0.0
    return {
        "total_return_pct": round(total_return, 4),
        "cagr_pct": round(cagr, 4),
        "annual_volatility_pct": round(volatility, 4),
        "sharpe_rf0": round(sharpe, 4),
        "sortino_rf0": round(sortino, 4),
        "max_drawdown_pct": round(max_dd, 4),
        "calmar": round(calmar, 4),
    }


def simulate(segment, entry_signal, exit_signal, fee, eval_start):
    cash, units, in_market = 10000.0, 0.0, False
    equity = [10000.0]
    trade_pnls = []
    entry_cost = None
    for i in range(eval_start, len(segment)):
        previous, row = segment.iloc[i - 1], segment.iloc[i]
        op, close = float(row["Open"]), float(row["Close"])
        if in_market and bool(exit_signal.loc[previous.name]):
            proceeds = units * op * (1 - fee)
            trade_pnls.append(proceeds - float(entry_cost))
            cash, units, in_market, entry_cost = proceeds, 0.0, False, None
        elif not in_market and bool(entry_signal.loc[previous.name]):
            units = cash / (op * (1 + fee))
            entry_cost = units * op * (1 + fee)
            cash, in_market = 0.0, True
        equity.append(cash + units * close)
    if in_market:
        final = units * float(segment.iloc[-1]["Close"]) * (1 - fee)
        trade_pnls.append(final - float(entry_cost))
        equity[-1] = final
    if len(equity) < 2:
        raise ValueError("Fold has insufficient evaluable bars")
    wins = [p for p in trade_pnls if p > 0]
    losses = abs(sum(p for p in trade_pnls if p < 0))
    pf = sum(wins) / losses if losses else (float("inf") if wins else 0.0)
    return equity, {
        "trades": len(trade_pnls),
        "win_rate_pct": round(100 * len(wins) / len(trade_pnls), 2) if trade_pnls else 0.0,
        "profit_factor": round(pf, 4) if math.isfinite(pf) else "infinity",
    }


def benchmark_curve(segment, fee, eval_start):
    entry = float(segment.iloc[eval_start]["Open"])
    units = 10000.0 / (entry * (1 + fee))
    marks = [
        units * float(segment.iloc[i]["Close"])
        for i in range(eval_start, len(segment))
    ]
    marks[-1] *= (1 - fee)  # charge the exit fee once, only on the final liquidation
    return [10000.0] + marks


def main():
    results, errors = [], []
    for ticker in DEFAULT_WATCHLIST:
        try:
            data = load_prices(ticker, period="5y").copy()
            if len(data) < WARMUP + 90:
                raise ValueError(f"Only {len(data)} rows; insufficient history")
            signals = make_signals(data)
            start = max(WARMUP, int(len(data) * 0.40))
            fold_size = (len(data) - start) // FOLDS
            item = {"ticker": ticker, "bars": len(data), "families": {}}
            for family in FAMILIES:
                entries, exits = signals[family]
                scenarios = []
                for fee in COSTS:
                    fold_results = []
                    for fold in range(FOLDS):
                        lo = start + fold * fold_size
                        hi = len(data) if fold == FOLDS - 1 else start + (fold + 1) * fold_size
                        segment = data.iloc[lo - WARMUP:hi]
                        strategy_curve, trade_stats = simulate(segment, entries, exits, fee, WARMUP)
                        bh_curve = benchmark_curve(segment, fee, WARMUP)
                        strat_metrics = risk_metrics(strategy_curve)
                        bh_metrics = risk_metrics(bh_curve)
                        fold_results.append({
                            "fold": fold + 1,
                            "start": str(segment.index[WARMUP].date()),
                            "end": str(segment.index[-1].date()),
                            "strategy": strat_metrics,
                            "buy_hold": bh_metrics,
                            "cagr_relative_pp": round(strat_metrics["cagr_pct"] - bh_metrics["cagr_pct"], 4),
                            **trade_stats,
                        })
                    scenarios.append({"cost_per_side_pct": fee * 100, "folds": fold_results})
                item["families"][family] = scenarios
            results.append(item)
        except Exception as exc:
            errors.append({"ticker": ticker, "error": str(exc)})
            results.append({"ticker": ticker, "error": str(exc)})

    report = {
        "version": "V14",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "risk-adjusted out-of-sample diagnostics for fixed V13 rules; no tuning",
        "method": "same three chronological folds and same entry dates as V13; prior-close signals filled at next open; long-only fully invested; buy-and-hold uses matching entry date",
        "risk_metric_definitions": {
            "sharpe_rf0": "annualised Sharpe using zero risk-free rate and daily close-to-close equity returns",
            "sortino_rf0": "annualised Sortino using zero risk-free rate and downside daily-return standard deviation",
            "calmar": "annualised CAGR divided by absolute maximum drawdown",
            "cagr_relative_pp": "strategy CAGR minus matched buy-and-hold CAGR, in percentage points",
        },
        "costs_per_side": COSTS,
        "results": results,
        "limitations": [
            "Only three folds and one five-year data window; results remain exploratory.",
            "Annualised ratios from short folds are noisy and are not forecasts.",
            "Zero risk-free rate is a simplifying convention, not a current cash yield.",
            "Yahoo daily prices may be adjusted, delayed, incomplete or revised; dividends and tax are not separately modelled.",
            "Costs are proportional assumptions; spread variation, slippage, FX, partial fills and market impact are omitted.",
            "Fully-invested strategy results are not comparable to the risk-sized production V7 system.",
            "No parameters are selected or changed by this workflow; no production or paper-state writes occur.",
        ],
    }
    (OUT / "v14-risk-report.json").write_text(json.dumps(report, indent=2))
    lines = [
        "# SAFETRADE V14 — Risk-adjusted validation",
        "",
        f"Generated UTC: {report['generated_utc']}",
        "",
        "**Research only:** fixed V13 rules, no parameter tuning, broker connection, live orders or paper-state writes.",
        "",
        "| Ticker | Family | Cost/side | Fold | Strategy CAGR | Buy/hold CAGR | Relative pp | Strategy vol | Strategy max DD | Sharpe | Calmar | Trades |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in results:
        if "error" in item:
            lines.append(f"| {item['ticker']} | — | — | — | ERROR | — | — | — | — | — | — | — |")
            continue
        for family, scenarios in item["families"].items():
            for scenario in scenarios:
                for fold in scenario["folds"]:
                    s, b = fold["strategy"], fold["buy_hold"]
                    lines.append(
                        f"| {item['ticker']} | {family} | {scenario['cost_per_side_pct']:.2f}% | {fold['fold']} | "
                        f"{s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {fold['cagr_relative_pp']:+.3f} | "
                        f"{s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | "
                        f"{s['sharpe_rf0']:.3f} | {s['calmar']:.3f} | {fold['trades']} |"
                    )
    lines += ["", "## Metric definitions"] + [f"- **{k}:** {v}" for k, v in report["risk_metric_definitions"].items()]
    lines += ["", "## Limitations"] + [f"- {x}" for x in report["limitations"]]
    (OUT / "v14-risk-report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    if errors:
        raise RuntimeError(f"V14 incomplete; ticker errors: {errors}")


if __name__ == "__main__":
    main()
