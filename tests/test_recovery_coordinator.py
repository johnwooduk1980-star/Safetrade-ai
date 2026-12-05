from __future__ import annotations
import unittest
from integrations.recovery_coordinator import recover_uncertain_intent_from_client

INTENT = {"intent_id":"r1","ticker":"MSFT_DEMO","side":"BUY","order_type":"MARKET",
          "quantity":1.0,"created_at":"2026-12-05T20:00:00Z"}

class FakeClient:
    def __init__(self, fail_history=False):
        self.fail_history = fail_history
        self.calls = []
    def pending_orders(self):
        self.calls.append("pending")
        return []
    def historical_orders(self, *, limit, cursor):
        self.calls.append(("history", cursor))
        if self.fail_history:
            raise RuntimeError("synthetic API interruption")
        if cursor is None:
            return {"items":[{"order":{"id":55,"ticker":"MSFT_DEMO","side":"BUY","type":"MARKET",
                "quantity":1.0,"createdAt":"2026-12-05T20:00:30Z"}}],
                "nextPagePath":"/api/v0/equity/history/orders?limit=50&cursor=100"}
        return {"items":[],"nextPagePath":None}

class RecoveryCoordinatorTests(unittest.TestCase):
    def test_recovery_uses_pending_and_every_history_page(self):
        client=FakeClient()
        result=recover_uncertain_intent_from_client(INTENT,client)
        self.assertEqual(result["status"],"MATCHED_NO_RETRY")
        self.assertEqual(result["broker_order_id"],55)
        self.assertTrue(result["history_complete"])
        self.assertEqual(result["history_pages_fetched"],2)
        self.assertFalse(result["automatic_retry_allowed"])
        self.assertEqual(client.calls,["pending",("history",None),("history",100)])

    def test_rate_limit_or_api_failure_never_authorizes_retry(self):
        client=FakeClient(fail_history=True)
        result=recover_uncertain_intent_from_client(INTENT,client)
        self.assertEqual(result["status"],"RECOVERY_UNAVAILABLE_MANUAL_REVIEW")
        self.assertFalse(result["automatic_retry_allowed"])
        self.assertFalse(result["history_complete"])
        self.assertEqual(client.calls,["pending",("history",None)])

    def test_pagination_failure_is_incomplete_not_absence(self):
        client=FakeClient()
        client.historical_orders=lambda **_: {"items":[],"nextPagePath":"/wrong?cursor=1"}
        result=recover_uncertain_intent_from_client(INTENT,client)
        self.assertEqual(result["status"],"RECOVERY_UNAVAILABLE_MANUAL_REVIEW")
        self.assertFalse(result["automatic_retry_allowed"])

if __name__=="__main__":
    unittest.main()
