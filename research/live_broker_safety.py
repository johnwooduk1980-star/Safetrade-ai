"""Offline-only broker safety primitives.

These functions are deterministic test targets. They contain no HTTP client,
credentials, broker URL, persistence adapter, or live execution integration.
Production use is prohibited until a separately reviewed durable adapter exists.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Callable, Dict, Optional


class SafetyError(ValueError):
    """A fail-closed validation or lifecycle error."""


class OrderStatus(str, Enum):
    INTENT_CREATED = "INTENT_CREATED"
    SUBMITTING = "SUBMITTING"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    UNKNOWN = "UNKNOWN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCEL_PENDING = "CANCEL_PENDING"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


TERMINAL = {OrderStatus.FILLED, OrderStatus.CANCELLED,
            OrderStatus.REJECTED, OrderStatus.EXPIRED}


def _decimal(value: object, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise SafetyError(f"{name} must be a valid decimal") from None
    if not result.is_finite():
        raise SafetyError(f"{name} must be finite")
    return result


@dataclass(frozen=True)
class OrderRequest:
    intent_id: str
    symbol: str
    side: str
    quantity: Decimal
    limit_price: Decimal
    currency: str = "GBP"


@dataclass(frozen=True)
class RiskLimits:
    allowed_symbols: frozenset[str]
    currency: str
    max_order_notional: Decimal
    max_position_notional: Decimal
    max_total_exposure: Decimal
    max_quantity_dp: int = 6
    max_price_dp: int = 4


def validate_order(
    request: OrderRequest,
    limits: RiskLimits,
    *,
    available_cash: Decimal,
    current_position_notional: Decimal = Decimal("0"),
    total_exposure: Decimal = Decimal("0"),
    trading_enabled: bool = True,
    kill_switch_active: bool = False,
) -> Decimal:
    """Validate an order without network access; return its notional."""
    if not trading_enabled or kill_switch_active:
        raise SafetyError("new orders are disabled")
    if not request.intent_id or not request.intent_id.strip():
        raise SafetyError("intent_id is required")
    if request.symbol not in limits.allowed_symbols:
        raise SafetyError("instrument is not allowlisted")
    if request.side not in {"BUY", "SELL"}:
        raise SafetyError("side must be BUY or SELL")
    if request.currency != limits.currency:
        raise SafetyError("unsupported account currency")
    qty = _decimal(request.quantity, "quantity")
    price = _decimal(request.limit_price, "limit_price")
    cash = _decimal(available_cash, "available_cash")
    position = _decimal(current_position_notional, "current_position_notional")
    exposure = _decimal(total_exposure, "total_exposure")
    if qty <= 0 or price <= 0:
        raise SafetyError("quantity and price must be positive")
    if cash < 0 or position < 0 or exposure < 0:
        raise SafetyError("cash and exposure values cannot be negative")
    if qty.as_tuple().exponent < -limits.max_quantity_dp:
        raise SafetyError("quantity precision exceeds instrument limit")
    if price.as_tuple().exponent < -limits.max_price_dp:
        raise SafetyError("price precision exceeds instrument limit")
    notional = qty * price
    if notional > limits.max_order_notional:
        raise SafetyError("order exceeds per-order notional cap")
    if request.side == "BUY":
        if notional > cash:
            raise SafetyError("insufficient available cash")
        if position + notional > limits.max_position_notional:
            raise SafetyError("order exceeds per-position cap")
        if exposure + notional > limits.max_total_exposure:
            raise SafetyError("order exceeds total exposure cap")
    return notional


@dataclass
class OrderRecord:
    intent_id: str
    request: OrderRequest
    status: OrderStatus = OrderStatus.INTENT_CREATED
    broker_order_id: Optional[str] = None
    filled_quantity: Decimal = Decimal("0")


@dataclass
class OfflineOrderLedger:
    """In-memory simulator; deliberately not a production persistence layer."""
    records: Dict[str, OrderRecord] = field(default_factory=dict)
    kill_switch_active: bool = False

    def create_intent(self, request: OrderRequest) -> OrderRecord:
        if self.kill_switch_active:
            raise SafetyError("kill switch blocks new intents")
        if request.intent_id in self.records:
            raise SafetyError("duplicate intent_id")
        record = OrderRecord(request.intent_id, request)
        self.records[request.intent_id] = record
        return record

    def begin_submission(self, intent_id: str) -> None:
        record = self._record(intent_id)
        if record.status != OrderStatus.INTENT_CREATED:
            raise SafetyError("only a new intent may be submitted")
        if self.kill_switch_active:
            raise SafetyError("kill switch blocks submission")
        record.status = OrderStatus.SUBMITTING

    def mark_unknown(self, intent_id: str) -> None:
        record = self._record(intent_id)
        if record.status != OrderStatus.SUBMITTING:
            raise SafetyError("only a submitting order can become unknown")
        record.status = OrderStatus.UNKNOWN

    def acknowledge(self, intent_id: str, broker_order_id: str) -> None:
        record = self._record(intent_id)
        if record.status not in {OrderStatus.SUBMITTING, OrderStatus.UNKNOWN}:
            raise SafetyError("order cannot be acknowledged from this state")
        if not broker_order_id:
            raise SafetyError("broker order id is required")
        record.broker_order_id = broker_order_id
        record.status = OrderStatus.ACKNOWLEDGED

    def reconcile(self, intent_id: str, *, broker_order_id: str,
                  status: OrderStatus, filled_quantity: Decimal) -> None:
        record = self._record(intent_id)
        if record.status not in {OrderStatus.UNKNOWN, OrderStatus.ACKNOWLEDGED,
                                 OrderStatus.PARTIALLY_FILLED,
                                 OrderStatus.CANCEL_PENDING}:
            raise SafetyError("record is not awaiting broker reconciliation")
        if not broker_order_id:
            raise SafetyError("broker order id is required")
        if record.broker_order_id and record.broker_order_id != broker_order_id:
            raise SafetyError("broker order id mismatch")
        if status not in {OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED,
                          OrderStatus.FILLED, OrderStatus.CANCELLED,
                          OrderStatus.REJECTED, OrderStatus.EXPIRED}:
            raise SafetyError("invalid reconciled broker status")
        filled = _decimal(filled_quantity, "filled_quantity")
        if filled < 0 or filled > record.request.quantity:
            raise SafetyError("filled quantity is outside requested quantity")
        record.broker_order_id = broker_order_id
        record.filled_quantity = filled
        record.status = status

    def activate_kill_switch(self) -> None:
        self.kill_switch_active = True

    def _record(self, intent_id: str) -> OrderRecord:
        try:
            return self.records[intent_id]
        except KeyError:
            raise SafetyError("unknown intent_id") from None


def submit_with_uncertain_failure(
    ledger: OfflineOrderLedger,
    request: OrderRequest,
    transport: Callable[[OrderRequest], str],
) -> OrderRecord:
    """Test harness: record intent first; exceptions after call become UNKNOWN.

    Never retries. Caller must reconcile broker state before any further action.
    """
    record = ledger.create_intent(request)
    ledger.begin_submission(request.intent_id)
    try:
        broker_order_id = transport(request)
    except Exception:
        ledger.mark_unknown(request.intent_id)
        return record
    ledger.acknowledge(request.intent_id, broker_order_id)
    return record
