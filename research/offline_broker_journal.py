"""SQLite-backed offline broker journal prototype.

Research/test-only. No broker/network integration. A production journal requires
independent review, migration strategy, filesystem durability assessment and
operational controls before use with any account.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from research.live_broker_safety import OrderRequest, OrderStatus, SafetyError


class DurableOfflineJournal:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._initialize()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def _initialize(self):
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS intents (
                intent_id TEXT PRIMARY KEY,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                quantity TEXT NOT NULL,
                limit_price TEXT NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL,
                broker_order_id TEXT,
                filled_quantity TEXT NOT NULL DEFAULT '0'
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS controls (
                name TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )""")
            db.execute("INSERT OR IGNORE INTO controls(name,value) VALUES('kill_switch','0')")

    @property
    def kill_switch_active(self) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT value FROM controls WHERE name='kill_switch'").fetchone()
            return row is not None and row[0] == "1"

    def activate_kill_switch(self) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE controls SET value='1' WHERE name='kill_switch'")
            db.commit()

    def create_intent(self, request: OrderRequest) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            flag = db.execute("SELECT value FROM controls WHERE name='kill_switch'").fetchone()
            if flag and flag[0] == "1":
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
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status,quantity,broker_order_id FROM intents WHERE intent_id=?",
                             (intent_id,)).fetchone()
            if row is None or row[0] != expected.value:
                db.rollback()
                raise SafetyError("missing intent or stale journal state")
            if new_status in {OrderStatus.ACKNOWLEDGED, OrderStatus.PARTIALLY_FILLED,
                              OrderStatus.FILLED} and not broker_order_id and not row[2]:
                db.rollback()
                raise SafetyError("broker order id required")
            if row[2] and broker_order_id and row[2] != broker_order_id:
                db.rollback()
                raise SafetyError("broker order id mismatch")
            try:
                filled = float(filled_quantity)
                requested = float(row[1])
            except (TypeError, ValueError):
                db.rollback()
                raise SafetyError("invalid fill quantity") from None
            if filled < 0 or filled > requested:
                db.rollback()
                raise SafetyError("fill quantity outside requested quantity")
            db.execute("""UPDATE intents SET status=?,broker_order_id=COALESCE(?,broker_order_id),
                       filled_quantity=? WHERE intent_id=?""",
                       (new_status.value, broker_order_id, str(filled_quantity), intent_id))
            db.commit()

    def get_intent(self, intent_id: str):
        with self._connect() as db:
            row = db.execute("""SELECT intent_id,symbol,side,quantity,limit_price,currency,
                              status,broker_order_id,filled_quantity FROM intents WHERE intent_id=?""",
                             (intent_id,)).fetchone()
        if row is None:
            return None
        keys = ("intent_id","symbol","side","quantity","limit_price","currency",
                "status","broker_order_id","filled_quantity")
        return dict(zip(keys, row))
