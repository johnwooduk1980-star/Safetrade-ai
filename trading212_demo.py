"""Read-only Trading 212 demo API client.

This module intentionally exposes GET-only account-summary access. It has no
order-placement methods and hard-codes the demo host so live credentials or
live endpoints cannot be selected through configuration.
"""
from __future__ import annotations

import base64
import json
import math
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


def _demo_post(path: str, payload: dict, api_key: str, api_secret: str, timeout: int = 10) -> dict:
    """Send one explicitly approved POST to the fixed demo host. Never retries."""
    if not api_key.strip() or not api_secret.strip():
        raise Trading212DemoError("Trading 212 demo credentials are missing.")
    if timeout < 1 or timeout > 30:
        raise ValueError("timeout must be between 1 and 30 seconds")
    if not path.startswith("/equity/orders/") or path not in {
        "/equity/orders/limit", "/equity/orders/stop"
    }:
        raise Trading212DemoError("Unsupported demo order endpoint.")
    token = base64.b64encode(f"{api_key}:{api_secret}".encode()).decode("ascii")
    request = Request(
        DEMO_BASE_URL + path,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "SAFETRADE-AI-demo-order-gated/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Deliberately do not retry: Trading 212 documents order POSTs as
        # non-idempotent, so a timeout/retry can create a duplicate order.
        raise Trading212DemoError(
            f"Trading 212 demo order request returned HTTP {exc.code}. "
            "Check pending orders before attempting anything again."
        ) from None
    except (URLError, TimeoutError):
        raise Trading212DemoError(
            "Demo order request outcome is uncertain. Do not retry automatically; "
            "check pending orders and order history first."
        ) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Trading212DemoError(
            "Demo order response was unreadable. Check pending orders before retrying."
        ) from None
    if not isinstance(result, dict) or "id" not in result:
        raise Trading212DemoError(
            "Demo order response did not contain an order ID. Check order history."
        )
    return result


def place_demo_limit_buy(
    api_key: str, api_secret: str, ticker: str, quantity: float,
    limit_price: float, time_validity: str = "DAY", *, approved: bool = False,
) -> dict:
    """Place one limit BUY only after a separate exact-order approval."""
    if approved is not True:
        raise Trading212DemoError("Order blocked: explicit approval is required.")
    if not ticker or not ticker.endswith("_EQ"):
        raise Trading212DemoError("Use the exact Trading 212 equity ticker from its instruments list.")
    if not math.isfinite(float(quantity)) or not math.isfinite(float(limit_price)) or quantity <= 0 or limit_price <= 0:
        raise Trading212DemoError("Quantity and limit price must be positive.")
    if time_validity not in {"DAY", "GOOD_TILL_CANCEL"}:
        raise Trading212DemoError("Invalid order time validity.")
    return _demo_post(
        "/equity/orders/limit",
        {"ticker": ticker, "quantity": float(quantity),
         "limitPrice": float(limit_price), "timeValidity": time_validity},
        api_key, api_secret,
    )


def place_demo_stop_sell(
    api_key: str, api_secret: str, ticker: str, quantity: float,
    stop_price: float, time_validity: str = "GOOD_TILL_CANCEL", *,
    approved: bool = False,
) -> dict:
    """Place one protective stop SELL after the entry fill is confirmed."""
    if approved is not True:
        raise Trading212DemoError("Stop order blocked: explicit approval is required.")
    if not ticker or not ticker.endswith("_EQ"):
        raise Trading212DemoError("Use the exact Trading 212 equity ticker from its instruments list.")
    if not math.isfinite(float(quantity)) or not math.isfinite(float(stop_price)) or quantity <= 0 or stop_price <= 0:
        raise Trading212DemoError("Quantity and stop price must be positive.")
    if time_validity not in {"DAY", "GOOD_TILL_CANCEL"}:
        raise Trading212DemoError("Invalid stop order time validity.")
    return _demo_post(
        "/equity/orders/stop",
        {"ticker": ticker, "quantity": -float(quantity),
         "stopPrice": float(stop_price), "timeValidity": time_validity},
        api_key, api_secret,
    )


def get_demo_positions(api_key: str, api_secret: str, timeout: int = 10):
    """Fetch current demo positions for protective-stop quantity verification."""
    if not api_key.strip() or not api_secret.strip():
        raise Trading212DemoError("Trading 212 demo credentials are missing.")
    token = base64.b64encode(f"{api_key}:{api_secret}".encode()).decode("ascii")
    request = Request(
        DEMO_BASE_URL + "/equity/positions",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError):
        raise Trading212DemoError("Could not verify current demo positions.") from None
    if not isinstance(payload, list):
        raise Trading212DemoError("Unexpected demo positions response.")
    return payload


def get_demo_instruments(api_key: str, api_secret: str, timeout: int = 20) -> list:
    """Fetch official demo instrument metadata; callers must match ticker/name/ISIN."""
    if not api_key.strip() or not api_secret.strip():
        raise Trading212DemoError("Trading 212 demo credentials are missing.")
    if timeout < 1 or timeout > 30:
        raise ValueError("timeout must be between 1 and 30 seconds")
    token = base64.b64encode(f"{api_key}:{api_secret}".encode()).decode("ascii")
    request = Request(
        DEMO_BASE_URL + "/equity/metadata/instruments",
        headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError):
        raise Trading212DemoError("Could not retrieve official demo instrument metadata.") from None
    if not isinstance(payload, list):
        raise Trading212DemoError("Unexpected demo instruments response.")
    return payload
