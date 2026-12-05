"""Strict normalization of Trading 212 account and position responses."""
from __future__ import annotations

import math
from typing import Any

from integrations.instrument_mapping import InstrumentMappingError


class BrokerSnapshotError(ValueError):
    """Raised when broker data is incomplete, inconsistent or unsafe to reconcile."""


def _number(value: Any, field: str, *, minimum: float | None = None) -> float:
    if isinstance(value, bool):
        raise BrokerSnapshotError(f"Broker field {field} must be numeric.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise BrokerSnapshotError(f"Broker field {field} must be numeric.") from None
    if not math.isfinite(result) or (minimum is not None and result < minimum):
        raise BrokerSnapshotError(f"Broker field {field} is outside valid bounds.")
    return result


def normalize_account_summary(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise BrokerSnapshotError("Account summary must be an object.")
    currency = raw.get("currency")
    cash = raw.get("cash")
    if not isinstance(currency, str) or len(currency) != 3 or not currency.isalpha():
        raise BrokerSnapshotError("Account summary has an invalid primary currency.")
    if not isinstance(cash, dict):
        raise BrokerSnapshotError("Account summary cash section must be an object.")
    available = _number(cash.get("availableToTrade"), "cash.availableToTrade", minimum=0)
    reserved = _number(cash.get("reservedForOrders"), "cash.reservedForOrders", minimum=0)
    in_pies = _number(cash.get("inPies"), "cash.inPies", minimum=0)
    total_value = _number(raw.get("totalValue"), "totalValue", minimum=0)
    investments = raw.get("investments")
    if not isinstance(investments, dict):
        raise BrokerSnapshotError("Account summary investments section must be an object.")
    invested_value = _number(
        investments.get("currentValue"), "investments.currentValue", minimum=0
    )
    if total_value + 0.01 < available + reserved + in_pies:
        raise BrokerSnapshotError("Account total value is inconsistent with cash components.")
    return {
        "currency": currency.upper(),
        "available_to_trade": available,
        "reserved_for_orders": reserved,
        "cash_in_pies": in_pies,
        "total_value": total_value,
        "investments_current_value": invested_value,
        "cash_for_reconciliation": available + reserved,
        "cash_fully_reconcilable": in_pies <= 0.01,
    }


def normalize_positions(
    raw: Any,
    broker_to_local_symbol: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise BrokerSnapshotError("Positions response must be a list.")
    mapping = broker_to_local_symbol or {}
    result = []
    seen: set[str] = set()
    for index, row in enumerate(raw):
        if not isinstance(row, dict):
            raise BrokerSnapshotError(f"Position {index} must be an object.")
        instrument = row.get("instrument")
        if not isinstance(instrument, dict):
            raise BrokerSnapshotError(f"Position {index} is missing instrument metadata.")
        ticker = instrument.get("ticker")
        isin = instrument.get("isin")
        currency = instrument.get("currency")
        if not isinstance(ticker, str) or not ticker.strip():
            raise BrokerSnapshotError(f"Position {index} has no instrument ticker.")
        ticker = ticker.strip()
        if ticker in seen:
            raise BrokerSnapshotError(f"Duplicate broker position ticker: {ticker}.")
        seen.add(ticker)
        if not isinstance(isin, str) or len(isin) != 12:
            raise BrokerSnapshotError(f"Position {ticker} has invalid ISIN metadata.")
        if not isinstance(currency, str) or len(currency) != 3:
            raise BrokerSnapshotError(f"Position {ticker} has invalid instrument currency.")
        quantity = _number(row.get("quantity"), f"{ticker}.quantity", minimum=0)
        _number(row.get("averagePricePaid"), f"{ticker}.averagePricePaid", minimum=0)
        _number(row.get("currentPrice"), f"{ticker}.currentPrice", minimum=0)
        wallet = row.get("walletImpact")
        if not isinstance(wallet, dict):
            raise BrokerSnapshotError(f"Position {ticker} is missing walletImpact.")
        wallet_currency = wallet.get("currency")
        if not isinstance(wallet_currency, str) or len(wallet_currency) != 3:
            raise BrokerSnapshotError(f"Position {ticker} has invalid wallet currency.")
        _number(wallet.get("currentValue"), f"{ticker}.walletImpact.currentValue", minimum=0)
        _number(wallet.get("totalCost"), f"{ticker}.walletImpact.totalCost", minimum=0)
        if ticker not in mapping:
            raise InstrumentMappingError(
                f"Position {ticker} has no verified local watchlist mapping."
            )
        result.append({
            "ticker": mapping[ticker],
            "broker_ticker": ticker,
            "isin": isin.upper(),
            "instrument_currency": currency.upper(),
            "quantity": quantity,
            "wallet_currency": wallet_currency.upper(),
        })
    return result
