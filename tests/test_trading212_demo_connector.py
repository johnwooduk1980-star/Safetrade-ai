import base64
import unittest

from research.trading212_demo_connector import (
    ACCOUNT_SUMMARY_PATH,
    DEMO_ORIGIN,
    REQUEST_TIMEOUT_SECONDS,
    DemoAccountSummaryClient,
    DemoConnectorError,
)


DUMMY_KEY = "offline-demo-key-123"
DUMMY_SECRET = "offline-demo-secret-value-123456"


class FakeSecretProvider:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def get_secret(self, name):
        self.calls.append(name)
        if self.fail:
            raise RuntimeError("do not leak " + DUMMY_SECRET)
        return {
            "TRADING212_DEMO_API_KEY": DUMMY_KEY,
            "TRADING212_DEMO_API_SECRET": DUMMY_SECRET,
        }.get(name)


class FakeResponse:
    def __init__(self, status=200, payload=None, json_error=False):
        self.status_code = status
        self.payload = {"account": "offline-fixture"} if payload is None else payload
        self.json_error = json_error

    def json(self):
        if self.json_error:
            raise RuntimeError("body must not leak " + DUMMY_SECRET)
        return self.payload


class FakeTransport:
    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse()
        self.error = error
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise RuntimeError("transport leaked " + DUMMY_SECRET)
        return self.response


class IsolatedDemoConnectorTests(unittest.TestCase):
    def test_construction_is_inert(self):
        provider = FakeSecretProvider()
        transport = FakeTransport()
        DemoAccountSummaryClient(provider, transport)
        self.assertEqual(provider.calls, [])
        self.assertEqual(transport.calls, [])

    def test_one_fixed_get_with_tls_timeout_and_redirects_disabled(self):
        provider = FakeSecretProvider()
        transport = FakeTransport(FakeResponse(payload={"fixture": "ok"}))
        client = DemoAccountSummaryClient(provider, transport)

        self.assertEqual(client.fetch_account_summary(), {"fixture": "ok"})
        self.assertEqual(len(transport.calls), 1)
        url, kwargs = transport.calls[0]
        self.assertEqual(url, DEMO_ORIGIN + ACCOUNT_SUMMARY_PATH)
        self.assertEqual(kwargs["timeout"], REQUEST_TIMEOUT_SECONDS)
        self.assertIs(kwargs["verify_tls"], True)
        self.assertIs(kwargs["allow_redirects"], False)
        self.assertEqual(set(kwargs["headers"]), {"Authorization", "Accept"})
        expected = base64.b64encode(
            f"{DUMMY_KEY}:{DUMMY_SECRET}".encode()
        ).decode("ascii")
        self.assertEqual(kwargs["headers"]["Authorization"], "Basic " + expected)
        self.assertEqual(provider.calls, [
            "TRADING212_DEMO_API_KEY", "TRADING212_DEMO_API_SECRET"
        ])

    def test_redirect_auth_throttle_server_and_other_statuses_fail_closed(self):
        for status in (301, 302, 307, 401, 403, 429, 500):
            with self.subTest(status=status):
                transport = FakeTransport(FakeResponse(status=status))
                client = DemoAccountSummaryClient(FakeSecretProvider(), transport)
                with self.assertRaises(DemoConnectorError):
                    client.fetch_account_summary()
                self.assertEqual(len(transport.calls), 1)

    def test_malformed_payload_fails_closed(self):
        for response in (
            FakeResponse(payload=[]),
            FakeResponse(payload="not-an-object"),
            FakeResponse(json_error=True),
        ):
            with self.subTest(response=type(response).__name__):
                client = DemoAccountSummaryClient(FakeSecretProvider(), FakeTransport(response))
                with self.assertRaises(DemoConnectorError):
                    client.fetch_account_summary()

    def test_provider_and_transport_errors_are_redacted_and_not_retried(self):
        for provider, transport in (
            (FakeSecretProvider(fail=True), FakeTransport()),
            (FakeSecretProvider(), FakeTransport(error=True)),
        ):
            client = DemoAccountSummaryClient(provider, transport)
            with self.assertRaises(DemoConnectorError) as caught:
                client.fetch_account_summary()
            self.assertNotIn(DUMMY_KEY, str(caught.exception))
            self.assertNotIn(DUMMY_SECRET, str(caught.exception))
            self.assertLessEqual(len(transport.calls), 1)

    def test_no_caller_controlled_url_method_or_path(self):
        client = DemoAccountSummaryClient(FakeSecretProvider(), FakeTransport())
        self.assertFalse(hasattr(client, "request"))
        self.assertFalse(hasattr(client, "place_order"))
        self.assertFalse(hasattr(client, "cancel_order"))
        self.assertFalse(hasattr(client, "fetch_url"))

    def test_no_retry_after_ambiguous_transport_failure(self):
        transport = FakeTransport(error=True)
        client = DemoAccountSummaryClient(FakeSecretProvider(), transport)
        with self.assertRaises(DemoConnectorError):
            client.fetch_account_summary()
        self.assertEqual(len(transport.calls), 1)


if __name__ == "__main__":
    unittest.main()
