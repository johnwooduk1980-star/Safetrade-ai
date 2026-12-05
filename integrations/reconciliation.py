"""Read-only reconciliation between normalized broker and paper-ledger snapshots.

This module intentionally accepts a canonical snapshot rather than guessing
Trading 212's evolving raw response fields. The caller must map a broker
position to {ticker, quantity} and supply broker cash in the account's primary
currency. No input object is mutated and no persistence or order API is called.
"""
from __future__ import annotations

import math
from typing import Any


class ReconciliationInputError(ValueError):
    """Raised when a snapshot is incomplete or unsafe to compare."""


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ReconciliationInputError(f"{field} must be a finite number.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ReconciliationInputError(f"{field} must be a finite number.") from None
    if not math.isfinite(number):
        raise ReconciliationInputError(f"{field} must be a finite number.")
    return number


def _positions(rows: Any, source: str) -> dict[str, float]:
    if not isinstance(rows, list):
        raise ReconciliationInputError(f"{source} positions must be a list.")
    result: dict[str, float] = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ReconciliationInputError(f"{source} position {index} must be an object.")
        ticker = row.get("ticker")
        if not isinstance(ticker, str) or not ticker.strip():
            raise ReconciliationInputError(f"{source} position {index} has no ticker.")
        key = ticker.strip().upper()
        if key in result:
            raise ReconciliationInputError(f"{source} contains duplicate ticker {key}.")
        quantity = _finite_number(row.get("quantity"), f"{source} {key} quantity")
        if quantity < 0:
            raise ReconciliationInputError(f"{source} {key} quantity cannot be negative.")
        result[key] = quantity
    return result


def reconcile_snapshots(
    local_state: dict[str, Any],
    broker_positions: list[dict[str, Any]],
    broker_cash: Any,
    *,
    quantity_tolerance: float = 1e-8,
    cash_tolerance: float = 0.01,
    broker_currency: str = "GBP",
    local_currency: str = "GBP",
    pending_orders: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare normalized snapshots; return differences without changing either.

    Cash is compared only when both currency labels match. Pending orders are
    reported separately and always require review; they are never netted against
    positions because an order may be partially filled or cancelled.
    """
    if not isinstance(local_state, dict):
        raise ReconciliationInputError("Local paper state must be an object.")
    for name, tolerance in (("quantity_tolerance", quantity_tolerance),
                            ("cash_tolerance", cash_tolerance)):
        value = _finite_number(tolerance, name)
        if value < 0:
            raise ReconciliationInputError(f"{name} cannot be negative.")
    if not isinstance(local_currency, str) or not isinstance(broker_currency, str):
        raise ReconciliationInputError("Currency labels must be strings.")
    local_ccy, broker_ccy = local_currency.upper(), broker_currency.upper()
    if len(local_ccy) != 3 or len(broker_ccy) != 3:
        raise ReconciliationInputError("Currency labels must be three-letter codes.")

    local_raw = local_state.get("positions", {})
    if not isinstance(local_raw, dict):
        raise ReconciliationInputError("Local positions must be an object.")
    local_rows = []
    for ticker, position in local_raw.items():
        if not isinstance(position, dict):
            raise ReconciliationInputError(f"Local position {ticker} must be an object.")
        local_rows.append({"ticker": ticker, "quantity": position.get("quantity")})

    local = _positions(local_rows, "Local")
    broker = _positions(broker_positions, "Broker")
    differences = []
    for ticker in sorted(set(local) | set(broker)):
        local_qty, broker_qty = local.get(ticker, 0.0), broker.get(ticker, 0.0)
        delta = broker_qty - local_qty
        if abs(delta) > quantity_tolerance:
            differences.append({
                "ticker": ticker,
                "local_quantity": local_qty,
                "broker_quantity": broker_qty,
                "broker_minus_local": delta,
                "status": "broker_only" if ticker not in local else (
                    "local_only" if ticker not in broker else "quantity_mismatch"
                ),
            })

    local_cash = _finite_number(local_state.get("cash"), "Local cash")
    broker_cash_value = _finite_number(broker_cash, "Broker cash")
    cash_comparable = local_ccy == broker_ccy
    cash_delta = broker_cash_value - local_cash if cash_comparable else None

    if pending_orders is not None and not isinstance(pending_orders, list):
        raise ReconciliationInputError("Pending orders must be a list.")
    pending_count = len(pending_orders or [])
    cash_matches = cash_comparable and abs(cash_delta) <= cash_tolerance
    matched = not differences and cash_matches and pending_count == 0

    return {
        "status": "MATCH" if matched else "REVIEW_REQUIRED",
        "positions_match": not differences,
        "position_differences": differences,
        "cash": {
            "comparable": cash_comparable,
            "local": local_cash,
            "broker": broker_cash_value,
            "currency": local_ccy if cash_comparable else None,
            "broker_currency": broker_ccy,
            "broker_minus_local": cash_delta,
            "matches": cash_matches,
        },
        "pending_orders": {
            "count": pending_count,
            "requires_review": pending_count > 0,
        },
        "safe_to_auto_trade": False,
        "note": "Read-only comparison only; any difference or pending order requires manual reconciliation.",
    }
