from __future__ import annotations

import unittest

from integrations.broker_snapshot import (
    BrokerSnapshotError,
    normalize_account_summary,
    normalize_positions,
    reconcile_trading212_snapshot,
)
from integrations.instrument_mapping import InstrumentMappingError


class BrokerSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.summary = {
            "currency": "GBP",
            "cash": {"availableToTrade": 20, "reservedForOrders": 0, "inPies": 0},
            "investments": {"currentValue": 30},
            "totalValue": 50,
        }
        self.mapping = {
            "MSFT": {"ticker": "demo-msft"},
            "AAPL": {"ticker": "demo-aapl"},
            "VUSA.L": {"ticker": "demo-vusa"},
            "VUAG.L": {"ticker": "demo-vuag"},
        }
        self.positions = [{
            "instrument": {
                "ticker": "demo-msft", "isin": "US5949181045",
                "currency": "USD", "name": "Microsoft",
            },
            "quantity": 1,
            "averagePricePaid": 20,
            "currentPrice": 25,
            "walletImpact": {
                "currency": "GBP", "currentValue": 19,
                "totalCost": 15,
            },
        }]

    def test_account_summary_normalizes_primary_cash_fields(self):
        result = normalize_account_summary(self.summary)
        self.assertEqual(result["currency"], "GBP")
        self.assertEqual(result["cash_for_reconciliation"], 20)
        self.assertTrue(result["cash_fully_reconcilable"])

    def test_missing_or_nonfinite_cash_fields_fail_closed(self):
        bad = dict(self.summary)
        bad["cash"] = {"availableToTrade": 20}
        with self.assertRaises(BrokerSnapshotError):
            normalize_account_summary(bad)
        bad = dict(self.summary)
        bad["cash"] = dict(self.summary["cash"], availableToTrade=float("nan"))
        with self.assertRaises(BrokerSnapshotError):
            normalize_account_summary(bad)

    def test_pie_cash_is_not_silently_mixed_into_paper_ledger(self):
        bad = dict(self.summary)
        bad["cash"] = dict(self.summary["cash"], inPies=5)
        result = normalize_account_summary(bad)
        self.assertFalse(result["cash_fully_reconcilable"])

    def test_positions_require_nested_instrument_and_wallet_fields(self):
        result = normalize_positions(self.positions, {"demo-msft": "MSFT"})
        self.assertEqual(result[0]["ticker"], "MSFT")
        with self.assertRaises(BrokerSnapshotError):
            normalize_positions([{"quantity": 1}], {"demo-msft": "MSFT"})
        bad = [dict(self.positions[0], quantity=True)]
        with self.assertRaises(BrokerSnapshotError):
            normalize_positions(bad, {"demo-msft": "MSFT"})

    def test_unmapped_broker_position_is_rejected(self):
        with self.assertRaises(InstrumentMappingError):
            normalize_positions(self.positions, {})

    def test_full_reconciliation_maps_broker_and_local_symbols(self):
        local = {"cash": 20, "positions": {"MSFT": {"quantity": 1}}}
        result = reconcile_trading212_snapshot(
            local, self.summary, self.positions, [], self.mapping
        )
        self.assertEqual(result["status"], "MATCH")
        self.assertFalse(result["safe_to_auto_trade"])

    def test_wallet_currency_and_pie_cash_mismatch_block_reconciliation(self):
        bad_positions = [dict(self.positions[0])]
        bad_positions[0]["walletImpact"] = dict(
            self.positions[0]["walletImpact"], currency="USD"
        )
        with self.assertRaises(BrokerSnapshotError):
            reconcile_trading212_snapshot(
                {"cash": 20, "positions": {"MSFT": {"quantity": 1}}},
                self.summary, bad_positions, [], self.mapping
            )
        pie_summary = dict(self.summary)
        pie_summary["cash"] = dict(self.summary["cash"], inPies=1)
        with self.assertRaises(BrokerSnapshotError):
            reconcile_trading212_snapshot(
                {"cash": 20, "positions": {"MSFT": {"quantity": 1}}},
                pie_summary, self.positions, [], self.mapping
            )


if __name__ == "__main__":
    unittest.main()
