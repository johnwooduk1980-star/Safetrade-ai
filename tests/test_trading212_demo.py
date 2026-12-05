from __future__ import annotations

import base64
import json
import unittest
from unittest.mock import patch

from integrations.trading212_demo import (
    DEMO_BASE_URL,
    Trading212APIError,
    Trading212DemoClient,
)


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class Trading212DemoClientTests(unittest.TestCase):
    def test_credentials_are_required(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ValueError):
                Trading212DemoClient(api_key="", api_secret="")

    def test_summary_uses_demo_host_and_basic_auth(self):
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            seen["method"] = request.get_method()
            seen["timeout"] = timeout
            return FakeResponse({"currency": "GBP", "totalValue": 50.0})

        client = Trading212DemoClient("demo-key", "demo-secret", opener=opener)
        result = client.account_summary()

        expected = base64.b64encode(b"demo-key:demo-secret").decode("ascii")
        self.assertEqual(result["currency"], "GBP")
        self.assertEqual(seen["url"], f"{DEMO_BASE_URL}/equity/account/summary")
        self.assertEqual(seen["auth"], f"Basic {expected}")
        self.assertEqual(seen["method"], "GET")
        self.assertEqual(seen["timeout"], 10)
        self.assertTrue(seen["url"].startswith("https://demo.trading212.com/"))

    def test_positions_query_is_encoded(self):
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            return FakeResponse([])

        client = Trading212DemoClient("k", "s", opener=opener)
        self.assertEqual(client.positions("AAPL_US_EQ"), [])
        self.assertTrue(seen["url"].endswith("/equity/positions?ticker=AAPL_US_EQ"))

    def test_rejects_untrusted_endpoint(self):
        client = Trading212DemoClient("k", "s", opener=lambda *_a, **_k: FakeResponse({}))
        with self.assertRaises(ValueError):
            client._get("https://live.trading212.com/api/v0/equity/orders")

    def test_non_list_positions_are_rejected(self):
        client = Trading212DemoClient("k", "s", opener=lambda *_a, **_k: FakeResponse({}))
        with self.assertRaises(Trading212APIError):
            client.positions()

    def test_historical_orders_validates_page_and_uses_read_only_endpoint(self):
        seen = {}
        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["method"] = request.get_method()
            return FakeResponse({"items": [{"order": {"id": 1}}], "nextPagePath": None})
        client = Trading212DemoClient("k", "s", opener=opener)
        result = client.historical_orders(limit=25, cursor=123)
        self.assertEqual(len(result["items"]), 1)
        self.assertIn("/equity/history/orders?limit=25&cursor=123", seen["url"])
        self.assertEqual(seen["method"], "GET")
        with self.assertRaises(ValueError):
            client.historical_orders(limit=51)

    def test_rate_limit_is_reported_without_automatic_retry(self):
        from urllib.error import HTTPError
        from io import BytesIO
        calls = []
        def opener(*_args, **_kwargs):
            calls.append("request")
            raise HTTPError("https://demo.trading212.com", 429, "rate limited",
                            {"Retry-After": "50"}, BytesIO(b"private"))
        from integrations.trading212_demo import Trading212RateLimitError
        client = Trading212DemoClient("k", "s", opener=opener)
        with self.assertRaises(Trading212RateLimitError) as caught:
            client.instruments()
        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(caught.exception.retry_after, "50")
        self.assertEqual(calls, ["request"])
        self.assertNotIn("private", str(caught.exception))

    def test_rate_limit_without_response_headers_is_safe(self):
        from integrations.trading212_demo import Trading212RateLimitError

        calls = []
        def opener(*_args, **_kwargs):
            calls.append("request")
            response = FakeResponse({})
            response.status = 429
            response.headers = None
            return response

        client = Trading212DemoClient("k", "s", opener=opener)
        with self.assertRaises(Trading212RateLimitError) as caught:
            client.instruments()
        self.assertIsNone(caught.exception.retry_after)
        self.assertEqual(calls, ["request"])

    def test_http_error_is_sanitised(self):
        from urllib.error import HTTPError
        from io import BytesIO

        def opener(*_args, **_kwargs):
            raise HTTPError("https://demo.trading212.com", 401, "unauthorised",
                            {}, BytesIO(b"private account payload"))

        client = Trading212DemoClient("k", "secret", opener=opener)
        with self.assertRaises(Trading212APIError) as caught:
            client.account_summary()
        self.assertEqual(caught.exception.status_code, 401)
        self.assertNotIn("private account payload", str(caught.exception))
        self.assertNotIn("secret", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
