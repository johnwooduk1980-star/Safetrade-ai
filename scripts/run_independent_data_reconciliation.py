from __future__ import annotations

import json
from datetime import datetime
from io import StringIO
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

INSTRUMENTS = {
    "VUSA.L": "VUSA.UK",
    "VUAG.L": "VUAG.UK",
    "MSFT": "MSFT.US",
    "AAPL": "AAPL.US",
}
MIN_COMMON_CANDLES = 250
MAX_OHLC_DIFFERENCE_PCT = 1.0
OUT = Path("test-results")
OUT.mkdir(exist_ok=True)


def yahoo_frame(ticker: str) -> pd.DataFrame:
    frame = yf.download(
        ticker, period="5y", interval="1d", auto_adjust=False,
        actions=False, progress=False, threads=False,
    )
    if frame.empty:
        raise ValueError("Yahoo returned no daily candles.")
    if isinstance(frame.columns, pd.MultiIndex):
        if ticker in frame.columns.get_level_values(-1):
            frame = frame.xs(ticker, axis=1, level=-1)
        else:
            frame.columns = frame.columns.get_level_values(0)
    return frame[["Open", "High", "Low", "Close"]].copy()


def stooq_frame(symbol: str) -> pd.DataFrame:
    url = f"https://stooq.com/q/d/l/?s={symbol}&i=d"
    request = Request(url, headers={"User-Agent": "SAFETRADE-independent-audit/1.0"})
    with urlopen(request, timeout=30) as response:
        raw = response.read().decode("utf-8")
    if not raw.lstrip().lower().startswith("date,"):
        preview = raw[:180].replace("\n", " ")
        raise ValueError(
            f"Stooq did not return CSV for {symbol}; response begins: {preview!r}. "
            "Possible access challenge, rate limit or provider-side block."
        )
    frame = pd.read_csv(StringIO(raw))
    if frame.empty or not {"Date", "Open", "High", "Low", "Close"}.issubset(frame.columns):
        raise ValueError(f"Stooq returned an empty or malformed CSV response for {symbol}.")
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce").dt.normalize()
    return frame.set_index("Date")[["Open", "High", "Low", "Close"]].sort_index()


def validate_frame(name: str, frame: pd.DataFrame, cutoff):
    data = frame.copy()
    index = pd.to_datetime(data.index, errors="coerce")
    if getattr(index, "tz", None) is not None:
        index = index.tz_convert("UTC").tz_localize(None)
    data.index = index.normalize()
    data = data.loc[(~data.index.isna()) & (data.index < pd.Timestamp(cutoff))]
    if data.index.has_duplicates:
        duplicates = int(data.index.duplicated(keep=False).sum())
        raise ValueError(f"{name} contains {duplicates} rows on duplicate daily dates.")
    values = data[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce")
    missing = values.isna().any(axis=1)
    nonpositive = (values <= 0).any(axis=1)
    invalid_ohlc = (
        (values["High"] < values[["Open", "Low", "Close"]].max(axis=1))
        | (values["Low"] > values[["Open", "High", "Close"]].min(axis=1))
    )
    rejected = {
        "missing_ohlc_rows": int(missing.sum()),
        "nonpositive_ohlc_rows": int((nonpositive & ~missing).sum()),
        "impossible_ohlc_rows": int((invalid_ohlc & ~missing & ~nonpositive).sum()),
    }
    valid = values.loc[~(missing | nonpositive | invalid_ohlc)].copy()
    if valid.empty:
        raise ValueError(f"{name} has no valid completed OHLC rows; rejected={rejected}.")
    return valid, rejected


def main() -> None:
    cutoff = datetime.now(ZoneInfo("Europe/London")).date()
    results = []
    for ticker, stooq_symbol in INSTRUMENTS.items():
        try:
            yahoo, yahoo_rejected = validate_frame("Yahoo", yahoo_frame(ticker), cutoff)
            stooq, stooq_rejected = validate_frame("Stooq", stooq_frame(stooq_symbol), cutoff)
            common = yahoo.index.intersection(stooq.index).sort_values()
            if len(common) < MIN_COMMON_CANDLES:
                raise ValueError(
                    f"Only {len(common)} common completed sessions; "
                    f"{MIN_COMMON_CANDLES} required."
                )
            left = yahoo.loc[common]
            right = stooq.loc[common]
            differences = ((left - right).abs() / right.abs()) * 100
            max_diff = {
                column: float(differences[column].max())
                for column in ["Open", "High", "Low", "Close"]
            }
            mismatches = {
                column: int((differences[column] > MAX_OHLC_DIFFERENCE_PCT).sum())
                for column in ["Open", "High", "Low", "Close"]
            }
            passed = all(value <= MAX_OHLC_DIFFERENCE_PCT for value in max_diff.values())
            results.append({
                "ticker": ticker,
                "stooq_symbol": stooq_symbol,
                "status": "PASS" if passed else "FAIL",
                "common_completed_candles": len(common),
                "yahoo_rejected_rows": yahoo_rejected,
                "stooq_rejected_rows": stooq_rejected,
                "first_common_date": str(common[0].date()),
                "last_common_date": str(common[-1].date()),
                "max_ohlc_difference_pct": max_diff,
                "ohlc_mismatch_counts_over_1pct": mismatches,
            })
        except Exception as exc:
            results.append({"ticker": ticker, "status": "ERROR", "error": str(exc)})

    report = {
        "generated_utc": datetime.utcnow().isoformat() + "Z",
        "mode": "read-only market-data reconciliation; no broker access or order placement",
        "providers": ["Yahoo Finance", "Stooq"],
        "invalid_rows_policy": "Invalid OHLC rows are excluded from comparison and explicitly counted; duplicate dates fail closed.",
        "cutoff_exclusive_london_date": str(cutoff),
        "minimum_common_completed_candles": MIN_COMMON_CANDLES,
        "maximum_ohlc_difference_pct": MAX_OHLC_DIFFERENCE_PCT,
        "results": results,
        "all_instruments_passed": len(results) == len(INSTRUMENTS)
            and all(item["status"] == "PASS" for item in results),
        "limitations": [
            "Yahoo and Stooq symbol mapping must be checked against instrument identity.",
            "A reconciliation pass is not a guarantee that either provider is error-free.",
            "Corporate-action adjustments and venue-specific calendars can create legitimate differences.",
            "This script does not generate trading signals or place orders.",
        ],
    }
    path = OUT / "independent-data-reconciliation.json"
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if not report["all_instruments_passed"]:
        raise SystemExit("Independent data reconciliation did not pass for every instrument.")


if __name__ == "__main__":
    main()
