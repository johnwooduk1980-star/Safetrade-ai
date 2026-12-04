"""Atomic in-memory commit boundary for one dashboard watchlist scan.

The caller executes ticker sessions first, then this boundary commits the
resulting account snapshot. If persistence fails, the complete pre-commit
in-memory broker/account snapshot is restored.
"""
from __future__ import annotations

from copy import deepcopy


def commit_dashboard_scan(state, broker, scan_rows, watchlist, scan_date, persist):
    """Persist scan metadata and account together, rolling back on any failure."""
    before_state = deepcopy(state)
    before_cash = broker.cash
    before_positions = deepcopy(broker.positions)
    try:
        state["cash"] = broker.cash
        state["watchlist"] = list(watchlist)
        state["last_scan"] = deepcopy(scan_rows)
        state["last_scan_date"] = scan_date
        persist(state)
    except BaseException:
        state.clear()
        state.update(before_state)
        broker.cash = before_cash
        broker.positions.clear()
        broker.positions.update(before_positions)
        broker.state = state
        broker.positions = state["positions"]
        raise
