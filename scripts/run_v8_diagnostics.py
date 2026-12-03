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
from bot import DEFAULT_WATCHLIST, load_prices, indicators, run_backtest, _simulate_backtest, _trade_stats

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)

# Candidate rules are selected using development data only. The final 30% is
# held back and evaluated once for the selected candidate, reducing holdout leakage.
CANDIDATES = [
    {"name": "V7_baseline", "min_adx": 20.0, "rsi_min": 45, "rsi_max": 68, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 3.0},
    {"name": "ADX15", "min_adx": 15.0, "rsi_min": 45, "rsi_max": 68, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 3.0},
    {"name": "ADX25", "min_adx": 25.0, "rsi_min": 45, "rsi_max": 68, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 3.0},
    {"name": "RSI40_65", "min_adx": 20.0, "rsi_min": 40, "rsi_max": 65, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 3.0},
    {"name": "RSI50_70", "min_adx": 20.0, "rsi_min": 50, "rsi_max": 70, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 3.0},
    {"name": "Wider_initial_stop", "min_adx": 20.0, "rsi_min": 45, "rsi_max": 68, "rsi_exit": 45, "initial_atr_multiple": 2.5, "trailing_atr_multiple": 3.0},
    {"name": "Tighter_trailing_stop", "min_adx": 20.0, "rsi_min": 45, "rsi_max": 68, "rsi_exit": 45, "initial_atr_multiple": 2.0, "trailing_atr_multiple": 2.0},
]

def finite(v):
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False

def apply_candidate(candidate):
    for key in ("min_adx", "rsi_min", "rsi_max", "rsi_exit", "initial_atr_multiple", "trailing_atr_multiple"):
        bot.CONFIG[key] = candidate[key]

