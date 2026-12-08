"""Read-only Trading 212 demo API client.

This module intentionally exposes GET-only account-summary access. It has no
order-placement methods and hard-codes the demo host so live credentials or
live endpoints cannot be selected through configuration.
"""
from __future__ import annotations

import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEMO_BASE_URL = "https://demo.trading212.com/api/v0"
ACCOUNT_SUMMARY_PATH = "/equity/account/summary"


class Trading212DemoError(RuntimeError):
    """Safe-to-display Trading 212 demo connection error."""


def get_demo_account_summary(api_key: str, api_secret: str, timeout: int = 10) -> dict:
    """Fetch the authenticated demo account summary; never sends an order."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise Trading212DemoError("Trading 212 demo API key is missing.")
    if not isinstance(api_secret, str) or not api_secret.strip():
        raise Trading212DemoError("Trading 212 demo API secret is missing.")
    if timeout < 1 or timeout > 30:
        raise ValueError("timeout must be between 1 and 30 seconds")

    token = base64.b64encode(
        f"{api_key.strip()}:{api_secret.strip()}".encode("utf-8")
    ).decode("ascii")
    request = Request(
        DEMO_BASE_URL + ACCOUNT_SUMMARY_PATH,
        headers={
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "User-Agent": "SAFETRADE-AI-demo-readonly/1.0",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise Trading212DemoError(
                    f"Trading 212 demo returned HTTP {response.status}."
                )
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise Trading212DemoError(
                "Demo authentication failed or the key lacks account-summary permission. "
                "Check that the key belongs to the Demo account and has read access."
            ) from None
        raise Trading212DemoError(
            f"Trading 212 demo returned HTTP {exc.code}."
        ) from None
    except (URLError, TimeoutError):
        raise Trading212DemoError(
            "Could not reach Trading 212 demo. Check connectivity and try again."
        ) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Trading212DemoError(
            "Trading 212 demo returned an unreadable response."
        ) from None

    if not isinstance(payload, dict):
        raise Trading212DemoError("Trading 212 demo returned an unexpected response.")
    return payload
