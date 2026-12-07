"""Fail-closed validation for completed daily OHLC candles."""
from __future__ import annotations

from datetime import datetime
from math import isfinite
from zoneinfo import ZoneInfo

import pandas as pd


def exchange_timezone(ticker: str) -> str:
    """Return an explicitly supported exchange timezone for the current watchlist."""
    symbol = str(ticker).strip().upper()
    if symbol.endswith(".L"):
        return "Europe/London"
    if symbol in {
        "MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA",
    }:
        return "America/New_York"
    raise ValueError(
        f"Cannot determine the exchange timezone for {symbol!r}; "
        "add an explicit exchange mapping before using this instrument."
    )


def validate_completed_daily_bars(
    frame: pd.DataFrame,
    ticker: str,
    now: datetime | None = None,
) -> pd.DataFrame:
    """Validate OHLC integrity and exclude today's still-forming daily candle.

    Naive provider timestamps are interpreted as exchange-local daily labels.
    Timezone-aware timestamps are converted to the instrument's exchange zone.
    Holidays/weekends are naturally allowed: no synthetic missing sessions are
    inserted, and the last prior-session candle remains eligible.
    """
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError(f"No daily candles available for {ticker}.")
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError(f"Daily price index for {ticker} must be datetime-based.")
    if frame.index.hasnans:
        raise ValueError(f"Daily price timestamps for {ticker} contain invalid values.")
    if frame.index.has_duplicates:
        raise ValueError(f"Duplicate daily candles returned for {ticker}.")
    if not frame.index.is_monotonic_increasing:
        raise ValueError(f"Daily candles for {ticker} are not in chronological order.")

    required = ["Open", "High", "Low", "Close"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing OHLC columns for {ticker}: {', '.join(missing)}")

    timezone_name = exchange_timezone(ticker)
    exchange_tz = ZoneInfo(timezone_name)
    if now is None:
        local_now = datetime.now(exchange_tz)
    else:
        if now.tzinfo is None:
            raise ValueError("The validation clock must be timezone-aware.")
        local_now = now.astimezone(exchange_tz)

    # A daily index is a session-date label, not an intraday instant.
    # Preserve its calendar date even when a provider attaches UTC midnight;
    # converting UTC midnight to New York would incorrectly shift it backward.
    session_dates = pd.Index(frame.index.date)
    if session_dates.has_duplicates:
        raise ValueError(f"Multiple daily candles share a session date for {ticker}.")

    today = local_now.date()
    if any(session_date > today for session_date in session_dates):
        raise ValueError(f"Future-dated daily candles returned for {ticker}.")

    # Conservatively exclude the current exchange date, even if a provider
    # publishes a partial daily bar after the market opens.
    completed = frame.loc[session_dates < today].copy()
    if completed.empty:
        raise ValueError(f"No completed daily candles available for {ticker}.")

    try:
        values = completed[required].astype(float).to_numpy()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Non-numeric OHLC values returned for {ticker}.") from exc

    if not all(isfinite(float(value)) for row in values for value in row):
        raise ValueError(f"Non-finite or missing OHLC values returned for {ticker}.")
    if (values <= 0).any():
        raise ValueError(f"Non-positive OHLC values returned for {ticker}.")

    # Column order is Open, High, Low, Close.
    opens, highs, lows, closes = values.T
    if ((highs < opens) | (highs < lows) | (highs < closes)).any():
        raise ValueError(f"Invalid high/low OHLC relationship returned for {ticker}.")
    if ((lows > opens) | (lows > highs) | (lows > closes)).any():
        raise ValueError(f"Invalid low/high OHLC relationship returned for {ticker}.")

    return completed
