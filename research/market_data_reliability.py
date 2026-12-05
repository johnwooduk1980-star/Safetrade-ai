"""Fail-closed helpers for market-data reliability.

These helpers are deterministic and provider-agnostic. They deliberately do
not infer an exchange for an unknown ticker or permit future FX observations.
"""
from __future__ import annotations

import math
from typing import Mapping

import pandas as pd


# Explicitly reviewed symbol-to-calendar mapping. Extend only with a verified
# exchange assignment; suffix-based guesses are intentionally not used.
EXCHANGE_CALENDAR_BY_TICKER: Mapping[str, str] = {
    "VUSA.L": "XLON",
    "VUAG.L": "XLON",
    "MSFT": "XNYS",
    "AAPL": "XNYS",
    "NVDA": "XNYS",
    "AMZN": "XNYS",
    "GOOGL": "XNYS",
    "GOOG": "XNYS",
    "META": "XNYS",
    "TSLA": "XNYS",
    "SPY": "XNYS",
    "QQQ": "XNYS",
    "GLD": "XNYS",
    "TLT": "XNYS",
}


def exchange_calendar_for(ticker: str) -> str:
    """Return a verified calendar or fail closed for unknown instruments."""
    symbol = str(ticker).strip().upper()
    try:
        return EXCHANGE_CALENDAR_BY_TICKER[symbol]
    except KeyError as exc:
        raise ValueError(
            f"No verified exchange-calendar mapping for {ticker}; "
            "refusing to assume an exchange."
        ) from exc


def select_point_in_time_fx(asset_time, observations: pd.DataFrame, *, max_age) -> pd.Series:
    """Select the latest FX observation at or before asset_time.

    max_age must be supplied by the caller after considering the relevant FX
    session calendar. This function never forward-fills across an unbounded
    gap and never selects a future observation.
    """
    asset = pd.Timestamp(asset_time)
    if pd.isna(asset) or asset.tzinfo is None:
        raise ValueError("Asset timestamp must be valid and timezone-aware.")
    asset = asset.tz_convert("UTC")
    if not isinstance(observations, pd.DataFrame) or not {"timestamp", "rate"} <= set(observations):
        raise ValueError("FX observations require timestamp and rate columns.")
    fx = observations[["timestamp", "rate"]].copy()
    parsed = [pd.Timestamp(value) for value in fx["timestamp"]]
    if any(pd.isna(value) or value.tzinfo is None for value in parsed):
        raise ValueError("FX timestamps must be valid and timezone-aware.")
    fx["timestamp"] = pd.to_datetime(parsed, utc=True, errors="raise")
    if fx["timestamp"].duplicated().any():
        raise ValueError("Duplicate FX observation timestamps.")
    fx["rate"] = pd.to_numeric(fx["rate"], errors="coerce")
    rates = fx["rate"].to_numpy(dtype=float)
    if not all(math.isfinite(value) and value > 0 for value in rates):
        raise ValueError("FX rates must be finite and positive.")
    fx = fx.loc[fx["timestamp"] <= asset].sort_values("timestamp")
    if fx.empty:
        raise ValueError("No FX observation exists at or before asset timestamp.")
    selected = fx.iloc[-1]
    age = asset - selected["timestamp"]
    if age > pd.Timedelta(max_age):
        raise ValueError("FX observation is stale for the applicable FX session.")
    return pd.Series({"timestamp": selected["timestamp"], "rate": float(selected["rate"]), "age": age})


def validate_daily_ohlc(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate daily OHLC rows without silently accepting partial/malformed data."""
    required = ["Open", "High", "Low", "Close"]
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("Price provider returned no rows.")
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Price provider omitted columns: {', '.join(missing)}")
    result = frame.copy()
    if result.index.has_duplicates:
        raise ValueError("Price provider returned duplicate timestamps.")
    if not result.index.is_monotonic_increasing:
        raise ValueError("Price provider returned timestamps out of order.")
    if result[required].isna().any().any():
        raise ValueError("Price provider returned incomplete OHLC rows.")
    for column in required:
        result[column] = pd.to_numeric(result[column], errors="coerce")
    values = result[required].to_numpy(dtype=float)
    if not all(math.isfinite(value) and value > 0 for row in values for value in row):
        raise ValueError("Price provider returned non-finite or non-positive OHLC.")
    invalid = (
        (result["High"] < result[["Open", "Close", "Low"]].max(axis=1))
        | (result["Low"] > result[["Open", "Close", "High"]].min(axis=1))
    )
    if invalid.any():
        raise ValueError("Price provider returned inconsistent OHLC candles.")
    return result
