from __future__ import annotations

import copy
import unittest

from integrations.reconciliation import (
    ReconciliationInputError,
    reconcile_snapshots,
)


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.local = {
            "cash": 20.0,
            "positions": {
                "AAPL_US_EQ": {"quantity": 2.0},
                "VUSA_EQ": {"quantity": 1.5},
            },
        }
        self.broker = [
            {"ticker": "AAPL_US_EQ", "quantity": 2.0},
            {"ticker": "VUSA_EQ", "quantity": 1.5},
        ]

    def test_exact_snapshot_matches_without_mutation(self):
        before = copy.deepcopy(self.local)
        result = reconcile_snapshots(self.local, self.broker, 20.0)
        self.assertEqual(result["status"], "MATCH")
        self.assertTrue(result["safe_to_auto_trade"] is False)
        self.assertEqual(self.local, before)

    def test_detects_broker_only_local_only_and_quantity_mismatch(self):
        result = reconcile_snapshots(
            {"cash": 20, "positions": {"LOCAL": {"quantity": 1}, "DIFF": {"quantity": 2}}},
            [{"ticker": "BROKER", "quantity": 3}, {"ticker": "DIFF", "quantity": 1}],
            20,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(
            {item["status"] for item in result["position_differences"]},
            {"broker_only", "local_only", "quantity_mismatch"},
        )

    def test_cash_difference_requires_review(self):
        result = reconcile_snapshots(self.local, self.broker, 19.50)
        self.assertFalse(result["cash"]["matches"])
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_currency_mismatch_blocks_cash_comparison(self):
        result = reconcile_snapshots(
            self.local, self.broker, 20, broker_currency="USD"
        )
        self.assertFalse(result["cash"]["comparable"])
        self.assertIsNone(result["cash"]["broker_minus_local"])
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_pending_orders_always_require_review(self):
        result = reconcile_snapshots(
            self.local, self.broker, 20, pending_orders=[{"id": 123}]
        )
        self.assertEqual(result["pending_orders"]["count"], 1)
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_duplicate_or_invalid_positions_fail_closed(self):
        with self.assertRaises(ReconciliationInputError):
            reconcile_snapshots(self.local, self.broker + [self.broker[0]], 20)
        with self.assertRaises(ReconciliationInputError):
            reconcile_snapshots(self.local, [{"ticker": "BAD", "quantity": float("nan")}], 20)

    def test_boolean_and_negative_quantities_rejected(self):
        with self.assertRaises(ReconciliationInputError):
            reconcile_snapshots(self.local, [{"ticker": "BAD", "quantity": True}], 20)
        with self.assertRaises(ReconciliationInputError):
            reconcile_snapshots(self.local, [{"ticker": "BAD", "quantity": -1}], 20)

    def test_cash_tolerance_and_quantity_tolerance_are_explicit(self):
        result = reconcile_snapshots(
            self.local, self.broker, 20.005,
            cash_tolerance=0.01,
        )
        self.assertEqual(result["status"], "MATCH")
        result = reconcile_snapshots(
            self.local,
            [{"ticker": "AAPL_US_EQ", "quantity": 2.01},
             {"ticker": "VUSA_EQ", "quantity": 1.5}],
            20,
            quantity_tolerance=0.001,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
