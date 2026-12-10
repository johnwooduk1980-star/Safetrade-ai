"""SQLite-backed offline broker journal prototype.

Research/test-only: no broker or network integration. Not approved for account use.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional

from research.live_broker_safety import OrderRequest, OrderStatus, SafetyError


def _quantity(value: object) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise SafetyError("invalid fill quantity") from None
    if not result.is_finite() or result < 0:
        raise SafetyError("invalid fill quantity")
    return result


class DurableOfflineJournal:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._initialize()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _initialize(self):
        with closing(self._connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS intents (
                intent_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity TEXT NOT NULL,
                limit_price TEXT NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                broker_order_id TEXT UNIQUE,
                filled_quantity TEXT NOT NULL DEFAULT '0'
            )""")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_intents_broker_order_id "
                       "ON intents(broker_order_id) WHERE broker_order_id IS NOT NULL")
            db.execute("""CREATE TABLE IF NOT EXISTS controls (
                name TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )""")
            db.execute("INSERT OR IGNORE INTO controls(name,value) VALUES('kill_switch','0')")

    @property
    def kill_switch_active(self) -> bool:
        with closing(self._connect()) as db:
            row = db.execute("SELECT value FROM controls WHERE name='kill_switch'").fetchone()
            return row is not None and row[0] == "1"

    def activate_kill_switch(self) -> None:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE controls SET value='1' WHERE name='kill_switch'")
            db.commit()

    def create_intent(self, request: OrderRequest) -> None:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            flag = db.execute("SELECT value FROM controls WHERE name='kill_switch'").fetchone()
            if flag is None or flag[0] != "0":
                db.rollback()
                raise SafetyError("kill switch blocks new intents")
            try:
                db.execute("""INSERT INTO intents
                    (intent_id,symbol,side,quantity,limit_price,currency,status,filled_quantity)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (request.intent_id, request.symbol, request.side,
                     str(request.quantity), str(request.limit_price), request.currency,
                     OrderStatus.INTENT_CREATED.value, "0"))
            except sqlite3.IntegrityError:
                db.rollback()
                raise SafetyError("duplicate intent_id") from None
            db.commit()

    def transition(self, intent_id: str, expected: OrderStatus,
                   new_status: OrderStatus, broker_order_id: Optional[str] = None,
                   filled_quantity: str = "0") -> None:
        allowed = {
            (OrderStatus.INTENT_CREATED, OrderStatus.SUBMITTING),
            (OrderStatus.SUBMITTING, OrderStatus.UNKNOWN),
            (OrderStatus.SUBMITTING, OrderStatus.ACKNOWLEDGED),
            (OrderStatus.UNKNOWN, OrderStatus.ACKNOWLEDGED),
            (OrderStatus.UNKNOWN, OrderStatus.PARTIALLY_FILLED),
            (OrderStatus.UNKNOWN, OrderStatus.FILLED),
            (OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED),
            (OrderStatus.ACKNOWLEDGED, OrderStatus.FILLED),
            (OrderStatus.PARTIALLY_FILLED, OrderStatus.PARTIALLY_FILLED),
            (OrderStatus.PARTIALLY_FILLED, OrderStatus.FILLED),
        }
        if (expected, new_status) not in allowed:
            raise SafetyError("invalid journal state transition")
        filled = _quantity(filled_quantity)
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status,quantity,broker_order_id,filled_quantity "
                             "FROM intents WHERE intent_id=?", (intent_id,)).fetchone()
            if row is None or row[0] != expected.value:
                db.rollback()
                raise SafetyError("missing intent or stale journal state")
            if new_status in {OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED,
                              OrderStatus.FILLED} and not (broker_order_id or row[2]):
                db.rollback()
                raise SafetyError("broker order id required")
            if row[2] and broker_order_id and row[2] != broker_order_id:
                db.rollback()
                raise SafetyError("broker order id mismatch")
            requested = _quantity(row[1])
            previous = _quantity(row[3])
            if filled < previous:
                db.rollback()
                raise SafetyError("cumulative fill quantity cannot decrease")
            if filled > requested:
                db.rollback()
                raise SafetyError("fill quantity outside requested quantity")
            try:
                db.execute("""UPDATE intents SET status=?,broker_order_id=COALESCE(?,broker_order_id),
                           filled_quantity=? WHERE intent_id=?""",
                           (new_status.value, broker_order_id, str(filled), intent_id))
            except sqlite3.IntegrityError:
                db.rollback()
                raise SafetyError("broker order id already belongs to another intent") from None
            db.commit()

    def get_intent(self, intent_id: str):
        with closing(self._connect()) as db:
            row = db.execute("""SELECT intent_id,symbol,side,quantity,limit_price,currency,
                              status,broker_order_id,filled_quantity FROM intents WHERE intent_id=?""",
                             (intent_id,)).fetchone()
        if row is None:
            return None
        keys = ("intent_id","symbol","side","quantity","limit_price","currency",
                "status","broker_order_id","filled_quantity")
        return dict(zip(keys, row))
