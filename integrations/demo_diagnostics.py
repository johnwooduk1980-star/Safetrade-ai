"""Read-only Trading 212 DEMO schema, identity and reconciliation diagnostics.

The service never persists broker data, mutates PaperBroker, or submits orders.
Only the verified watchlist instrument identifiers and sanitised status/counts
are returned for display; account values and position quantities are not exposed.
"""
from __future__ import annotations

from typing import Any

from integrations.broker_snapshot import (
    normalize_account_summary,
    normalize_positions,
    reconcile_trading212_snapshot,
)
from integrations.instrument_mapping import resolve_watchlist_instruments


def _present(payload: dict[str, Any], fields: tuple[str, ...]) -> dict[str, bool]:
    return {field: field in payload for field in fields}


def collect_demo_diagnostics(
    client: Any, *, local_state: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Fetch DEMO evidence, validate exact schema and optionally compare read-only.

    Exception messages and raw account payloads are never returned. The optional
    local_state is read only and used solely for a cross-ledger comparison; it is
    never changed or written back.
    """
    report: dict[str, Any] = {
        "environment": "DEMO",
        "read_only": True,
        "paper_broker_mutated": False,
        "checks": {},
    }
    try:
        account_raw = client.account_summary()
        instruments_raw = client.instruments()
        positions_raw = client.positions()
        pending_raw = client.pending_orders()

        if not isinstance(account_raw, dict):
            raise ValueError("Unexpected account summary shape")
        if not isinstance(instruments_raw, list):
            raise ValueError("Unexpected instrument metadata shape")
        if not isinstance(positions_raw, list):
            raise ValueError("Unexpected positions shape")
        if not isinstance(pending_raw, list):
            raise ValueError("Unexpected pending orders shape")

        # Validate the exact field layout required by the existing strict adapter.
        account = normalize_account_summary(account_raw)
        mapping = resolve_watchlist_instruments(instruments_raw)
        broker_to_local = {
            value["ticker"]: symbol for symbol, value in mapping.items()
        }
        normalized_positions = normalize_positions(positions_raw, broker_to_local)

        mapping_rows = [
            {
                "watchlist_symbol": symbol,
                "broker_ticker": value["ticker"],
                "isin": value["isin"],
                "instrument_type": value["type"],
                "trading_currency": value["currencyCode"],
                "uniquely_resolved": True,
            }
            for symbol, value in sorted(mapping.items())
        ]

        report["checks"] = {
            "account_schema_valid": True,
            "account_currency": account["currency"],
            "cash_fully_reconcilable": account["cash_fully_reconcilable"],
            "account_required_fields_present": {
                "currency": "currency" in account_raw,
                "cash.availableToTrade": isinstance(account_raw.get("cash"), dict)
                    and "availableToTrade" in account_raw["cash"],
                "cash.reservedForOrders": isinstance(account_raw.get("cash"), dict)
                    and "reservedForOrders" in account_raw["cash"],
                "cash.inPies": isinstance(account_raw.get("cash"), dict)
                    and "inPies" in account_raw["cash"],
                "investments.currentValue": isinstance(account_raw.get("investments"), dict)
                    and "currentValue" in account_raw["investments"],
                "totalValue": "totalValue" in account_raw,
            },
            "instrument_metadata_schema_valid": True,
            "watchlist_instruments_uniquely_resolved": len(mapping_rows),
            "watchlist_instrument_mappings": mapping_rows,
            "positions_schema_valid": True,
            "positions_count": len(positions_raw),
            "positions_mapped_to_watchlist": len(normalized_positions),
            "pending_orders_count": len(pending_raw),
            "pending_orders_require_manual_review": len(pending_raw) > 0,
        }

        if local_state is not None:
            # Read-only comparison only; never copy broker values into paper state.
            reconciliation = reconcile_trading212_snapshot(
                local_state,
                account_raw,
                positions_raw,
                pending_raw,
                mapping,
                local_currency="GBP",
            )
            report["checks"]["paper_vs_demo_reconciliation"] = {
                "status": reconciliation["status"],
                "positions_match": reconciliation["positions_match"],
                "position_difference_count": len(
                    reconciliation["position_differences"]
                ),
                "cash_comparable": reconciliation["cash"]["comparable"],
                "cash_matches": reconciliation["cash"]["matches"],
                "pending_order_count": reconciliation["pending_orders"]["count"],
                "safe_to_auto_trade": False,
            }
        reconciliation_needs_review = (
            local_state is not None
            and report["checks"]["paper_vs_demo_reconciliation"]["status"] != "MATCH"
        )
        report["status"] = (
            "VALIDATED_READ_ONLY"
            if account["cash_fully_reconcilable"]
            and not pending_raw
            and not reconciliation_needs_review
            else "VALIDATED_WITH_MANUAL_REVIEW"
        )
    except Exception as exc:
        report["status"] = "UNAVAILABLE_MANUAL_REVIEW"
        report["error_type"] = type(exc).__name__
        report["checks"] = {}
    return report
