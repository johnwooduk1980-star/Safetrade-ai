import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from research.live_broker_safety import OrderRequest, OrderStatus, SafetyError
from research.offline_broker_journal import DurableOfflineJournal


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
        reopened = DurableOfflineJournal(self.path)
        row = reopened.get_intent("restart-1")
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


if __name__ == "__main__":
    unittest.main()
