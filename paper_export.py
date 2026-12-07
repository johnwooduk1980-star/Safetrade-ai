"""Small, side-effect-free helpers for private paper-account exports."""

from __future__ import annotations

import hmac
import json
from typing import Any


MIN_EXPORT_PIN_LENGTH = 20


def export_pin_is_configured(value: Any) -> bool:
    """Return whether a server-side export PIN meets the minimum length."""
    return isinstance(value, str) and len(value) >= MIN_EXPORT_PIN_LENGTH


def export_pin_matches(entered: str, configured: str) -> bool:
    """Compare PINs without a content-dependent early exit."""
    if not export_pin_is_configured(configured) or not isinstance(entered, str):
        return False
    return hmac.compare_digest(entered, configured)


def serialize_paper_state(state: dict[str, Any]) -> bytes:
    """Serialize a snapshot without mutating the supplied account state."""
    return json.dumps(
        state,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")
