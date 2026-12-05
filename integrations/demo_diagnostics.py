"""Safe, read-only Trading 212 DEMO diagnostics.

This module deliberately returns counts and field-presence metadata only.
It never persists broker data, mutates PaperBroker, or submits orders.
"""
from __future__ import annotations

from typing import Any

ACCOUNT_FIELDS = (
    "currency",
    "cash",
    "free",
    "blocked",
    "investments",
    "totalValue",
)
POSITION_FIELDS = (
    "ticker",
    "quantity",
    "averagePrice",
    "currentPrice",
    "currency",
)
ORDER_FIELDS = ("id", "ticker", "status", "type")


def _field_presence(payload: dict[str, Any], fields: tuple[str, ...]) -> dict[str, bool]:
    return {field: field in payload for field in fields}


def collect_demo_diagnostics(client: Any) -> dict[str, Any]:
    """Fetch four read-only endpoints and return a privacy-minimised report.

    Exceptions are reduced to their type. No raw API payload or exception
    message is returned, because either may contain private account information.
    Calls are manual-trigger suitable; this function never retries.
    """
    report: dict[str, Any] = {
        "environment": "DEMO",
        "read_only": True,
        "paper_broker_mutated": False,
        "checks": {},
    }
    try:
        account = client.account_summary()
        instruments = client.instruments()
        positions = client.positions()
        pending = client.pending_orders()

        if not isinstance(account, dict):
            raise ValueError("Unexpected account summary shape")
        if not isinstance(instruments, list):
            raise ValueError("Unexpected instruments shape")
        if not isinstance(positions, list):
            raise ValueError("Unexpected positions shape")
        if not isinstance(pending, list):
            raise ValueError("Unexpected pending orders shape")

        position_shape_ok = all(
            isinstance(item, dict) for item in positions
        )
        pending_shape_ok = all(
            isinstance(item, dict) for item in pending
        )
        instrument_shape_ok = all(
            isinstance(item, dict) for item in instruments
        )
        report["checks"] = {
            "account_summary_received": True,
            "account_fields_present": _field_presence(account, ACCOUNT_FIELDS),
            "instruments_received": True,
            "instrument_records_are_objects": instrument_shape_ok,
            "positions_received": True,
            "position_records_are_objects": position_shape_ok,
            "position_field_presence": [
                _field_presence(item, POSITION_FIELDS)
                for item in positions
                if isinstance(item, dict)
            ],
            "pending_orders_received": True,
            "pending_order_records_are_objects": pending_shape_ok,
            "pending_order_field_presence": [
                _field_presence(item, ORDER_FIELDS)
                for item in pending
                if isinstance(item, dict)
            ],
            "instrument_count": len(instruments),
            "position_count": len(positions),
            "pending_order_count": len(pending),
        }
        report["status"] = (
            "SHAPE_CHECKS_PASSED"
            if instrument_shape_ok and position_shape_ok and pending_shape_ok
            else "MANUAL_REVIEW_REQUIRED"
        )
    except Exception as exc:
        report["status"] = "UNAVAILABLE_MANUAL_REVIEW"
        report["error_type"] = type(exc).__name__
        report["checks"] = {}
    return report
