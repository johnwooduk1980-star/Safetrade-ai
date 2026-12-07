import multiprocessing
import sqlite3
import tempfile
import threading
import unittest
from decimal import Decimal
from pathlib import Path

from research.live_broker_safety import OrderRequest, OrderStatus, SafetyError
from research.offline_broker_journal import DurableOfflineJournal
from research.offline_auth import (verify_shared_secret, redact_sensitive,
                                   validate_credential_pair, redact_text)


def req(intent="restart-1", qty="2"):
    return OrderRequest(intent, "VUSA.L", "BUY", Decimal(qty),
                        Decimal("100"), "GBP")


def crash_inside_transaction(db_path, started):
    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("INSERT INTO controls(name,value) VALUES('crash_probe','uncommitted')")
    started.set()
    import os
    os._exit(73)


class DurableOfflineJournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "orders.sqlite3"
        self.journal = DurableOfflineJournal(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_intent_survives_new_process_style_reopen(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        row = DurableOfflineJournal(self.path).get_intent("restart-1")
        self.assertEqual(row["status"], OrderStatus.SUBMITTING.value)
        self.assertEqual(row["quantity"], "2")

    def test_uncertain_submission_survives_restart_and_blocks_duplicate(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING, OrderStatus.UNKNOWN)
        reopened = DurableOfflineJournal(self.path)
        self.assertEqual(reopened.get_intent("restart-1")["status"], OrderStatus.UNKNOWN.value)
        with self.assertRaisesRegex(SafetyError, "duplicate"):
            reopened.create_intent(req())

    def test_persistent_kill_switch_survives_restart(self):
        self.journal.activate_kill_switch()
        reopened = DurableOfflineJournal(self.path)
        self.assertTrue(reopened.kill_switch_active)
        with self.assertRaisesRegex(SafetyError, "kill switch"):
            reopened.create_intent(req())

    def test_stale_state_transition_fails_closed(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        with self.assertRaisesRegex(SafetyError, "stale"):
            self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)

    def test_partial_fill_and_order_id_survive_restart(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED, "broker-77")
        self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED, "broker-77", "0.75")
        row = DurableOfflineJournal(self.path).get_intent("restart-1")
        self.assertEqual(row["broker_order_id"], "broker-77")
        self.assertEqual(row["filled_quantity"], "0.75")

    def test_wrong_broker_id_and_overfill_are_rejected(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED, "broker-77")
        with self.assertRaisesRegex(SafetyError, "mismatch"):
            self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED, OrderStatus.FILLED, "broker-other", "2")
        with self.assertRaisesRegex(SafetyError, "outside"):
            self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED, OrderStatus.FILLED, "broker-77", "2.1")

    def test_fill_uses_exact_decimal_and_never_decreases(self):
        self.journal.create_intent(req(qty="1"))
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED, "broker-77")
        self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED, "broker-77", "0.100000000000000001")
        with self.assertRaisesRegex(SafetyError, "decrease"):
            self.journal.transition("restart-1", OrderStatus.PARTIALLY_FILLED, OrderStatus.PARTIALLY_FILLED, "broker-77", "0.1")
        self.assertEqual(self.journal.get_intent("restart-1")["filled_quantity"], "0.100000000000000001")

    def test_broker_order_id_cannot_be_reused(self):
        for ident in ("one", "two"):
            self.journal.create_intent(req(ident))
            self.journal.transition(ident, OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING)
        self.journal.transition("one", OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED, "broker-unique")
        with self.assertRaisesRegex(SafetyError, "already belongs"):
            self.journal.transition("two", OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED, "broker-unique")

    def test_concurrent_duplicate_intents_only_one_wins(self):
        barrier = threading.Barrier(8)
        outcomes = []
        lock = threading.Lock()
        def worker():
            barrier.wait()
            try:
                DurableOfflineJournal(self.path).create_intent(req())
                result = "created"
            except SafetyError:
                result = "rejected"
            with lock: outcomes.append(result)
        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=8)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(outcomes.count("created"), 1)
        self.assertEqual(outcomes.count("rejected"), 7)

    def test_concurrent_distinct_intents_are_all_retained(self):
        barrier = threading.Barrier(8)
        errors = []
        def worker(i):
            barrier.wait()
            try: DurableOfflineJournal(self.path).create_intent(req(f"parallel-{i}"))
            except Exception as exc: errors.append(type(exc).__name__)
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=8)
        self.assertEqual(errors, [])
        self.assertTrue(all(DurableOfflineJournal(self.path).get_intent(f"parallel-{i}") for i in range(8)))

    def test_abrupt_process_exit_rolls_back_uncommitted_transaction(self):
        started = multiprocessing.Event()
        child = multiprocessing.Process(target=crash_inside_transaction, args=(str(self.path), started))
        child.start()
        self.assertTrue(started.wait(5), "child did not reach uncommitted write")
        child.join(5)
        self.assertEqual(child.exitcode, 73)
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT value FROM controls WHERE name='crash_probe'").fetchone()
        self.assertIsNone(row)
        self.assertFalse(self.journal.kill_switch_active)

    def test_kill_switch_and_intent_creation_are_serialized(self):
        barrier = threading.Barrier(2)
        results = []
        def create():
            barrier.wait()
            try:
                self.journal.create_intent(req("race-order"))
                results.append("created")
            except SafetyError:
                results.append("blocked")
        def stop():
            barrier.wait()
            self.journal.activate_kill_switch()
            results.append("stopped")
        a=threading.Thread(target=create); b=threading.Thread(target=stop)
        a.start(); b.start(); a.join(8); b.join(8)
        self.assertFalse(a.is_alive() or b.is_alive())
        self.assertTrue(self.journal.kill_switch_active)
        self.assertIn(results.count("created"), (0, 1))
        with self.assertRaisesRegex(SafetyError, "kill switch"):
            self.journal.create_intent(req("after-stop"))


