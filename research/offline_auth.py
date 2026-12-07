"""Offline-only authentication and safe diagnostic redaction helpers."""
from __future__ import annotations

import hmac
import re
from typing import Any

_SECRET_KEYS = re.compile(r"(secret|password|token|api[_-]?key|authorization|credential)", re.I)


def verify_shared_secret(expected: str, supplied: str) -> bool:
    """Constant-time comparison; never includes either value in an error."""
    if not isinstance(expected, str) or not isinstance(supplied, str):
        return False
    if not expected or not supplied:
        return False
    return hmac.compare_digest(expected.encode("utf-8"), supplied.encode("utf-8"))


def redact_sensitive(value: Any) -> Any:
    """Return a diagnostic-safe copy; never mutate the caller's data."""
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if _SECRET_KEYS.search(str(key))
                  else redact_sensitive(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive(item) for item in value)
    return value
