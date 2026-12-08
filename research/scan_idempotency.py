"""Idempotency helpers for completed daily-candle research scans."""
from __future__ import annotations

from datetime import date, datetime


def candle_session_key(ticker: str, session_date: str | date) -> str:
    if not isinstance(ticker, str):
        raise ValueError("Ticker must be a string.")
    symbol = ticker.strip().upper()
    if not symbol:
        raise ValueError("Ticker must not be blank.")
    if isinstance(session_date, datetime):
        raise ValueError("Session date must not include a time.")
    if isinstance(session_date, date):
        day = session_date
    elif isinstance(session_date, str):
        try:
            day = date.fromisoformat(session_date)
        except ValueError as exc:
            raise ValueError("Session date must be an ISO calendar date.") from exc
    else:
        raise ValueError("Session date must be a date or ISO calendar date.")
    return f"{symbol}|{day.isoformat()}"


def has_processed_candle(state: dict, ticker: str, session_date: str | date) -> bool:
    ledger = state.get("processed_candles", {})
    if not isinstance(ledger, dict) or any(
        not isinstance(key, str) or value is not True
        for key, value in ledger.items()
    ):
        raise ValueError("Processed-candle ledger is malformed.")
    return candle_session_key(ticker, session_date) in ledger


def mark_candle_processed(
    state: dict, ticker: str, session_date: str | date
) -> None:
    ledger = state.setdefault("processed_candles", {})
    if not isinstance(ledger, dict) or any(
        not isinstance(key, str) or value is not True
        for key, value in ledger.items()
    ):
        raise ValueError("Processed-candle ledger is malformed.")
    ledger[candle_session_key(ticker, session_date)] = True
