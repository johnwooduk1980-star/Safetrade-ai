"""Durable order-intent journal and conservative uncertain-commit recovery.

This module does not submit, retry, amend or cancel broker orders. Its purpose is
to preserve intent before any future broker-write capability is considered and
to prevent duplicate submissions after a crash or timeout.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any

from research.revisioned_json_store import RevisionedJsonStore


VALID_STATUSES = {
    "PREPARED", "SUBMISSION_STARTED", "ACKNOWLEDGED", "UNCERTAIN",
    "RECONCILED", "REJECTED",
}


def _utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Intent timestamps must include a timezone.")
    return parsed.astimezone(timezone.utc)


class OrderIntentJournal:
    """Revisioned, crash-durable journal using the existing atomic CAS store."""

    def __init__(self, path: str):
        self.store = RevisionedJsonStore(path)

    def _update(self, intent_id: str, updater) -> dict[str, Any]:
        state, revision = self.store.read()
        intents = state.setdefault("intents", {})
        if not isinstance(intents, dict) or intent_id not in intents:
            raise KeyError(f"Unknown order intent: {intent_id}")
        record = dict(intents[intent_id])
        updater(record)
        if record.get("status") not in VALID_STATUSES:
            raise ValueError("Invalid order intent status.")
        intents[intent_id] = record
        self.store.compare_and_swap(revision, state)
        return record

    def prepare(self, intent: dict[str, Any]) -> dict[str, Any]:
        required = ("intent_id", "ticker", "side", "order_type", "quantity", "created_at")
        if not isinstance(intent, dict) or any(k not in intent for k in required):
            raise ValueError("Order intent is missing required fields.")
        intent_id = intent["intent_id"]
        if not isinstance(intent_id, str) or not intent_id.strip():
            raise ValueError("intent_id must be a non-empty string.")
        if intent["side"] not in {"BUY", "SELL"}:
            raise ValueError("side must be BUY or SELL.")
        if intent["order_type"] not in {"MARKET", "LIMIT", "STOP", "STOP_LIMIT"}:
            raise ValueError("Unsupported order type.")
        if isinstance(intent["quantity"], bool):
            raise ValueError("quantity must be a finite positive number.")
        try:
            quantity = float(intent["quantity"])
        except (TypeError, ValueError, OverflowError):
            raise ValueError("quantity must be a finite positive number.") from None
        if not math.isfinite(quantity) or quantity <= 0:
            raise ValueError("quantity must be a finite positive number.")
        _utc(intent["created_at"])
        state, revision = self.store.read()
        intents = state.setdefault("intents", {})
        if not isinstance(intents, dict):
            raise ValueError("Order intent journal is malformed.")
        if intent_id in intents:
            raise ValueError("Duplicate intent_id; refusing to overwrite an existing intent.")
        record = {
            **intent,
            "quantity": quantity,
            "status": "PREPARED",
            "broker_order_id": None,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        intents[intent_id] = record
        self.store.compare_and_swap(revision, state)
        return record

    def mark_submission_started(self, intent_id: str) -> dict[str, Any]:
        def update(record):
            if record["status"] != "PREPARED":
                raise ValueError("Only PREPARED intents can enter submission.")
            record["status"] = "SUBMISSION_STARTED"
            record["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(intent_id, update)

    def mark_uncertain(self, intent_id: str) -> dict[str, Any]:
        def update(record):
            if record["status"] not in {"SUBMISSION_STARTED", "UNCERTAIN"}:
                raise ValueError("Only started submissions can be marked uncertain.")
            record["status"] = "UNCERTAIN"
            record["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(intent_id, update)

    def mark_acknowledged(self, intent_id: str, broker_order_id: int) -> dict[str, Any]:
        if isinstance(broker_order_id, bool) or not isinstance(broker_order_id, int):
            raise ValueError("Broker order ID must be an integer.")
        def update(record):
            if record["status"] not in {"SUBMISSION_STARTED", "UNCERTAIN"}:
                raise ValueError("Intent is not awaiting a broker acknowledgement.")
            record["status"] = "ACKNOWLEDGED"
            record["broker_order_id"] = broker_order_id
            record["updated_at"] = datetime.now(timezone.utc).isoformat()
        return self._update(intent_id, update)

    def recover_after_restart(self) -> list[dict[str, Any]]:
        state, _ = self.store.read()
        intents = state.get("intents", {})
        if not isinstance(intents, dict):
            raise ValueError("Order intent journal is malformed.")
        for intent_id, record in intents.items():
            if not isinstance(intent_id, str) or not isinstance(record, dict):
                raise ValueError("Order intent journal contains a malformed record.")
            if record.get("status") not in VALID_STATUSES:
                raise ValueError("Order intent journal contains an invalid status.")
        recovered = []
        for intent_id, record in intents.items():
            if record.get("status") == "SUBMISSION_STARTED":
                recovered.append(self.mark_uncertain(intent_id))
            elif record.get("status") == "UNCERTAIN":
                recovered.append(record)
        return recovered


def _flatten_order(row: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    order = row.get("order", row)
    if not isinstance(order, dict):
        return None
    instrument = order.get("instrument")
    ticker = order.get("ticker")
    if ticker is None and isinstance(instrument, dict):
        ticker = instrument.get("ticker")
    return {
        "id": order.get("id"),
        "ticker": ticker,
        "side": order.get("side"),
        "type": order.get("type"),
        "quantity": order.get("quantity"),
        "createdAt": order.get("createdAt"),
        "status": order.get("status"),
    }


def recover_uncertain_intent(
    intent: dict[str, Any],
    pending_orders: list[dict[str, Any]],
    historical_orders: list[dict[str, Any]],
    *,
    history_complete: bool,
    window_seconds: int = 180,
) -> dict[str, Any]:
    """Find a unique broker-side match; never authorize an automatic retry."""
    if not isinstance(intent, dict):
        raise ValueError("Intent must be an object.")
    if not isinstance(pending_orders, list) or not isinstance(historical_orders, list):
        raise ValueError("Broker order snapshots must be lists.")
    if not isinstance(history_complete, bool):
        raise ValueError("history_complete must be boolean.")
    if (isinstance(window_seconds, bool) or not isinstance(window_seconds, int)
            or window_seconds <= 0):
        raise ValueError("window_seconds must be a positive integer.")
    intent_time = _utc(intent["created_at"])
    expected_quantity = float(intent["quantity"])
    candidates: dict[int, dict[str, Any]] = {}
    for raw in pending_orders + historical_orders:
        order = _flatten_order(raw)
        if not order or isinstance(order.get("id"), bool) or not isinstance(order.get("id"), int):
            continue
        if (order.get("ticker") != intent.get("ticker")
                or order.get("side") != intent.get("side")
                or order.get("type") != intent.get("order_type")):
            continue
        try:
            quantity = float(order.get("quantity"))
            created = _utc(order.get("createdAt"))
        except (TypeError, ValueError, OverflowError):
            continue
        if quantity != expected_quantity:
            continue
        if abs((created - intent_time).total_seconds()) > window_seconds:
            continue
        candidates[order["id"]] = order

    matches = list(candidates.values())
    if len(matches) == 1:
        status, matched_id = "MATCHED_NO_RETRY", matches[0]["id"]
    elif len(matches) > 1:
        status, matched_id = "AMBIGUOUS_MANUAL_REVIEW", None
    elif history_complete:
        status, matched_id = "NOT_OBSERVED_MANUAL_REVIEW", None
    else:
        status, matched_id = "HISTORY_INCOMPLETE_MANUAL_REVIEW", None
    return {
        "status": status,
        "broker_order_id": matched_id,
        "candidate_count": len(matches),
        "automatic_retry_allowed": False,
        "reason": (
            "A matching broker order was found; do not submit again."
            if len(matches) == 1 else
            "Multiple possible orders exist; manual investigation is required."
            if len(matches) > 1 else
            "No match was observed, but absence is not proof that submission failed; "
            "manual review is required."
        ),
    }
