from __future__ import annotations

import unittest

from integrations.demo_diagnostics import collect_demo_diagnostics
from integrations.instrument_mapping import WATCHLIST_IDENTITIES


class FakeClient:
    def account_summary(self):
        return {
            "currency": "GBP",
            "cash": {
                "availableToTrade": 20,
                "reservedForOrders": 0,
                "inPies": 0,
            },
            "investments": {"currentValue": 0},
            "totalValue": 20,
            "privateAccountNumber": "DO-NOT-RETURN",
        }

    def instruments(self):
        return [
            {
                "ticker": f"demo-{identity.yahoo_symbol.lower().replace('.', '-')}",
                "isin": identity.isin,
                "currencyCode": identity.currency_code,
                "type": identity.instrument_type,
                "name": f"Fixture {identity.yahoo_symbol}",
                "private": "DO-NOT-RETURN",
            }
            for identity in WATCHLIST_IDENTITIES
        ]

    def positions(self):
        return []

    def pending_orders(self):
        return []


class DemoDiagnosticsTests(unittest.TestCase):
    def test_validates_schema_and_exact_watchlist_identities_without_raw_payloads(self):
        report = collect_demo_diagnostics(
            FakeClient(), local_state={"cash": 20, "positions": {}}
        )
        self.assertEqual(report["environment"], "DEMO")
        self.assertTrue(report["read_only"])
        self.assertFalse(report["paper_broker_mutated"])
        self.assertEqual(report["status"], "VALIDATED_READ_ONLY")
        checks = report["checks"]
        self.assertTrue(checks["account_schema_valid"])
        self.assertTrue(checks["instrument_metadata_schema_valid"])
        self.assertTrue(checks["positions_schema_valid"])
        self.assertEqual(checks["watchlist_instruments_uniquely_resolved"], 4)
        self.assertEqual(
            checks["paper_vs_demo_reconciliation"]["status"], "MATCH"
        )
        rendered = repr(report)
        self.assertNotIn("DO-NOT-RETURN", rendered)
        self.assertNotIn("privateAccountNumber", rendered)
        self.assertIn("broker_ticker", rendered)

    def test_missing_account_fields_fail_closed(self):
        class SparseClient(FakeClient):
            def account_summary(self):
                return {"currency": "GBP"}

        report = collect_demo_diagnostics(SparseClient())
        self.assertEqual(report["status"], "UNAVAILABLE_MANUAL_REVIEW")
        self.assertEqual(report["error_type"], "BrokerSnapshotError")

    def test_unmapped_or_ambiguous_instruments_fail_closed(self):
        class IncompleteClient(FakeClient):
            def instruments(self):
                return super().instruments()[:-1]

        report = collect_demo_diagnostics(IncompleteClient())
        self.assertEqual(report["status"], "UNAVAILABLE_MANUAL_REVIEW")
        self.assertEqual(report["error_type"], "InstrumentMappingError")

    def test_api_failure_is_sanitised_and_not_retried(self):
        class FailingClient(FakeClient):
            def account_summary(self):
                raise RuntimeError("PRIVATE RESPONSE CONTENT")

        report = collect_demo_diagnostics(FailingClient())
        self.assertEqual(report["status"], "UNAVAILABLE_MANUAL_REVIEW")
        self.assertEqual(report["error_type"], "RuntimeError")
        self.assertNotIn("PRIVATE RESPONSE CONTENT", repr(report))

    def test_malformed_positions_require_manual_review(self):
        class MalformedClient(FakeClient):
            def positions(self):
                return [{"instrument": {}, "quantity": 2}]

        report = collect_demo_diagnostics(MalformedClient())
        self.assertEqual(report["status"], "UNAVAILABLE_MANUAL_REVIEW")
        self.assertEqual(report["error_type"], "BrokerSnapshotError")


if __name__ == "__main__":
    unittest.main()
