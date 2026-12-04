"""Atomic in-memory commit boundary for one dashboard watchlist scan."""
from __future__ import annotations

from copy import deepcopy
from contextlib import contextmanager


def capture_dashboard_scan_state(state, broker):
    """Capture the full account before the first ticker in a scan is processed."""
    return {
        "state": deepcopy(state),
        "cash": broker.cash,
        "positions": deepcopy(broker.positions),
    }


def rollback_dashboard_scan(state, broker, snapshot):
    """Restore account and broker views to the pre-scan snapshot."""
    state.clear()
    state.update(deepcopy(snapshot["state"]))
    broker.cash = snapshot["cash"]
    broker.positions.clear()
    broker.positions.update(deepcopy(snapshot["positions"]))
    broker.state = state
    broker.positions = state["positions"]


def commit_dashboard_scan(
    state, broker, scan_rows, watchlist, scan_date, persist, before_snapshot=None
):
    """Persist scan metadata/account together, restoring pre-scan state on failure."""
    snapshot = (
        capture_dashboard_scan_state(state, broker)
        if before_snapshot is None else before_snapshot
    )
    try:
        state["cash"] = broker.cash
        state["watchlist"] = list(watchlist)
        state["last_scan"] = deepcopy(scan_rows)
        state["last_scan_date"] = scan_date
        persist(state)
    except BaseException:
        rollback_dashboard_scan(state, broker, snapshot)
        raise


@contextmanager
def dashboard_scan_guard(state, broker, snapshot):
    """Roll back the complete watchlist if execution is interrupted at any point."""
    try:
        yield
    except BaseException:
        rollback_dashboard_scan(state, broker, snapshot)
        raise
