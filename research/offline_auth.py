"""Offline credential hygiene primitives; not a broker authentication client."""
from __future__ import annotations

import hmac
import re
from typing import Any

_SECRET_KEYS = re.compile(r"(secret|password|token|api[_-]?key|authorization|credential|private[_-]?key)", re.I)
_BEARER = re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]+")
_BASIC = re.compile(r"(?i)\b(basic\s+)[A-Za-z0-9+/=]+")
_ASSIGNMENT = re.compile(r"(?i)(api[_-]?key|api[_-]?secret|password|token|authorization)\s*[:=]\s*([^\s,;]+)")


def validate_credential_pair(key: object, secret: object) -> bool:
    """Validate presence/shape only; never returns or logs credential material."""
    return (isinstance(key, str) and isinstance(secret, str)
            and 8 <= len(key) <= 512 and 16 <= len(secret) <= 2048
            and not any(ch.isspace() for ch in key + secret))


def verify_shared_secret(expected: str, supplied: str) -> bool:
    if not isinstance(expected, str) or not isinstance(supplied, str):
        return False
    if not expected or not supplied:
        return False
    return hmac.compare_digest(expected.encode("utf-8"), supplied.encode("utf-8"))


def redact_text(value: str) -> str:
    if not isinstance(value, str):
        return "[REDACTED]"
    value = _BEARER.sub(r"\1[REDACTED]", value)
    value = _BASIC.sub(r"\1[REDACTED]", value)
    return _ASSIGNMENT.sub(r"\1=[REDACTED]", value)


def redact_sensitive(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: ("[REDACTED]" if _SECRET_KEYS.search(str(key))
                      else redact_sensitive(item))
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive(item) for item in value)
    if isinstance(value, str):
        return redact_text(value)
    return value
