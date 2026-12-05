from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from integrations.order_recovery import (
    OrderIntentJournal,
    recover_uncertain_intent,
)


class OrderRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "intent-ledger.json")
        self.journal = OrderIntentJournal(self.path)
        self.intent = {
            "intent_id": "intent-001",
            "ticker": "demo-msft",
            "side": "BUY",
            "order_type": "MARKET",
            "quantity": 1.0,
            "created_at": "2026-12-05T20:00:00+00:00",
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_restart_converts_started_submission_to_uncertain(self):
        self.journal.prepare(self.intent)
        self.journal.mark_submission_started("intent-001")
        # Reopen from disk, simulating a new process after a crash.
        restarted = OrderIntentJournal(self.path)
        recovered = restarted.recover_after_restart()
        self.assertEqual(recovered[0]["status"], "UNCERTAIN")
        self.assertEqual(restarted.recover_after_restart()[0]["status"], "UNCERTAIN")

    def test_corrupted_json_journal_fails_closed(self):
        Path(self.path).write_text("{truncated", encoding="utf-8")
        restarted = OrderIntentJournal(self.path)
        with self.assertRaises(ValueError):
            restarted.recover_after_restart()

    def test_malformed_intents_container_fails_closed(self):
        Path(self.path).write_text('{"intents": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            OrderIntentJournal(self.path).recover_after_restart()

    def test_invalid_intent_status_fails_closed(self):
        Path(self.path).write_text(
            '{"intents":{"bad":{"status":"UNKNOWN"}}}', encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            OrderIntentJournal(self.path).recover_after_restart()

    def test_duplicate_intent_id_cannot_overwrite_record(self):
        self.journal.prepare(self.intent)
        with self.assertRaises(ValueError):
            self.journal.prepare(self.intent)

    def test_acknowledgement_persists_broker_order_id(self):
        self.journal.prepare(self.intent)
        self.journal.mark_submission_started("intent-001")
        result = self.journal.mark_acknowledged("intent-001", 1234)
        self.assertEqual(result["status"], "ACKNOWLEDGED")
        self.assertEqual(result["broker_order_id"], 1234)

    def test_one_unique_match_is_found_and_never_retried(self):
        order = {
            "id": 1234, "ticker": "demo-msft", "side": "BUY",
            "type": "MARKET", "quantity": 1,
            "createdAt": "2026-12-05T20:00:30Z", "status": "FILLED",
        }
        result = recover_uncertain_intent(
            self.intent, [], [{"order": order, "fill": {}}],
            history_complete=True,
        )
        self.assertEqual(result["status"], "MATCHED_NO_RETRY")
        self.assertFalse(result["automatic_retry_allowed"])

    def test_duplicate_matches_are_ambiguous(self):
        first = {
            "id": 1234, "ticker": "demo-msft", "side": "BUY",
            "type": "MARKET", "quantity": 1,
            "createdAt": "2026-12-05T20:00:30Z",
        }
        second = dict(first, id=1235)
        result = recover_uncertain_intent(
            self.intent, [first], [{"order": second}],
            history_complete=True,
        )
        self.assertEqual(result["status"], "AMBIGUOUS_MANUAL_REVIEW")
        self.assertFalse(result["automatic_retry_allowed"])

    def test_absent_match_never_authorizes_retry_even_with_complete_history(self):
        result = recover_uncertain_intent(
            self.intent, [], [], history_complete=True
        )
        self.assertEqual(result["status"], "NOT_OBSERVED_MANUAL_REVIEW")
        self.assertFalse(result["automatic_retry_allowed"])

    def test_incomplete_history_requires_manual_review(self):
        result = recover_uncertain_intent(
            self.intent, [], [], history_complete=False
        )
        self.assertEqual(result["status"], "HISTORY_INCOMPLETE_MANUAL_REVIEW")


if __name__ == "__main__":
    unittest.main()
