"""Fault-injection tests for idempotent transaction recovery."""
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.revisioned_json_store import (  # noqa: E402
    CommitOutcomeUnknown,
    ConcurrentStateUpdate,
    RevisionedJsonStore,
)
from research.transaction_commit import (  # noqa: E402
    TransactionIdConflict,
    TransactionOutcomeUnresolved,
    commit_transaction,
)


class TransactionCommitRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper-state.json"
        self.store = RevisionedJsonStore(self.path)
        self.state, self.revision = self.store.read()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def debit(state):
        state["cash"] = state.get("cash", 50.0) - 5.0
        state.setdefault("trades", []).append({"id": "T-1", "amount": 5.0})
        return "debit-applied"

    def test_normal_commit_records_id_and_advances_revision(self):
        result = commit_transaction(
            self.store, self.state, self.revision, "T-1",
            {"side": "BUY", "ticker": "MSFT", "quantity": 0.5}, self.debit,
        )
        self.assertEqual(result["status"], "committed")
        self.assertEqual(result["revision"], 1)
        self.assertEqual(result["state"]["cash"], 45.0)
        persisted, revision = self.store.read()
        self.assertEqual(revision, 1)
        self.assertEqual(persisted["cash"], 45.0)
        self.assertIn("T-1", persisted["applied_transactions"])

    def test_process_restart_retry_does_not_apply_transaction_twice(self):
        request = {"side": "BUY", "ticker": "MSFT", "quantity": 0.5}
        first = commit_transaction(
            self.store, self.state, self.revision, "T-1", request, self.debit
        )
        restarted_state, restarted_revision = RevisionedJsonStore(self.path).read()
        calls = []
        def must_not_run(state):
            calls.append("called")
            return self.debit(state)
        retry = commit_transaction(
            RevisionedJsonStore(self.path), restarted_state, restarted_revision,
            "T-1", request, must_not_run,
        )
        self.assertEqual(first["status"], "committed")
        self.assertEqual(retry["status"], "already_committed")
        self.assertEqual(calls, [])
        persisted, revision = self.store.read()
        self.assertEqual(revision, 1)
        self.assertEqual(persisted["cash"], 45.0)
        self.assertEqual(len(persisted["trades"]), 1)

    def test_same_id_with_different_request_is_rejected(self):
        request = {"side": "BUY", "ticker": "MSFT", "quantity": 0.5}
        commit_transaction(
            self.store, self.state, self.revision, "T-1", request, self.debit
        )
        persisted, revision = self.store.read()
        with self.assertRaises(TransactionIdConflict):
            commit_transaction(
                self.store, persisted, revision, "T-1",
                {"side": "BUY", "ticker": "AAPL", "quantity": 1.0}, self.debit,
            )

    def test_exception_after_replace_is_reconciled_as_committed(self):
        real_cas = self.store.compare_and_swap
        def commit_then_raise(expected, state):
            real_cas(expected, state)
            raise CommitOutcomeUnknown(self.path, 1)
        with patch.object(self.store, "compare_and_swap", side_effect=commit_then_raise):
            result = commit_transaction(
                self.store, self.state, self.revision, "T-1",
                {"side": "BUY", "ticker": "MSFT", "quantity": 0.5}, self.debit,
            )
        self.assertEqual(result["status"], "committed_recovered")
        persisted, revision = self.store.read()
        self.assertEqual(revision, 1)
        self.assertEqual(persisted["cash"], 45.0)
        self.assertEqual(len(persisted["trades"]), 1)

    def test_uncertain_commit_not_visible_retries_once_with_same_id(self):
        real_cas = self.store.compare_and_swap
        calls = []
        def fail_before_first_replace(expected, state):
            calls.append(1)
            if len(calls) == 1:
                raise CommitOutcomeUnknown(self.path, 1)
            return real_cas(expected, state)
        with patch.object(self.store, "compare_and_swap", side_effect=fail_before_first_replace):
            result = commit_transaction(
                self.store, self.state, self.revision, "T-1",
                {"side": "BUY", "ticker": "MSFT", "quantity": 0.5}, self.debit,
            )
        self.assertEqual(calls, [1, 1])
        self.assertEqual(result["status"], "committed_after_reconcile")
        persisted, revision = self.store.read()
        self.assertEqual(revision, 1)
        self.assertEqual(persisted["cash"], 45.0)
        self.assertEqual(len(persisted["trades"]), 1)

    def test_stale_writer_does_not_overwrite_newer_revision_or_replay(self):
        self.store.compare_and_swap(None, {"cash": 50.0})
        stale_state, stale_revision = RevisionedJsonStore(self.path).read()
        newer, newer_revision = self.store.read()
        newer["cash"] = 48.0
        self.store.compare_and_swap(newer_revision, newer)
        with self.assertRaises(ConcurrentStateUpdate):
            commit_transaction(
                self.store, stale_state, stale_revision, "T-1",
                {"side": "BUY", "ticker": "MSFT"}, self.debit,
            )
        persisted, revision = self.store.read()
        self.assertEqual(revision, 2)
        self.assertEqual(persisted["cash"], 48.0)
        self.assertNotIn("T-1", persisted.get("applied_transactions", {}))

    def test_unreadable_store_after_uncertain_commit_never_replays(self):
        def fail_cas(expected, state):
            raise CommitOutcomeUnknown(self.path, 1)
        with patch.object(self.store, "compare_and_swap", side_effect=fail_cas), \
             patch.object(self.store, "read", side_effect=PermissionError("read denied")):
            with self.assertRaises(TransactionOutcomeUnresolved):
                commit_transaction(
                    self.store, self.state, self.revision, "T-1",
                    {"side": "BUY", "ticker": "MSFT"}, self.debit,
                )

    def test_mutator_exception_does_not_touch_persisted_state(self):
        def broken(state):
            state["cash"] = 0
            raise RuntimeError("simulated calculation failure")
        with self.assertRaisesRegex(RuntimeError, "calculation failure"):
            commit_transaction(
                self.store, self.state, self.revision, "T-1", {"action": "buy"}, broken
            )
        self.assertEqual(self.store.read(), ({}, None))

    def test_invalid_request_fails_before_mutation(self):
        calls = []
        with self.assertRaises(ValueError):
            commit_transaction(
                self.store, self.state, self.revision, "T-1",
                {"bad": float("nan")}, lambda state: calls.append("mutated"),
            )
        self.assertEqual(calls, [])
        self.assertEqual(self.store.read(), ({}, None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
