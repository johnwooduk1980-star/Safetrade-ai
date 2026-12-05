from __future__ import annotations

import unittest

from integrations.demo_diagnostics import collect_demo_diagnostics


class FakeClient:
    def account_summary(self):
        return {
            "currency": "GBP",
            "cash": 100,
            "free": 90,
            "blocked": 10,
            "investments": 25,
            "totalValue": 125,
            "privateAccountNumber": "DO-NOT-RETURN",
        }

    def instruments(self):
        return [{"ticker": "EXAMPLE", "private": "DO-NOT-RETURN"}]

    def positions(self):
        return [{"ticker": "EXAMPLE", "quantity": 2, "currency": "GBP"}]

    def pending_orders(self):
        return [{"id": 123, "ticker": "EXAMPLE", "status": "PENDING"}]


class DemoDiagnosticsTests(unittest.TestCase):
    def test_report_is_read_only_and_does_not_return_raw_payloads(self):
        report = collect_demo_diagnostics(FakeClient())
        self.assertEqual(report["environment"], "DEMO")
        self.assertTrue(report["read_only"])
        self.assertFalse(report["paper_broker_mutated"])
        self.assertEqual(report["status"], "SHAPE_CHECKS_PASSED")
        self.assertEqual(report["checks"]["position_count"], 1)
        self.assertEqual(report["checks"]["pending_order_count"], 1)
        rendered = repr(report)
        self.assertNotIn("DO-NOT-RETURN", rendered)
        self.assertNotIn("privateAccountNumber", rendered)
        self.assertNotIn("EXAMPLE", rendered)

    def test_missing_fields_are_reported_without_guessing(self):
        class SparseClient(FakeClient):
            def account_summary(self):
                return {"currency": "GBP"}
            def instruments(self):
                return []
            def positions(self):
                return []
            def pending_orders(self):
                return []

        report = collect_demo_diagnostics(SparseClient())
        self.assertEqual(report["status"], "SHAPE_CHECKS_PASSED")
        self.assertTrue(report["checks"]["account_fields_present"]["currency"])
        self.assertFalse(report["checks"]["account_fields_present"]["totalValue"])

    def test_api_failure_is_sanitised_and_not_retried(self):
        class FailingClient(FakeClient):
            def account_summary(self):
                raise RuntimeError("PRIVATE RESPONSE CONTENT")

        report = collect_demo_diagnostics(FailingClient())
        self.assertEqual(report["status"], "UNAVAILABLE_MANUAL_REVIEW")
        self.assertEqual(report["error_type"], "RuntimeError")
        self.assertNotIn("PRIVATE RESPONSE CONTENT", repr(report))

    def test_malformed_records_require_manual_review(self):
        class MalformedClient(FakeClient):
            def instruments(self):
                return ["not-an-object"]
        report = collect_demo_diagnostics(MalformedClient())
        self.assertEqual(report["status"], "MANUAL_REVIEW_REQUIRED")
        self.assertFalse(report["checks"]["instrument_records_are_objects"])


if __name__ == "__main__":
    unittest.main()