def main():
    base_config = copy.deepcopy(bot.CONFIG)
    all_rows = []
    for ticker in DEFAULT_WATCHLIST:
        try:
            raw = load_prices(ticker, period="5y")
            data = indicators(raw)
            if len(data) < 600:
                raise ValueError(f"Only {len(data)} valid indicator rows; need at least 600.")
            boundary = int(len(data) * 0.70)
            development = data.iloc[:boundary].copy()
            holdout = data.iloc[boundary - 1:].copy()

            candidate_rows = []
            for candidate in CANDIDATES:
                apply_candidate(candidate)
                result = run_backtest(development)
                stats = result["test_stats"]
                pf = stats["profit_factor"]
                # Rank only on the internal development validation segment.
                # A modest drawdown penalty discourages fragile high-return candidates.
                score = (result["test_return_pct"] - 0.5 * abs(result["test_max_drawdown_pct"]))
                eligible = stats["trade_count"] >= 8 and ((finite(pf) and pf > 0) or pf == float("inf"))
                candidate_rows.append({
                    "name": candidate["name"],
                    "candidate": candidate,
                    "validation_return_pct": round(result["test_return_pct"], 3),
                    "validation_profit_factor": round(float(pf), 3) if finite(pf) else "infinity",
                    "validation_trades": int(stats["trade_count"]),
                    "validation_max_drawdown_pct": round(result["test_max_drawdown_pct"], 3),
                    "score": round(score, 3),
                    "eligible": eligible,
                })

            eligible_rows = [r for r in candidate_rows if r["eligible"]]
            if not eligible_rows:
                selected = next(r for r in candidate_rows if r["name"] == "V7_baseline")
                selection_note = "No candidate met the minimum validation trade/PF screen; baseline retained."
            else:
                selected = max(eligible_rows, key=lambda r: r["score"])
                selection_note = "Selected on development validation data only; not proof of future edge."

            baseline_candidate = next(r["candidate"] for r in candidate_rows if r["name"] == "V7_baseline")
            apply_candidate(baseline_candidate)
            baseline_curve, baseline_dd, baseline_trades = _simulate_backtest(holdout)
            baseline_return = (float(baseline_curve.iloc[-1]) / 10000.0 - 1.0) * 100
            baseline_stats = _trade_stats(baseline_trades)
            baseline_pf = baseline_stats["profit_factor"]

            apply_candidate(selected["candidate"])
            holdout_curve, holdout_dd, holdout_trades = _simulate_backtest(holdout)
            holdout_return = (float(holdout_curve.iloc[-1]) / 10000.0 - 1.0) * 100
            holdout_stats = _trade_stats(holdout_trades)
            holdout_pf = holdout_stats["profit_factor"]
            holdout_buy_hold = (float(holdout["Close"].iloc[-1]) / float(holdout["Close"].iloc[0]) - 1.0) * 100
            holdout_gate = (
                holdout_return > 0
                and finite(holdout_pf) and holdout_pf > 1.20
                and holdout_stats["trade_count"] >= 20
                and abs(holdout_dd) <= 5.0
            )
            all_rows.append({
                "ticker": ticker,
                "status": "HOLDOUT_PASS" if holdout_gate else "HOLDOUT_FAIL",
                "bars": int(len(data)),
                "development_bars": int(len(development)),
                "holdout_start": str(holdout.index[0].date()),
                "selected_candidate": selected["name"],
                "selection_note": selection_note,
                "holdout_return_pct": round(holdout_return, 3),
                "holdout_buy_hold_pct": round(holdout_buy_hold, 3),
                "v7_baseline_holdout_return_pct": round(baseline_return, 3),
                "v7_baseline_holdout_profit_factor": round(float(baseline_pf), 3) if finite(baseline_pf) else "infinity",
                "v7_baseline_holdout_trades": int(baseline_stats["trade_count"]),
                "v7_baseline_holdout_max_drawdown_pct": round(baseline_dd, 3),
                "selected_vs_v7_return_delta_pct": round(holdout_return - baseline_return, 3),
                "holdout_profit_factor": round(float(holdout_pf), 3) if finite(holdout_pf) else "infinity",
                "holdout_trades": int(holdout_stats["trade_count"]),
                "holdout_win_rate_pct": round(holdout_stats["win_rate_pct"], 2),
                "holdout_max_drawdown_pct": round(holdout_dd, 3),
                "candidates": candidate_rows,
            })
        except Exception as exc:
            all_rows.append({"ticker": ticker, "status": "ERROR", "error": str(exc)})
        finally:
            bot.CONFIG.clear()
            bot.CONFIG.update(copy.deepcopy(base_config))

    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "research only; no brokerage access, live orders, or paper-account writes",
        "method": "70% development / 30% untouched holdout; candidate choice uses an internal chronological validation split inside development only",
        "candidates": [c["name"] for c in CANDIDATES],
        "results": all_rows,
        "all_tickers_holdout_passed": bool(all_rows) and all(r["status"] == "HOLDOUT_PASS" for r in all_rows),
    }
    (OUT / "v8-diagnostics.json").write_text(json.dumps(report, indent=2, default=str))
    lines = [
        "# SAFETRADE AI V8 — Strategy diagnostics",
        "",
        f"Generated UTC: {report['generated_utc']}",
        "",
        "**Research only:** no Trading 212 access, live orders, or paper-account changes.",
        "",
        "Candidates were ranked using development data only. The final 30% was held back and evaluated once for the selected candidate.",
        "",
        "| Ticker | Selected candidate | Selected holdout | V7 baseline holdout | Return delta | PF | Trades | Max DD | Result |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in all_rows:
        lines.append(
            f"| {r['ticker']} | {r.get('selected_candidate', '—')} | "
            f"{r.get('holdout_return_pct', '—')}% | {r.get('v7_baseline_holdout_return_pct', '—')}% | "
            f"{r.get('selected_vs_v7_return_delta_pct', '—')}% | {r.get('holdout_profit_factor', '—')} | "
            f"{r.get('holdout_trades', '—')} | {r.get('holdout_max_drawdown_pct', '—')}% | {r['status']} |"
        )
        if r.get("error"):
            lines.append(f"\nError for {r['ticker']}: {r['error']}\n")
        if r.get("candidates"):
            lines += ["", f"### {r['ticker']} development validation"]
            lines.append("| Candidate | Validation return | PF | Trades | Max DD | Score |")
            lines.append("|---|---:|---:|---:|---:|---:|")
            for c in r["candidates"]:
                lines.append(f"| {c['name']} | {c['validation_return_pct']}% | {c['validation_profit_factor']} | {c['validation_trades']} | {c['validation_max_drawdown_pct']}% | {c['score']} |")
    lines += [
        "",
        f"**All-ticker holdout gate:** {'PASSED' if report['all_tickers_holdout_passed'] else 'NOT PASSED'}",
        "",
        "Holdout gate: positive return, profit factor > 1.20, at least 20 closed trades, and maximum drawdown no worse than 5%.",
        "",
        "A passing historical holdout is still not proof of a durable edge and does not authorise live trading. Further forward paper testing is required.",
    ]
    (OUT / "v8-diagnostics.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
