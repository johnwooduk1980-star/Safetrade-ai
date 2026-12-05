"""Independent historical market-data and FX adapters.

OHLC.io is deliberately a separate vendor from Yahoo Finance. Credentials are
read only from OHLC_API_KEY; no key is embedded in source or logs.
Frankfurter supplies dated ECB reference FX observations (not a spot fallback).
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd

from market_data_validation import DataRejected

OHLC_BASE_URL = "https://api.ohlc.io/v1"
FRANKFURTER_BASE_URL = "https://api.frankfurter.dev/v1"
DEFAULT_TIMEOUT = 15


def _request_json(url: str, *, headers: dict | None = None, timeout: int = DEFAULT_TIMEOUT) -> dict:
    request = Request(url, headers={"Accept": "application/json", **(headers or {})})
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise DataRejected(f"DATA REJECTED: provider HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise DataRejected(f"DATA REJECTED: provider request failed: {exc}") from exc
    if not isinstance(payload, dict):
        raise DataRejected("DATA REJECTED: provider returned an invalid response envelope")
    return payload


def ohlc_symbol(ticker: str) -> str:
    """Map the four configured instruments to exchange-qualified provider IDs."""
    symbol = ticker.upper().strip()
    mapping = {
        "VUSA.L": "XLON:VUSA",
        "VUAG.L": "XLON:VUAG",
        "MSFT": "XNAS:MSFT",
        "AAPL": "XNAS:AAPL",
    }
    if symbol not in mapping:
        raise DataRejected(f"DATA REJECTED: no independent-provider mapping for {ticker}")
    return mapping[symbol]


def fetch_ohlc_history(
    ticker: str,
    *,
    start: date,
    end: date | None = None,
    api_key: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> pd.DataFrame:
    """Fetch every page of total-return adjusted daily OHLC from OHLC.io."""
    key = api_key or os.getenv("OHLC_API_KEY")
    if not key:
        raise DataRejected("DATA REJECTED: OHLC_API_KEY is not configured")
    end = end or date.today()
    if start > end:
        raise DataRejected("DATA REJECTED: independent-provider date range is inverted")

    params = {
        "symbols": ohlc_symbol(ticker),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "adjustment": "total_return",
        "order": "asc",
        "limit": "500",
    }
    rows: list[dict] = []
    cursor = None
    while True:
        page_params = dict(params)
        if cursor:
            page_params["cursor"] = cursor
        url = f"{OHLC_BASE_URL}/eod?{urlencode(page_params)}"
        payload = _request_json(
            url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=timeout,
        )
        data = payload.get("data")
        if not isinstance(data, list):
            raise DataRejected(f"DATA REJECTED: malformed OHLC.io data for {ticker}")
        rows.extend(data)
        meta = payload.get("meta") or {}
        errors = meta.get("errors") or []
        if errors:
            raise DataRejected(f"DATA REJECTED: OHLC.io reported {errors!r} for {ticker}")
        cursor = meta.get("next_cursor")
        if not cursor:
            break
        if len(rows) > 10000:
            raise DataRejected("DATA REJECTED: OHLC.io pagination exceeded safety limit")

    if not rows:
        raise DataRejected(f"DATA REJECTED: OHLC.io returned no history for {ticker}")
    frame = pd.DataFrame(rows)
    required = ["date", "open", "high", "low", "close"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise DataRejected(f"DATA REJECTED: OHLC.io response missing {missing!r}")
    frame = frame.rename(columns={
        "date": "Date", "open": "Open", "high": "High",
        "low": "Low", "close": "Close",
    })
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame = frame.set_index("Date").sort_index()
    return frame[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce")



def fetch_dated_usd_gbp_history(
    start: date,
    end: date,
    *,
    timeout: int = DEFAULT_TIMEOUT,
) -> pd.Series:
    """Fetch a dated USD/GBP reference-rate series without forward filling."""
    if start > end:
        raise DataRejected("DATA REJECTED: FX date range is inverted")
    range_text = f"{start.isoformat()}..{end.isoformat()}"
    params = urlencode({"base": "USD", "symbols": "GBP"})
    payload = _request_json(
        f"{FRANKFURTER_BASE_URL}/{range_text}?{params}",
        timeout=timeout,
    )
    rates = payload.get("rates")
    if not isinstance(rates, dict) or not rates:
        raise DataRejected("DATA REJECTED: FX provider returned no dated history")
    values = {}
    for day, row in rates.items():
        if not isinstance(row, dict) or "GBP" not in row:
            continue
        try:
            value = float(row["GBP"])
        except (TypeError, ValueError):
            continue
        if pd.notna(value) and value > 0:
            values[pd.Timestamp(day)] = value
    if not values:
        raise DataRejected("DATA REJECTED: FX provider returned no valid USD/GBP observations")
    return pd.Series(values, name="Close", dtype="float64").sort_index()



def fetch_dated_usd_gbp_rate(
    session: pd.Timestamp,
    *,
    timeout: int = DEFAULT_TIMEOUT,
) -> float:
    """Fetch exactly the requested ECB reference date; never carry rates forward."""
    day = pd.Timestamp(session).tz_localize(None).normalize().date()
    url = f"{FRANKFURTER_BASE_URL}/{day.isoformat()}?{urlencode({'base': 'USD', 'symbols': 'GBP'})}"
    payload = _request_json(url, timeout=timeout)
    if payload.get("date") != day.isoformat():
        raise DataRejected(f"DATA REJECTED: FX provider date mismatch for {day}")
    rates = payload.get("rates") or {}
    rate = rates.get("GBP")
    try:
        value = float(rate)
    except (TypeError, ValueError) as exc:
        raise DataRejected(f"DATA REJECTED: no dated USD/GBP rate for {day}") from exc
    if not pd.notna(value) or value <= 0:
        raise DataRejected(f"DATA REJECTED: invalid dated USD/GBP rate for {day}")
    return value
