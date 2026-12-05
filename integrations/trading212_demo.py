"""Read-only Trading 212 DEMO API client.

This adapter deliberately exposes GET operations only. It cannot place, amend,
or cancel orders, and it is pinned to the Trading 212 paper-trading host.
Credentials must be supplied through environment variables, never source code.
"""
from __future__ import annotations

import base64
import json
import os
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


DEMO_BASE_URL = "https://demo.trading212.com/api/v0"
DEFAULT_TIMEOUT_SECONDS = 10


class Trading212APIError(RuntimeError):
    """Sanitised API/transport error that never includes request credentials."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class Trading212RateLimitError(Trading212APIError):
    """HTTP 429. Exposes Retry-After; the client never automatically retries."""
    def __init__(self, retry_after: str | None = None) -> None:
        super().__init__(
            "Trading 212 DEMO rate limit reached; request was not retried.",
            status_code=429,
        )
        self.retry_after = retry_after


class Trading212DemoClient:
    """Minimal read-only client for the Trading 212 DEMO environment."""

    def __init__(
        self,
        api_key: str | None = None,
        api_secret: str | None = None,
        *,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("TRADING212_DEMO_API_KEY", "")
        self.api_secret = api_secret or os.getenv("TRADING212_DEMO_API_SECRET", "")
        if not self.api_key.strip() or not self.api_secret.strip():
            raise ValueError(
                "Set TRADING212_DEMO_API_KEY and TRADING212_DEMO_API_SECRET "
                "in the deployment secrets."
            )
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.timeout = timeout
        self._opener = opener or urlopen

    def _headers(self) -> dict[str, str]:
        raw = f"{self.api_key}:{self.api_secret}".encode("utf-8")
        token = base64.b64encode(raw).decode("ascii")
        return {
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "User-Agent": "SAFETRADE-AI/0.1-demo-readonly",
        }

    def _get(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        # Endpoint names are internal constants; reject absolute URLs and traversal.
        if not endpoint.startswith("/") or "://" in endpoint or ".." in endpoint:
            raise ValueError("Only fixed relative API endpoints are permitted")
        query = urlencode({k: v for k, v in (params or {}).items() if v is not None})
        url = f"{DEMO_BASE_URL}{endpoint}"
        if query:
            url = f"{url}?{query}"
        request = Request(url, headers=self._headers(), method="GET")
        try:
            with self._opener(request, timeout=self.timeout) as response:
                status = getattr(response, "status", 200)
                if status == 429:
                    headers = getattr(response, "headers", None)
                    retry_after = headers.get("Retry-After") if headers else None
                    raise Trading212RateLimitError(retry_after)
                if status != 200:
                    raise Trading212APIError(
                        f"Trading 212 DEMO returned HTTP {status}.",
                        status_code=status,
                    )
                payload = response.read()
        except HTTPError as exc:
            # Do not include the response body: it may contain account details.
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                raise Trading212RateLimitError(retry_after) from None
            raise Trading212APIError(
                f"Trading 212 DEMO returned HTTP {exc.code}.",
                status_code=exc.code,
            ) from None
        except (URLError, TimeoutError, OSError) as exc:
            raise Trading212APIError(
                f"Trading 212 DEMO transport failure: {type(exc).__name__}."
            ) from None
        try:
            return json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise Trading212APIError("Trading 212 DEMO returned invalid JSON.") from None

    def account_summary(self) -> dict[str, Any]:
        result = self._get("/equity/account/summary")
        if not isinstance(result, dict):
            raise Trading212APIError("Unexpected account-summary response shape.")
        return result

    def positions(self, ticker: str | None = None) -> list[dict[str, Any]]:
        result = self._get("/equity/positions", {"ticker": ticker})
        if not isinstance(result, list):
            raise Trading212APIError("Unexpected positions response shape.")
        return result

    def pending_orders(self) -> list[dict[str, Any]]:
        result = self._get("/equity/orders")
        if not isinstance(result, list):
            raise Trading212APIError("Unexpected pending-orders response shape.")
        return result

    def instruments(self) -> list[dict[str, Any]]:
        result = self._get("/equity/metadata/instruments")
        if not isinstance(result, list):
            raise Trading212APIError("Unexpected instruments response shape.")
        return result

    def historical_orders(
        self, *, limit: int = 50, cursor: int | None = None
    ) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ValueError("Historical-order limit must be between 1 and 50.")
        if cursor is not None and (
            isinstance(cursor, bool) or not isinstance(cursor, int) or cursor < 0
        ):
            raise ValueError("Historical-order cursor must be a non-negative integer.")
        result = self._get(
            "/equity/history/orders", {"limit": limit, "cursor": cursor}
        )
        if (not isinstance(result, dict)
                or not isinstance(result.get("items"), list)
                or ("nextPagePath" in result
                    and result["nextPagePath"] is not None
                    and not isinstance(result["nextPagePath"], str))):
            raise Trading212APIError("Unexpected historical-orders response shape.")
        return result
