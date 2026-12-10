import unittest
from decimal import Decimal

from research.live_broker_safety import (
    OfflineOrderLedger, OrderRequest, OrderStatus, RiskLimits, SafetyError,
    submit_with_uncertain_failure, validate_order,
)


LIMITS = RiskLimits(
    allowed_symbols=frozenset({"VUSA.L", "MSFT"}),
    currency="GBP",
    max_order_notional=Decimal("500"),
    max_position_notional=Decimal("700"),
    max_total_exposure=Decimal("1000"),
)


def request(intent="intent-001", side="BUY", qty="2", price="100",
            symbol="VUSA.L", currency="GBP"):
    return OrderRequest(intent, symbol, side, Decimal(qty),
                        Decimal(price), currency)


class OfflineOrderValidationTests(unittest.TestCase):
    def test_valid_buy_returns_notional(self):
        self.assertEqual(validate_order(request(), LIMITS,
                         available_cash=Decimal("250")), Decimal("200"))

    def test_valid_sell_is_validated_without_increasing_exposure(self):
        self.assertEqual(validate_order(request(side="SELL"), LIMITS,
                         available_cash=Decimal("0")), Decimal("200"))

    def test_rejects_unknown_symbol(self):
        with self.assertRaisesRegex(SafetyError, "allowlisted"):
            validate_order(request(symbol="UNKNOWN"), LIMITS,
                           available_cash=Decimal("500"))

    def test_rejects_invalid_side(self):
        with self.assertRaises(SafetyError):
            validate_order(request(side="HOLD"), LIMITS,
                           available_cash=Decimal("500"))

    def test_rejects_zero_or_negative_quantity(self):
        for qty in ("0", "-1"):
            with self.subTest(qty=qty), self.assertRaises(SafetyError):
                validate_order(request(qty=qty), LIMITS,
                               available_cash=Decimal("500"))

    def test_rejects_non_finite_quantity_and_price(self):
        for qty, price in (("NaN", "10"), ("Infinity", "10"),
                           ("1", "NaN"), ("1", "Infinity")):
            with self.subTest(qty=qty, price=price), self.assertRaises(SafetyError):
                validate_order(request(qty=qty, price=price), LIMITS,
                               available_cash=Decimal("500"))

    def test_rejects_insufficient_cash(self):
        with self.assertRaisesRegex(SafetyError, "insufficient"):
            validate_order(request(), LIMITS, available_cash=Decimal("199.99"))

    def test_rejects_order_cap(self):
        with self.assertRaisesRegex(SafetyError, "per-order"):
            validate_order(request(qty="6"), LIMITS,
                           available_cash=Decimal("1000"))

    def test_rejects_position_and_total_exposure_caps(self):
        with self.assertRaisesRegex(SafetyError, "per-position"):
            validate_order(request(), LIMITS, available_cash=Decimal("500"),
                           current_position_notional=Decimal("600"))
        with self.assertRaisesRegex(SafetyError, "total exposure"):
            validate_order(request(), LIMITS, available_cash=Decimal("500"),
                           total_exposure=Decimal("900"))

    def test_rejects_precision_overflow(self):
        with self.assertRaisesRegex(SafetyError, "quantity precision"):
            validate_order(request(qty="1.0000001"), LIMITS,
                           available_cash=Decimal("500"))
        with self.assertRaisesRegex(SafetyError, "price precision"):
            validate_order(request(price="10.00001"), LIMITS,
                           available_cash=Decimal("500"))

    def test_rejects_currency_mismatch(self):
        with self.assertRaisesRegex(SafetyError, "currency"):
            validate_order(request(currency="USD"), LIMITS,
                           available_cash=Decimal("500"))

    def test_rejects_when_trading_disabled_or_kill_switch_active(self):
        for kwargs in ({"trading_enabled": False},
                       {"kill_switch_active": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(SafetyError):
                validate_order(request(), LIMITS, available_cash=Decimal("500"),
                               **kwargs)


class OfflineExecutionLifecycleTests(unittest.TestCase):
    def test_intent_is_recorded_before_transport_and_acknowledged(self):
        ledger = OfflineOrderLedger()
        observed = []

        def transport(req):
            observed.append(ledger.records[req.intent_id].status)
            return "broker-123"

        record = submit_with_uncertain_failure(ledger, request(), transport)
        self.assertEqual(observed, [OrderStatus.SUBMITTING])
        self.assertEqual(record.status, OrderStatus.ACKNOWLEDGED)
        self.assertEqual(record.broker_order_id, "broker-123")

    def test_timeout_after_possible_acceptance_becomes_unknown(self):
        ledger = OfflineOrderLedger()
        calls = []

        def ambiguous_transport(req):
            calls.append(req.intent_id)
            raise TimeoutError("simulated lost response after broker acceptance")

        record = submit_with_uncertain_failure(ledger, request(), ambiguous_transport)
        self.assertEqual(record.status, OrderStatus.UNKNOWN)
        self.assertEqual(calls, ["intent-001"])

    def test_unknown_intent_cannot_be_resubmitted(self):
        ledger = OfflineOrderLedger()

        def ambiguous_transport(req):
            raise TimeoutError("ambiguous commit")

        submit_with_uncertain_failure(ledger, request(), ambiguous_transport)
        calls = []
        with self.assertRaisesRegex(SafetyError, "duplicate"):
            submit_with_uncertain_failure(
                ledger, request(), lambda req: calls.append(req) or "duplicate"
            )
        self.assertEqual(calls, [])

    def test_unknown_can_be_reconciled_without_resubmission(self):
        ledger = OfflineOrderLedger()

        def ambiguous_transport(req):
            raise TimeoutError("response lost")

        record = submit_with_uncertain_failure(ledger, request(), ambiguous_transport)
        ledger.reconcile(record.intent_id, broker_order_id="broker-456",
                         status=OrderStatus.PARTIALLY_FILLED,
                         filled_quantity=Decimal("1"))
        self.assertEqual(record.status, OrderStatus.PARTIALLY_FILLED)
        self.assertEqual(record.filled_quantity, Decimal("1"))
        self.assertEqual(record.broker_order_id, "broker-456")

    def test_reconciliation_rejects_wrong_order_id_or_overfill(self):
        ledger = OfflineOrderLedger()
        record = ledger.create_intent(request())
        ledger.begin_submission(record.intent_id)
        ledger.mark_unknown(record.intent_id)
        with self.assertRaisesRegex(SafetyError, "outside requested"):
            ledger.reconcile(record.intent_id, broker_order_id="broker-1",
                             status=OrderStatus.FILLED,
                             filled_quantity=Decimal("3"))
        record.broker_order_id = "broker-original"
        with self.assertRaisesRegex(SafetyError, "mismatch"):
            ledger.reconcile(record.intent_id, broker_order_id="broker-other",
                             status=OrderStatus.FILLED,
                             filled_quantity=Decimal("2"))

    def test_kill_switch_blocks_new_intents_and_submission(self):
        ledger = OfflineOrderLedger()
        ledger.activate_kill_switch()
        with self.assertRaisesRegex(SafetyError, "kill switch"):
            ledger.create_intent(request())

    def test_kill_switch_does_not_liquidate_or_rewrite_existing_orders(self):
        ledger = OfflineOrderLedger()
        record = ledger.create_intent(request())
        ledger.begin_submission(record.intent_id)
        ledger.mark_unknown(record.intent_id)
        ledger.activate_kill_switch()
        self.assertEqual(record.status, OrderStatus.UNKNOWN)
        self.assertEqual(record.filled_quantity, Decimal("0"))
        self.assertTrue(ledger.kill_switch_active)

    def test_cannot_acknowledge_without_valid_lifecycle_state(self):
        ledger = OfflineOrderLedger()
        record = ledger.create_intent(request())
        with self.assertRaises(SafetyError):
            ledger.acknowledge(record.intent_id, "broker-1")


    def test_kill_switch_between_intent_and_submit_blocks_transport(self):
        ledger = OfflineOrderLedger()
        record = ledger.create_intent(request())
        ledger.activate_kill_switch()
        transport_calls = []
        with self.assertRaisesRegex(SafetyError, "kill switch"):
            ledger.begin_submission(record.intent_id)
            transport_calls.append("must-not-run")
        self.assertEqual(transport_calls, [])
        self.assertEqual(record.status, OrderStatus.INTENT_CREATED)

    def test_reconciliation_is_required_before_resubmission_after_timeout(self):
        ledger = OfflineOrderLedger()
        record = submit_with_uncertain_failure(
            ledger, request(), lambda req: (_ for _ in ()).throw(TimeoutError())
        )
        with self.assertRaisesRegex(SafetyError, "duplicate"):
            ledger.create_intent(request())
        self.assertEqual(record.status, OrderStatus.UNKNOWN)

    def test_partial_fill_cannot_exceed_requested_quantity(self):
        ledger = OfflineOrderLedger()
        record = ledger.create_intent(request(qty="3"))
        ledger.begin_submission(record.intent_id)
        ledger.acknowledge(record.intent_id, "broker-3")
        ledger.reconcile(record.intent_id, broker_order_id="broker-3",
                         status=OrderStatus.PARTIALLY_FILLED,
                         filled_quantity=Decimal("1.5"))
        self.assertEqual(record.filled_quantity, Decimal("1.5"))
        with self.assertRaises(SafetyError):
            ledger.reconcile(record.intent_id, broker_order_id="broker-3",
                             status=OrderStatus.FILLED,
                             filled_quantity=Decimal("3.1"))

    def test_unknown_state_is_not_treated_as_rejected_or_safe_to_retry(self):
        ledger = OfflineOrderLedger()
        record = submit_with_uncertain_failure(
            ledger, request(), lambda req: (_ for _ in ()).throw(ConnectionError())
        )
        self.assertEqual(record.status, OrderStatus.UNKNOWN)
        self.assertIsNone(record.broker_order_id)
        with self.assertRaises(SafetyError):
            ledger.begin_submission(record.intent_id)


if __name__ == "__main__":
    unittest.main()
