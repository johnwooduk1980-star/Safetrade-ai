"""Offline-only Trading 212 demo authentication boundary.

No HTTP client, network access, secret-store implementation or order capability.
Credentials must be supplied by a future private secret-provider integration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlsplit


DEMO_ORIGIN = "https://demo.trading212.com"
API_ROOT = "/api/v0"
ALLOWED_READ_PATHS = frozenset({
    # Only the account-summary GET is currently approved for first auth.
    # Add other paths only after checking the current vendor OpenAPI schema.
    "/api/v0/equity/account/summary",
})
ALLOWED_METHOD = "GET"


class DemoAuthError(ValueError):
    """Generic, secret-free configuration failure."""


class SecretProvider(Protocol):
    def get_secret(self, name: str) -> str: ...


@dataclass(frozen=True)
class DemoCredentials:
    api_key: str = field(repr=False)
    api_secret: str = field(repr=False)

    def __repr__(self) -> str:
        return "DemoCredentials([REDACTED])"

    def __str__(self) -> str:
        return "DemoCredentials([REDACTED])"


def validate_demo_origin(origin: str = DEMO_ORIGIN) -> str:
    """Accept only the literal demo origin; no caller-controlled URL parts."""
    if not isinstance(origin, str):
        raise DemoAuthError("demo origin rejected")
    try:
        parsed = urlsplit(origin)
        valid = (
            parsed.scheme == "https"
            and parsed.hostname == "demo.trading212.com"
            and parsed.netloc == "demo.trading212.com"
            and parsed.path == ""
            and not parsed.query
            and not parsed.fragment
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        valid = False
    if not valid:
        raise DemoAuthError("demo origin rejected")
    return DEMO_ORIGIN


def validate_read_request(method: str, path: str) -> str:
    """Only fixed GET resources are allowed; never accepts an arbitrary URL."""
    if method != ALLOWED_METHOD or path not in ALLOWED_READ_PATHS:
        raise DemoAuthError("read-only endpoint rejected")
    return path


def load_demo_credentials(provider: SecretProvider) -> DemoCredentials:
    """Read named values from an injected private secret provider only."""
    try:
        key = provider.get_secret("TRADING212_DEMO_API_KEY")
        secret = provider.get_secret("TRADING212_DEMO_API_SECRET")
    except Exception:
        raise DemoAuthError("demo credentials unavailable") from None
    if (not isinstance(key, str) or not isinstance(secret, str)
            or not 8 <= len(key) <= 512
            or not 16 <= len(secret) <= 2048
            or any(ch.isspace() for ch in key + secret)):
        raise DemoAuthError("demo credentials unavailable")
    return DemoCredentials(key, secret)


@dataclass(frozen=True)
class SensitiveAuthorizationHeader:
    value: str = field(repr=False)

    def __repr__(self) -> str:
        return "SensitiveAuthorizationHeader([REDACTED])"

    def __str__(self) -> str:
        return "SensitiveAuthorizationHeader([REDACTED])"


def basic_auth_header(credentials: DemoCredentials) -> SensitiveAuthorizationHeader:
    """Create an ephemeral, redacted header wrapper; performs no network operation.

    The value property is for a future transport boundary only. Never log, persist,
    display or include it in exceptions.
    """
    import base64

    token = base64.b64encode(
        f"{credentials.api_key}:{credentials.api_secret}".encode("utf-8")
    ).decode("ascii")
    return SensitiveAuthorizationHeader(f"Basic {token}")
