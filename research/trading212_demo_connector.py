"""Isolated read-only Trading 212 demo connector.

Real HTTP transport is implemented but remains inert until fetch_account_summary()
is explicitly called. No service startup or dashboard import invokes it.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping, Protocol
from urllib.parse import urlsplit

from research.trading212_demo_auth import (
    API_ROOT, DEMO_ORIGIN, DemoAuthError, SecretProvider,
    basic_auth_header, load_demo_credentials,
    validate_demo_origin, validate_read_request,
)

ACCOUNT_SUMMARY_PATH = f"{API_ROOT}/equity/account/summary"
ACCOUNT_SUMMARY_URL = f"{DEMO_ORIGIN}{ACCOUNT_SUMMARY_PATH}"
REQUEST_TIMEOUT_SECONDS = (3.05, 8.0)


class EnvironmentSecretProvider:
    """Read only the two named values injected as private host environment secrets."""

    _ALLOWED = frozenset({
        "TRADING212_DEMO_API_KEY",
        "TRADING212_DEMO_API_SECRET",
    })

    def __repr__(self) -> str:
        return "EnvironmentSecretProvider([REDACTED])"

    def get_secret(self, name: str) -> str:
        if name not in self._ALLOWED:
            raise DemoAuthError("demo credentials unavailable")
        value = os.environ.get(name)
        if value is None:
            raise DemoAuthError("demo credentials unavailable")
        return value


class DemoResponse(Protocol):
    status_code: int

    def json(self) -> Any: ...
    def close(self) -> None: ...


class DemoTransport(Protocol):
    def get(
        self, url: str, *, headers: Mapping[str, str],
        timeout: tuple[float, float], verify_tls: bool,
        allow_redirects: bool,
    ) -> DemoResponse: ...


class RequestsDemoTransport:
    """Concrete requests transport with a fixed destination and safe defaults."""

    def __init__(self) -> None:
        import requests

        self._session = requests.Session()
        # Ignore HTTP(S)_PROXY, .netrc and other ambient process configuration.
        self._session.trust_env = False

    def __repr__(self) -> str:
        return "RequestsDemoTransport([SESSION REDACTED])"

    def get(
        self, url: str, *, headers: Mapping[str, str],
        timeout: tuple[float, float], verify_tls: bool,
        allow_redirects: bool,
    ) -> DemoResponse:
        try:
            parsed = urlsplit(url)
            exact_url = (
                parsed.scheme == "https"
                and parsed.netloc == "demo.trading212.com"
                and parsed.path == ACCOUNT_SUMMARY_PATH
                and not parsed.query and not parsed.fragment
                and parsed.username is None and parsed.password is None
            )
        except ValueError:
            exact_url = False
        if (
            not exact_url
            or timeout != REQUEST_TIMEOUT_SECONDS
            or verify_tls is not True
            or allow_redirects is not False
            or set(headers) != {"Authorization", "Accept"}
            or headers.get("Accept") != "application/json"
            or not str(headers.get("Authorization", "")).startswith("Basic ")
        ):
            raise DemoAuthError("demo transport policy rejected")

        return self._session.get(
            ACCOUNT_SUMMARY_URL,
            headers=dict(headers),
            timeout=REQUEST_TIMEOUT_SECONDS,
            verify=True,
            allow_redirects=False,
        )

    def close(self) -> None:
        self._session.close()


class DemoConnectorError(RuntimeError):
    """Secret-free, fail-closed connector error."""


@dataclass(frozen=True)
class DemoAccountSummaryClient:
    secret_provider: SecretProvider
    transport: DemoTransport

    def __repr__(self) -> str:
        return "DemoAccountSummaryClient([REDACTED])"

    def fetch_account_summary(self) -> dict[str, Any]:
        """Make one read-only GET. This method is never called automatically."""
        response = None
        try:
            validate_demo_origin(DEMO_ORIGIN)
            path = validate_read_request("GET", ACCOUNT_SUMMARY_PATH)
            if path != ACCOUNT_SUMMARY_PATH:
                raise DemoAuthError("read-only endpoint rejected")
            credentials = load_demo_credentials(self.secret_provider)
            authorization = basic_auth_header(credentials)
            response = self.transport.get(
                ACCOUNT_SUMMARY_URL,
                headers={
                    "Authorization": authorization.value,
                    "Accept": "application/json",
                },
                timeout=REQUEST_TIMEOUT_SECONDS,
                verify_tls=True,
                allow_redirects=False,
            )
            status = getattr(response, "status_code", None)
            if status != 200:
                raise DemoConnectorError("demo account-summary response rejected")
            payload = response.json()
            if not isinstance(payload, dict):
                raise DemoConnectorError("demo account-summary response invalid")
            return payload
        except DemoConnectorError:
            raise
        except Exception:
            # Never propagate requests/provider exception text or chained causes.
            raise DemoConnectorError("demo account-summary request failed") from None
        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass
