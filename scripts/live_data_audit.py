"""Opt-in live-data audit; requires OHLC_API_KEY and outbound provider access.

Run: python scripts/live_data_audit.py
This script is read-only: it does not touch paper_state.json or execute trades.
"""
from __future__ import annotations

import json
from datetime import date

import pandas as pd

from bot import DEFAULT_WATCHLIST, load_prices, load_secondary_prices
from independent_market_data import fetch_dated_usd_gbp_history
from market_data_validation import DataRejected, calculate_indicators, reconcile_ohlc


def audit_one(ticker: str) -> dict:
    primary = load_prices(ticker, period="2y")
    secondary = load_secondary_prices(ticker, period="2y")
    reconcile_ohlc(primary, secondary, ticker=ticker)

    aligned = primary.join(secondary, how="inner", lsuffix="_primary", rsuffix="_secondary")
    discrepancies = {}
    for field in ("Open", "High", "Low", "Close"):
        pct = (
            (aligned[f"{field}_primary"] - aligned[f"{field}_secondary"]).abs()
            / aligned[f"{field}_primary"].abs()
            * 100
        )
        discrepancies[field] = round(float(pct.max()), 6)

    calculated = calculate_indicators(primary)
    last = calculated.iloc[-1]
    indicator_values = {
        "close": round(float(last["Close"]), 6),
        "ema_20": round(float(last["ema_20"]), 6),
        "ema_50": round(float(last["ema_50"]), 6),
        "ema_200": round(float(last["ema_200"]), 6),
        "rsi_14": round(float(last["rsi_14"]), 6),
        "atr_14": round(float(last["atr_14"]), 6),
    }
    result = {
        "ticker": ticker,
        "status": "OHLC RECONCILED",
        "primary_provider": "Yahoo Finance",
        "secondary_provider": "OHLC.io",
        "adjustment_basis": "total_return",
        "candles_reconciled": len(aligned),
        "first_session": str(aligned.index[0].date()),
        "last_session": str(aligned.index[-1].date()),
        "max_field_discrepancy_pct": discrepancies,
        "latest_indicators": indicator_values,
    }

    if ticker in {"MSFT", "AAPL"}:
        fx = fetch_dated_usd_gbp_history(
            primary.index[0].date(),
            primary.index[-1].date(),
        )
        sessions = pd.DatetimeIndex(primary.index).normalize()
        missing = sessions.difference(pd.DatetimeIndex(fx.index).normalize())
        result["fx_provider"] = "Frankfurter (ECB reference rates)"
        result["fx_sessions_checked"] = len(sessions)
        result["fx_sessions_with_exact_date"] = len(sessions) - len(missing)
        result["fx_missing_sessions"] = [str(day.date()) for day in missing[:10]]
        result["fx_status"] = "PASS" if len(missing) == 0 else "REJECTED — exact dated rate missing"
        if primary.index[-1].normalize() in fx.index.normalize():
            result["latest_usd_gbp_rate"] = round(float(fx.loc[primary.index[-1].normalize()]), 8)
        else:
            result["latest_usd_gbp_rate"] = None
    else:
        result["fx_status"] = "NOT REQUIRED — GBP/GBp listing"
    return result


def main() -> None:
    report = {
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "paper_only": True,
        "state_file_modified": False,
        "instruments": [],
    }
    for ticker in DEFAULT_WATCHLIST:
        try:
            report["instruments"].append(audit_one(ticker))
        except DataRejected as exc:
            report["instruments"].append({
                "ticker": ticker,
                "status": "DATA REJECTED",
                "reason": str(exc),
            })
        except Exception as exc:
            report["instruments"].append({
                "ticker": ticker,
                "status": "AUDIT ERROR",
                "reason": f"{type(exc).__name__}: {exc}",
            })
    report["release_gate"] = (
        "PASS"
        if all(item.get("status") == "OHLC RECONCILED"
               and item.get("fx_status", "PASS").startswith(("PASS", "NOT REQUIRED"))
               for item in report["instruments"])
        else "NO-GO"
    )
    print(json.dumps(report, indent=2))
    if report["release_gate"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
