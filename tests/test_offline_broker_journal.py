import tempfile
import threading
import unittest
from decimal import Decimal
from pathlib import Path

from research.live_broker_safety import OrderRequest, OrderStatus, SafetyError
from research.offline_broker_journal import DurableOfflineJournal
from research.offline_auth import verify_shared_secret, redact_sensitive


def req(intent="restart-1", qty="2"):
    return OrderRequest(intent, "VUSA.L", "BUY", Decimal(qty),
                        Decimal("100"), "GBP")


class DurableOfflineJournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "orders.sqlite3"
        self.journal = DurableOfflineJournal(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_intent_survives_new_process_style_reopen(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                OrderStatus.SUBMITTING)
        row = DurableOfflineJournal(self.path).get_intent("restart-1")
        self.assertEqual(row["status"], OrderStatus.SUBMITTING.value)
        self.assertEqual(row["quantity"], "2")

    def test_uncertain_submission_survives_restart_and_blocks_duplicate(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING,
                                OrderStatus.UNKNOWN)
        reopened = DurableOfflineJournal(self.path)
        self.assertEqual(reopened.get_intent("restart-1")["status"],
                         OrderStatus.UNKNOWN.value)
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
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                OrderStatus.SUBMITTING)
        with self.assertRaisesRegex(SafetyError, "stale"):
            self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                    OrderStatus.SUBMITTING)

    def test_partial_fill_and_order_id_survive_restart(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING,
                                OrderStatus.ACKNOWLEDGED, "broker-77")
        self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED,
                                OrderStatus.PARTIALLY_FILLED, "broker-77", "0.75")
        row = DurableOfflineJournal(self.path).get_intent("restart-1")
        self.assertEqual(row["broker_order_id"], "broker-77")
        self.assertEqual(row["filled_quantity"], "0.75")

    def test_wrong_broker_id_and_overfill_are_rejected(self):
        self.journal.create_intent(req())
        self.journal.transition("restart-1", OrderStatus.INTENT_CREATED,
                                OrderStatus.SUBMITTING)
        self.journal.transition("restart-1", OrderStatus.SUBMITTING,
                                OrderStatus.ACKNOWLEDGED, "broker-77")
        with self.assertRaisesRegex(SafetyError, "mismatch"):
            self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED,
                                    OrderStatus.FILLED, "broker-other", "2")
        with self.assertRaisesRegex(SafetyError, "outside"):
            self.journal.transition("restart-1", OrderStatus.ACKNOWLEDGED,
                                    OrderStatus.FILLED, "broker-77", "2.1")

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
            with lock:
                outcomes.append(result)
        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=5)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(outcomes.count("created"), 1)
        self.assertEqual(outcomes.count("rejected"), 7)

    def test_concurrent_distinct_intents_are_all_retained(self):
        barrier = threading.Barrier(8)
        errors = []
        def worker(i):
            barrier.wait()
            try:
                DurableOfflineJournal(self.path).create_intent(req(f"parallel-{i}"))
            except Exception as exc:
                errors.append(type(exc).__name__)
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=5)
        self.assertEqual(errors, [])
        self.assertTrue(all(DurableOfflineJournal(self.path).get_intent(f"parallel-{i}")
                            for i in range(8)))


class OfflineAuthenticationTests(unittest.TestCase):
    def test_correct_secret_is_accepted_and_wrong_secret_rejected(self):
        self.assertTrue(verify_shared_secret("long-private-secret", "long-private-secret"))
        self.assertFalse(verify_shared_secret("long-private-secret", "wrong-value"))

    def test_empty_or_non_string_secret_fails_closed(self):
        self.assertFalse(verify_shared_secret("", "anything"))
        self.assertFalse(verify_shared_secret("expected", ""))
        self.assertFalse(verify_shared_secret(None, "anything"))

    def test_redaction_masks_secret_fields_recursively(self):
        data = {"api_key": "never-print-this", "nested": [
            {"password": "also-private", "status": "ok"},
            {"access_token": "token-value"}]}
        safe = redact_sensitive(data)
        rendered = repr(safe)
        for secret in ("never-print-this", "also-private", "token-value"):
            self.assertNotIn(secret, rendered)
        self.assertEqual(safe["nested"][0]["status"], "ok")
        self.assertEqual(data["api_key"], "never-print-this")


if __name__ == "__main__":
    unittest.main()
