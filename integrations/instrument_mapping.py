"""Explicit Yahoo/watchlist to Trading 212 instrument identity mapping.

ISIN identifies the security/share class; the broker ticker is always resolved
from the authenticated account instrument list. Never synthesize broker tickers.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WatchlistIdentity:
    yahoo_symbol: str
    isin: str
    instrument_type: str
    currency_code: str


WATCHLIST_IDENTITIES = (
    WatchlistIdentity("VUSA.L", "IE00B3XXRP09", "ETF", "GBP"),
    WatchlistIdentity("VUAG.L", "IE00BFMXXD54", "ETF", "GBP"),
    WatchlistIdentity("MSFT", "US5949181045", "STOCK", "USD"),
    WatchlistIdentity("AAPL", "US0378331005", "STOCK", "USD"),
)


class InstrumentMappingError(ValueError):
    """Raised when a broker instrument cannot be mapped uniquely and safely."""


def _required_text(row: dict[str, Any], field: str, source: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise InstrumentMappingError(f"{source} instrument is missing {field}.")
    return value.strip()


def resolve_watchlist_instruments(
    instruments: Any,
    identities: tuple[WatchlistIdentity, ...] = WATCHLIST_IDENTITIES,
) -> dict[str, dict[str, str]]:
    """Resolve each configured symbol by exact ISIN, type and trading currency.

    The returned broker ticker is copied from the API metadata. Zero or multiple
    matches fail closed; name similarity and ticker suffix guessing are forbidden.
    """
    if not isinstance(instruments, list):
        raise InstrumentMappingError("Trading 212 instruments response must be a list.")

    validated: list[dict[str, str]] = []
    seen_tickers: set[str] = set()
    for index, row in enumerate(instruments):
        if not isinstance(row, dict):
            raise InstrumentMappingError(f"Instrument row {index} must be an object.")
        ticker = _required_text(row, "ticker", f"Row {index}")
        isin = _required_text(row, "isin", f"Row {index}").upper()
        currency = _required_text(row, "currencyCode", f"Row {index}").upper()
        instrument_type = _required_text(row, "type", f"Row {index}").upper()
        name = _required_text(row, "name", f"Row {index}")
        if ticker in seen_tickers:
            raise InstrumentMappingError(f"Duplicate broker ticker in metadata: {ticker}.")
        seen_tickers.add(ticker)
        if len(currency) != 3 or len(isin) != 12:
            raise InstrumentMappingError(f"Malformed instrument identity in row {index}.")
        validated.append({
            "ticker": ticker,
            "isin": isin,
            "currencyCode": currency,
            "type": instrument_type,
            "name": name,
        })

    resolved: dict[str, dict[str, str]] = {}
    for identity in identities:
        candidates = [
            row for row in validated
            if row["isin"] == identity.isin
            and row["type"] == identity.instrument_type
            and row["currencyCode"] == identity.currency_code
        ]
        if not candidates:
            raise InstrumentMappingError(
                f"No account-accessible Trading 212 instrument uniquely matches "
                f"{identity.yahoo_symbol} ({identity.isin}, "
                f"{identity.currency_code}, {identity.instrument_type})."
            )
        if len(candidates) != 1:
            raise InstrumentMappingError(
                f"Ambiguous Trading 212 instrument match for {identity.yahoo_symbol}: "
                f"{len(candidates)} candidates."
            )
        row = candidates[0]
        resolved[identity.yahoo_symbol] = {
            "ticker": row["ticker"],
            "isin": row["isin"],
            "currencyCode": row["currencyCode"],
            "type": row["type"],
            "name": row["name"],
        }
    return resolved


def map_local_symbol_to_broker_ticker(
    symbol: str, mapping: dict[str, dict[str, str]]
) -> str:
    if not isinstance(symbol, str) or symbol not in mapping:
        raise InstrumentMappingError(f"No verified broker mapping for local symbol {symbol!r}.")
    return mapping[symbol]["ticker"]
