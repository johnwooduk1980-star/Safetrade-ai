"""Isolated, read-only Trading 212 demo connector boundary.

This module has no concrete HTTP client and performs no network I/O by itself.
A future transport must honour the explicit TLS, timeout and no-redirect contract.
Tests use only an in-memory fake transport and dummy credentials.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Protocol

from research.trading212_demo_auth import (
    API_ROOT,
    DEMO_ORIGIN,
    DemoAuthError,
    SecretProvider,
    basic_auth_header,
    load_demo_credentials,
    validate_demo_origin,
    validate_read_request,
)

ACCOUNT_SUMMARY_PATH = f"{API_ROOT}/equity/account/summary"
REQUEST_TIMEOUT_SECONDS = (3.05, 8.0)


class DemoTransport(Protocol):
    """Minimal injected transport contract; no generic request method."""

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: tuple[float, float],
        verify_tls: bool,
        allow_redirects: bool,
    ) -> "DemoResponse": ...


class DemoResponse(Protocol):
    status_code: int

    def json(self) -> Any: ...


class DemoConnectorError(RuntimeError):
    """Secret-free, fail-closed connector error."""


@dataclass(frozen=True)
class DemoAccountSummaryClient:
    """One-operation client; construction is inert and never reads secrets."""

    secret_provider: SecretProvider
    transport: DemoTransport

    def __repr__(self) -> str:\n        return "DemoAccountSummaryClient([REDACTED])"\n\n    def fetch_account_summary(self) -> dict[str, Any]:
        """Perform exactly one approved GET; caller must separately approve use."""
        try:
            origin = validate_demo_origin(DEMO_ORIGIN)
            path = validate_read_request("GET", ACCOUNT_SUMMARY_PATH)
            credentials = load_demo_credentials(self.secret_provider)
            authorization = basic_auth_header(credentials)

            # The URL is assembled only from constants; no caller input is accepted.
            url = f"{origin}{path}"
            response = self.transport.get(
                url,
                headers={"Authorization": authorization.value, "Accept": "application/json"},
                timeout=REQUEST_TIMEOUT_SECONDS,
                verify_tls=True,
                allow_redirects=False,
            )
        except DemoAuthError:
            raise DemoConnectorError("demo connector configuration rejected") from None
        except Exception:
            # Suppress transport/provider exception text: it may contain credentials.
            raise DemoConnectorError("demo account-summary request failed") from None

        status = getattr(response, "status_code", None)
        if not isinstance(status, int) or status < 200 or status >= 300:
            # Includes redirects, auth failures, throttling and server errors.
            raise DemoConnectorError("demo account-summary response rejected")

        try:
            payload = response.json()
        except Exception:
            raise DemoConnectorError("demo account-summary response invalid") from None

        if not isinstance(payload, dict):
            raise DemoConnectorError("demo account-summary response invalid")
        return payload
