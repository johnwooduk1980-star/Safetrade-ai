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
from bot import load_prices

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)
UNIVERSE = ["VUSA.L", "MSFT", "AAPL"]  # one S&P 500 ETF; avoid duplicate VUSA/VUAG exposure
COSTS = [0.001, 0.0025, 0.005]
WARMUP = 260
FOLDS = 3
TRADING_DAYS = 252


def metrics(values):
    s = pd.Series(values, dtype=float)
    if len(s) < 3 or (s <= 0).any():
        raise ValueError("Equity series must contain at least three positive values")
    r = s.pct_change().dropna()
    years = max(len(r) / TRADING_DAYS, 1 / TRADING_DAYS)
    cagr = ((s.iloc[-1] / s.iloc[0]) ** (1 / years) - 1) * 100
    vol = float(r.std(ddof=1) * math.sqrt(TRADING_DAYS) * 100) if len(r) > 1 else 0.0
    sharpe = float(r.mean() / r.std(ddof=1) * math.sqrt(TRADING_DAYS)) if len(r) > 1 and r.std(ddof=1) else 0.0
    dd = float((s / s.cummax() - 1).min() * 100)
    return {
        "total_return_pct": round((s.iloc[-1] / s.iloc[0] - 1) * 100, 4),
        "cagr_pct": round(cagr, 4),
        "annual_volatility_pct": round(vol, 4),
        "sharpe_rf0": round(sharpe, 4),
        "max_drawdown_pct": round(dd, 4),
    }


def make_weights(prices, start, end):
    close = prices.xs("Close", axis=1, level=1)
    momentum = close / close.shift(252) - 1
    sma200 = close.rolling(200).mean()
    target = pd.DataFrame(0.0, index=prices.index, columns=UNIVERSE)
    current = pd.Series(0.0, index=UNIVERSE)
    for i in range(start, end):
        date = prices.index[i]
        if i > start and date.month != prices.index[i - 1].month:
            previous = prices.index[i - 1]
            eligible = [
                ticker for ticker in UNIVERSE
                if pd.notna(momentum.loc[previous, ticker])
                and momentum.loc[previous, ticker] > 0
                and close.loc[previous, ticker] > sma200.loc[previous, ticker]
            ]
            current[:] = 0.0
            if eligible:
                current.loc[eligible] = 1.0 / len(eligible)
        target.loc[date] = current
    return target


def run_portfolio(prices, start, end, fee):
    weights = make_weights(prices, start - WARMUP, end)
    opens = prices.xs("Open", axis=1, level=1)
    dates = prices.index[start:end]
    equity = 10000.0
    curve = [equity]
    turnovers = []
    previous = pd.Series(0.0, index=UNIVERSE)
    for idx in range(start, end - 1):
        date, next_date = prices.index[idx], prices.index[idx + 1]
        w = weights.loc[date]
        turnover = float((w - previous).abs().sum())
        equity *= max(0.0, 1.0 - turnover * fee)
        daily = opens.loc[next_date] / opens.loc[date] - 1
        portfolio_return = float((w * daily).sum())
        equity *= (1.0 + portfolio_return)
        curve.append(equity)
        turnovers.append(turnover)
        previous = w.copy()
    # Liquidate any open allocation at final open and charge exit costs.
    final_weights = weights.loc[prices.index[end - 1]]
    exit_turnover = float(final_weights.abs().sum())
    equity *= max(0.0, 1.0 - exit_turnover * fee)
    curve[-1] = equity
    return curve, {
        "rebalance_events": sum(1 for x in turnovers if x > 0),
        "mean_turnover_per_day": round(sum(turnovers) / max(1, len(turnovers)), 5),
        "invested_days_pct": round(100 * sum(1 for x in weights.loc[dates].sum(axis=1) > 0) / len(dates), 2),
    }


def run_equal_weight_benchmark(prices, start, end, fee):
    opens = prices.xs("Open", axis=1, level=1)
    dates = prices.index[start:end]
    initial = opens.loc[dates[0]]
    units = (10000.0 / len(UNIVERSE)) / initial
    curve = [10000.0]
    for idx in range(start, end - 1):
        date, next_date = prices.index[idx], prices.index[idx + 1]
        value = float((units * opens.loc[next_date]).sum())
        curve.append(value)
    # Entry and exit cost applied once per side, not on daily marks.
    curve = [x * (1 - fee) / (1 + fee) for x in curve]
    return curve


