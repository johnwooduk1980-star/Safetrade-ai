"""Idempotent transaction commit/recovery for the isolated paper-state store.

The mutator must only change the supplied in-memory state. It must not perform
network calls or external side effects: those cannot be made atomic with JSON
file replacement. This module is research-only until explicitly integrated.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from typing import Any, Callable

from research.revisioned_json_store import (
    CommitOutcomeUnknown,
    ConcurrentStateUpdate,
)


class TransactionIdConflict(ValueError):
    """A transaction ID was reused for a different request."""


class TransactionOutcomeUnresolved(RuntimeError):
    """The store could not be read after an uncertain commit; do not replay."""


def _fingerprint(request: Any) -> str:
    try:
        encoded = json.dumps(
            request, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Transaction request must be finite JSON data.") from exc
    return hashlib.sha256(encoded).hexdigest()


def _existing_result(state: dict[str, Any], transaction_id: str, fingerprint: str):
    ledger = state.get("applied_transactions", {})
    if not isinstance(ledger, dict):
        raise ValueError("Applied-transaction ledger is malformed.")
    existing = ledger.get(transaction_id)
    if existing is None:
        return None
    if not isinstance(existing, dict) or existing.get("fingerprint") != fingerprint:
        raise TransactionIdConflict(
            "Transaction ID already exists with a different request fingerprint."
        )
    return {
        "status": "already_committed",
        "transaction_id": transaction_id,
        "revision": None,
        "state": state,
    }


def commit_transaction(
    store: Any,
    state: dict[str, Any],
    expected_revision: int | str | None,
    transaction_id: str,
    request: Any,
    mutate: Callable[[dict[str, Any]], Any],
) -> dict[str, Any]:
    """Apply once, persist with CAS, and reconcile uncertain outcomes by ID.

    On a retry after process restart, the durable transaction ledger makes the
    operation idempotent. If replacement may have happened but durability is
    uncertain, reload first. Never replay when a newer revision is present and
    the transaction ID is absent.
    """
    if not isinstance(transaction_id, str) or not transaction_id.strip():
        raise ValueError("Transaction ID must be a non-empty string.")
    transaction_id = transaction_id.strip()
    fingerprint = _fingerprint(request)

    existing = _existing_result(state, transaction_id, fingerprint)
    if existing is not None:
        existing["revision"] = expected_revision
        return existing

    working = deepcopy(state)
    result = mutate(working)
    ledger = working.setdefault("applied_transactions", {})
    if not isinstance(ledger, dict):
        raise ValueError("Applied-transaction ledger is malformed.")
    # Recheck the copied state in case a mutator touched the ledger.
    if transaction_id in ledger:
        raise TransactionIdConflict("Mutator attempted to reuse a transaction ID.")
    ledger[transaction_id] = {"fingerprint": fingerprint}

    try:
        revision = store.compare_and_swap(expected_revision, working)
        return {
            "status": "committed",
            "transaction_id": transaction_id,
            "revision": revision,
            "state": working,
            "result": result,
        }
    except ConcurrentStateUpdate:
        latest, latest_revision = store.read()
        existing = _existing_result(latest, transaction_id, fingerprint)
        if existing is not None:
            existing["revision"] = latest_revision
            return existing
        raise
    except CommitOutcomeUnknown as uncertain:
        try:
            latest, latest_revision = store.read()
        except Exception as read_error:
            raise TransactionOutcomeUnresolved(
                f"Cannot establish transaction {transaction_id!r} outcome. "
                "Do not replay until the state store can be read."
            ) from read_error

        existing = _existing_result(latest, transaction_id, fingerprint)
        if existing is not None:
            existing["status"] = "committed_recovered"
            existing["revision"] = latest_revision
            existing["result"] = result
            return existing

        if latest_revision != expected_revision:
            raise ConcurrentStateUpdate(
                "State advanced but this transaction ID is absent; reload and "
                "reconcile rather than replaying against a newer revision."
            ) from uncertain

        # The attempted revision is not visible. One CAS retry is safe: if
        # another writer wins after the read, compare-and-swap rejects it.
        try:
            revision = store.compare_and_swap(expected_revision, working)
            return {
                "status": "committed_after_reconcile",
                "transaction_id": transaction_id,
                "revision": revision,
                "state": working,
                "result": result,
            }
        except CommitOutcomeUnknown as second_uncertain:
            try:
                latest, latest_revision = store.read()
            except Exception as read_error:
                raise TransactionOutcomeUnresolved(
                    f"Cannot establish transaction {transaction_id!r} outcome "
                    "after a second uncertain commit. Do not replay."
                ) from read_error
            existing = _existing_result(latest, transaction_id, fingerprint)
            if existing is not None:
                existing["status"] = "committed_recovered"
                existing["revision"] = latest_revision
                existing["result"] = result
                return existing
            raise TransactionOutcomeUnresolved(
                f"Transaction {transaction_id!r} is not visible after a second "
                "uncertain commit. Do not replay automatically."
            ) from second_uncertain