class OfflineAuthenticationTests(unittest.TestCase):
    def test_correct_secret_and_rejection(self):
        self.assertTrue(verify_shared_secret("long-private-secret", "long-private-secret"))
        self.assertFalse(verify_shared_secret("long-private-secret", "wrong-value"))

    def test_empty_or_non_string_secret_fails_closed(self):
        for a,b in (("", "anything"), ("expected", ""), (None, "anything"), ("expected", None)):
            self.assertFalse(verify_shared_secret(a,b))

    def test_credential_pair_shape_validation(self):
        self.assertTrue(validate_credential_pair("demo-key-123", "x"*24))
        for key,secret in (("", "x"*24), ("short", "x"*24), ("demo-key-123", ""),
                           ("demo-key-123", "short"), ("demo key 123", "x"*24),
                           ("demo-key-123", "x"*24+" ")):
            self.assertFalse(validate_credential_pair(key,secret))

    def test_redacts_nested_fields_and_never_mutates_input(self):
        data={"api_key":"secret-value", "nested":[{"password":"pw-value","status":"ok"}]}
        safe=redact_sensitive(data)
        self.assertNotIn("secret-value", repr(safe))
        self.assertNotIn("pw-value", repr(safe))
        self.assertEqual(data["api_key"], "secret-value")
        self.assertEqual(safe["nested"][0]["status"], "ok")

    def test_redacts_authorization_headers_and_inline_diagnostics(self):
        raw="Authorization: Bearer abc.def.ghi api_secret=shhh password=hunter2"
        safe=redact_text(raw)
        for secret in ("abc.def.ghi", "shhh", "hunter2"):
            self.assertNotIn(secret, safe)

    def test_credential_values_not_in_validation_errors(self):
        key, secret = "fake-demo-key-123", "fake-secret-value-123456"
        try:
            raise ValueError("authentication failed")
        except ValueError as exc:
            diagnostic = redact_sensitive({"message": str(exc), "api_key": key, "api_secret": secret})
        self.assertNotIn(key, repr(diagnostic))
        self.assertNotIn(secret, repr(diagnostic))


if __name__ == "__main__":
    unittest.main()
