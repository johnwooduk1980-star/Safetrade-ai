"""HTTPS client for the Community Cloud paper-state API.

This adapter is intentionally opt-in: the dashboard is not switched to it until
migration and recovery checks have been completed. It has no trading endpoints.
"""
from __future__ import annotations

import json
import math
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from research.revisioned_json_store import ConcurrentStateUpdate


class RemoteStateError(RuntimeError):
    """Remote paper-state service is unavailable or returned invalid data."""


class CommunityCloudStateStore:
    def __init__(self, api_url: str, token: str, timeout: float = 8.0):
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        if not self.api_url.startswith("https://"):
            raise ValueError("SAFETRADE state API must use HTTPS.")
        if not token or len(token) < 32:
            raise ValueError("SAFETRADE API token must be at least 32 characters.")
        if not math.isfinite(timeout) or timeout <= 0 or timeout > 30:
            raise ValueError("timeout must be between 0 and 30 seconds.")

    def _request(self, method: str, payload: dict[str, Any] | None = None):
        data = None if payload is None else json.dumps(
            payload, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
        request = Request(
            self.api_url if self.api_url.endswith("/state") else self.api_url + "/state",
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Cache-Control": "no-store",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read(256 * 1024 + 1)
                if len(raw) > 256 * 1024:
                    raise RemoteStateError("State API response exceeded size limit.")
                return response.status, json.loads(raw.decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 409:
                raise ConcurrentStateUpdate(
                    "Remote paper account changed in another session; reload before retrying."
                ) from exc
            if exc.code in (401, 403):
                raise RemoteStateError("State API authentication failed; no save was attempted.") from exc
            raise RemoteStateError(f"State API returned HTTP {exc.code}; no save was retried.") from exc
        except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RemoteStateError(
                "State API request failed; account state was not assumed saved."
            ) from exc

    def read(self) -> tuple[dict[str, Any], int]:
        status, body = self._request("GET")
        if status != 200 or not isinstance(body, dict):
            raise RemoteStateError("State API returned an invalid read response.")
        state, revision = body.get("state"), body.get("revision")
        if (
            not isinstance(state, dict)
            or isinstance(revision, bool)
            or not isinstance(revision, int)
            or revision < 0
        ):
            raise RemoteStateError("State API returned a malformed account snapshot.")
        return state, revision

    def compare_and_swap(self, expected_revision: int, state: dict[str, Any]) -> int:
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        if not isinstance(state, dict):
            raise ValueError("state must be a dictionary.")
        json.dumps(state, allow_nan=False)
        status, body = self._request(
            "PUT", {"expected_revision": expected_revision, "state": state}
        )
        revision = body.get("revision") if isinstance(body, dict) else None
        if status != 200 or revision != expected_revision + 1:
            raise RemoteStateError("State API returned an invalid save acknowledgement.")
        return revision