def main():
    frames, errors = {}, []
    for ticker in UNIVERSE:
        try:
            raw = load_prices(ticker, period="5y")[["Open", "Close"]].copy()
            raw = raw.rename(columns={"Open": (ticker, "Open"), "Close": (ticker, "Close")})
            frames[ticker] = raw
        except Exception as exc:
            errors.append({"ticker": ticker, "error": str(exc)})
    if errors or len(frames) != len(UNIVERSE):
        raise RuntimeError(f"V15 data incomplete: {errors}")
    wide = pd.concat(frames.values(), axis=1).sort_index()
    wide.columns = pd.MultiIndex.from_tuples(wide.columns)
    wide = wide.dropna()
    if len(wide) < WARMUP + 90:
        raise RuntimeError(f"Only {len(wide)} aligned rows; insufficient history")
    start = max(WARMUP, int(len(wide) * 0.40))
    fold_size = (len(wide) - start) // FOLDS
    results = []
    for fee in COSTS:
        folds = []
        for k in range(FOLDS):
            lo = start + k * fold_size
            hi = len(wide) if k == FOLDS - 1 else start + (k + 1) * fold_size
            # Include warm-up history; only score the forward fold.
            seg_start = lo - WARMUP
            strategy_curve, turnover_stats = run_portfolio(wide, lo, hi, fee)
            benchmark_curve = run_equal_weight_benchmark(wide, lo, hi, fee)
            folds.append({
                "fold": k + 1,
                "start": str(wide.index[lo].date()),
                "end": str(wide.index[hi - 1].date()),
                "strategy": metrics(strategy_curve),
                "equal_weight_buy_hold": metrics(benchmark_curve),
                "cagr_relative_pp": round(metrics(strategy_curve)["cagr_pct"] - metrics(benchmark_curve)["cagr_pct"], 4),
                **turnover_stats,
            })
        results.append({"cost_per_side_pct": fee * 100, "folds": folds})
    report = {
        "version": "V15",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "universe": UNIVERSE,
        "rule": "At each month start, use prior trading day's 12-month momentum and 200-day SMA. Equal-weight assets with positive momentum and close above 200-day SMA; otherwise hold cash. Rebalance monthly only.",
        "execution": "Signals use prior close; weights apply to next-open-to-following-open returns; proportional costs charged on one-way turnover at rebalance and final liquidation.",
        "costs_per_side": COSTS,
        "results": results,
        "limitations": [
            "Three chronological folds over one five-year data window; exploratory only.",
            "No cash interest, dividends beyond auto-adjusted Yahoo prices, taxes, FX costs, slippage or market impact.",
            "Open-to-open execution is a simplifying assumption and does not model spreads or partial fills.",
            "Three assets are a small, concentrated universe; this is not a diversified portfolio recommendation.",
            "The 12-month momentum and 200-day trend thresholds are fixed in advance; no parameter tuning is performed.",
            "A promising historical result requires an untouched holdout and at least 8-12 weeks of forward paper validation.",
            "No production settings or paper account state are read or modified.",
        ],
    }
    (OUT / "v15-portfolio-report.json").write_text(json.dumps(report, indent=2))
    lines = [
        "# SAFETRADE V15 — Monthly momentum portfolio research",
        "",
        f"Generated UTC: {report['generated_utc']}",
        "",
        f"Universe: {', '.join(UNIVERSE)}",
        "",
        report["rule"],
        "",
        "| Cost/side | Fold | Dates | Strategy CAGR | Equal-weight B&H CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Rebalances |",
        "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario in results:
        for fold in scenario["folds"]:
            s, b = fold["strategy"], fold["equal_weight_buy_hold"]
            lines.append(
                f"| {scenario['cost_per_side_pct']:.2f}% | {fold['fold']} | {fold['start']} to {fold['end']} | "
                f"{s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {fold['cagr_relative_pp']:+.3f} | "
                f"{s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | "
                f"{s['sharpe_rf0']:.3f} | {fold['invested_days_pct']:.1f}% | {fold['rebalance_events']} |"
            )
    lines += ["", "## Limitations"] + [f"- {x}" for x in report["limitations"]]
    (OUT / "v15-portfolio-report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
