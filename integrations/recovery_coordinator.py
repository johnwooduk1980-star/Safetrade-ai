"""Orchestrate read-only broker evidence collection for uncertain intents."""
from __future__ import annotations
from typing import Any
from integrations.history_pagination import collect_historical_orders
from integrations.order_recovery import recover_uncertain_intent

def recover_uncertain_intent_from_client(
    intent: dict[str, Any], client: Any, *, history_limit: int = 50, max_history_pages: int = 100
) -> dict[str, Any]:
    """Use pending orders plus every history page; failures never authorize retry."""
    try:
        pending = client.pending_orders()
        history = collect_historical_orders(
            client.historical_orders, limit=history_limit, max_pages=max_history_pages
        )
        if not history.complete:
            raise RuntimeError("Historical order collection was not complete.")
        result = recover_uncertain_intent(
            intent, pending, list(history.items), history_complete=True
        )
        result["history_pages_fetched"] = history.pages_fetched
        result["history_complete"] = True
        return result
    except Exception as exc:
        return {
            "status": "RECOVERY_UNAVAILABLE_MANUAL_REVIEW",
            "automatic_retry_allowed": False,
            "history_complete": False,
            "error_type": type(exc).__name__,
            "reason": "Broker evidence could not be verified completely. Do not resubmit; resolve the API issue and investigate manually.",
        }
