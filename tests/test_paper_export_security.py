from __future__ import annotations

import json

import pytest

from paper_export import (
    export_pin_is_configured,
    export_pin_matches,
    serialize_paper_state,
)


def test_pin_requires_at_least_twenty_characters():
    assert not export_pin_is_configured("")
    assert not export_pin_is_configured("x" * 19)
    assert export_pin_is_configured("x" * 20)


@pytest.mark.parametrize("value", [None, 123, b"x" * 24, ["x" * 24]])
def test_pin_configuration_rejects_non_strings(value):
    assert not export_pin_is_configured(value)


def test_pin_comparison_accepts_only_exact_match():
    configured = "unique-test-pin-value-123456"
    assert export_pin_matches(configured, configured)
    assert not export_pin_matches(configured + "x", configured)
    assert not export_pin_matches("", configured)
    assert not export_pin_matches(configured, "short")


def test_export_serializes_snapshot_without_mutating_it():
    state = {
        "cash": 42.5,
        "positions": {"VUSA.L": {"quantity": 0.25}},
        "trades": [{"ticker": "MSFT", "pnl": 1.5}],
        "locked": True,
    }
    before = json.loads(json.dumps(state))
    payload = serialize_paper_state(state)
    assert json.loads(payload) == before
    assert state == before


def test_export_rejects_non_finite_numbers():
    with pytest.raises(ValueError):
        serialize_paper_state({"cash": float("nan")})
