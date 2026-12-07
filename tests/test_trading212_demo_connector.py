import base64
import os
import unittest
from unittest.mock import patch

from research.trading212_demo_connector import (
    ACCOUNT_SUMMARY_PATH, ACCOUNT_SUMMARY_URL, DEMO_ORIGIN,
    REQUEST_TIMEOUT_SECONDS, DemoAccountSummaryClient,
    DemoConnectorError, EnvironmentSecretProvider, RequestsDemoTransport,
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
        self.closed = False

    def json(self):
        if self.json_error:
            raise RuntimeError("body must not leak " + DUMMY_SECRET)
        return self.payload

    def close(self):
        self.closed = True


class FakeTransport:
    def __init__(self, response=None, error=False):
        self.response = response or FakeResponse()
        self.error = error
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise RuntimeError("transport leaked " + DUMMY_SECRET)
        return self.response


class FakeSession:
    def __init__(self, response=None):
        self.response = response or FakeResponse()
        self.trust_env = True
        self.calls = []
        self.closed = False

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response

    def close(self):
        self.closed = True


class ConnectorTests(unittest.TestCase):
    def test_client_construction_is_inert(self):
        provider, transport = FakeSecretProvider(), FakeTransport()
        client = DemoAccountSummaryClient(provider, transport)
        self.assertNotIn(DUMMY_KEY, repr(client))
        self.assertNotIn(DUMMY_SECRET, repr(client))
        self.assertEqual(provider.calls, [])
        self.assertEqual(transport.calls, [])

    def test_one_fixed_get_and_response_closed(self):
        provider = FakeSecretProvider()
        response = FakeResponse(payload={"fixture": "ok"})
        transport = FakeTransport(response)
        client = DemoAccountSummaryClient(provider, transport)
        self.assertEqual(client.fetch_account_summary(), {"fixture": "ok"})
        self.assertEqual(len(transport.calls), 1)
        url, kwargs = transport.calls[0]
        self.assertEqual(url, ACCOUNT_SUMMARY_URL)
        self.assertEqual(kwargs["timeout"], REQUEST_TIMEOUT_SECONDS)
        self.assertIs(kwargs["verify_tls"], True)
        self.assertIs(kwargs["allow_redirects"], False)
        self.assertTrue(response.closed)
        token = base64.b64encode(f"{DUMMY_KEY}:{DUMMY_SECRET}".encode()).decode()
        self.assertEqual(kwargs["headers"]["Authorization"], "Basic " + token)

    def test_non_200_redirect_auth_throttle_and_server_responses_fail_closed(self):
        for status in (201, 301, 302, 307, 401, 403, 429, 500):
            with self.subTest(status=status):
                client = DemoAccountSummaryClient(
                    FakeSecretProvider(), FakeTransport(FakeResponse(status=status))
                )
                with self.assertRaises(DemoConnectorError):
                    client.fetch_account_summary()

    def test_invalid_payload_and_transport_errors_fail_closed(self):
        for response in (
            FakeResponse(payload=[]), FakeResponse(payload="not-object"),
            FakeResponse(json_error=True),
        ):
            with self.subTest(response=type(response).__name__):
                with self.assertRaises(DemoConnectorError):
                    DemoAccountSummaryClient(
                        FakeSecretProvider(), FakeTransport(response)
                    ).fetch_account_summary()
        with self.assertRaises(DemoConnectorError):
            DemoAccountSummaryClient(
                FakeSecretProvider(), FakeTransport(error=True)
            ).fetch_account_summary()

    def test_no_retries_after_ambiguous_failure(self):
        transport = FakeTransport(error=True)
        with self.assertRaises(DemoConnectorError):
            DemoAccountSummaryClient(FakeSecretProvider(), transport).fetch_account_summary()
        self.assertEqual(len(transport.calls), 1)

    def test_environment_provider_reads_only_named_secrets(self):
        with patch.dict(os.environ, {
            "TRADING212_DEMO_API_KEY": DUMMY_KEY,
            "TRADING212_DEMO_API_SECRET": DUMMY_SECRET,
        }):
            provider = EnvironmentSecretProvider()
            self.assertEqual(provider.get_secret("TRADING212_DEMO_API_KEY"), DUMMY_KEY)
            self.assertEqual(provider.get_secret("TRADING212_DEMO_API_SECRET"), DUMMY_SECRET)
            with self.assertRaises(Exception):
                provider.get_secret("TRADING212_LIVE_API_KEY")
            self.assertNotIn(DUMMY_KEY, repr(provider))
            self.assertNotIn(DUMMY_SECRET, repr(provider))

    def test_missing_environment_secrets_fail_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(DemoConnectorError):
                DemoAccountSummaryClient(
                    EnvironmentSecretProvider(), FakeTransport()
                ).fetch_account_summary()

    def test_real_transport_disables_ambient_proxy_and_pins_url(self):
        import requests
        fake_session = FakeSession()
        with patch.object(requests, "Session", return_value=fake_session):
            transport = RequestsDemoTransport()
        self.assertIs(fake_session.trust_env, False)
        response = transport.get(
            ACCOUNT_SUMMARY_URL,
            headers={"Authorization": "Basic dummy", "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT_SECONDS,
            verify_tls=True,
            allow_redirects=False,
        )
        self.assertIs(response, fake_session.response)
        self.assertEqual(len(fake_session.calls), 1)
        url, kwargs = fake_session.calls[0]
        self.assertEqual(url, ACCOUNT_SUMMARY_URL)
        self.assertIs(kwargs["verify"], True)
        self.assertIs(kwargs["allow_redirects"], False)
        self.assertEqual(kwargs["timeout"], REQUEST_TIMEOUT_SECONDS)
        self.assertNotIn("proxies", kwargs)
        for bad_url in (
            "https://live.trading212.com/api/v0/equity/account/summary",
            "http://demo.trading212.com/api/v0/equity/account/summary",
            "https://demo.trading212.com.attacker.test/api/v0/equity/account/summary",
            ACCOUNT_SUMMARY_URL + "?redirect=1",
        ):
            with self.subTest(url=bad_url), self.assertRaises(Exception):
                transport.get(
                    bad_url, headers={"Authorization": "Basic dummy", "Accept": "application/json"},
                    timeout=REQUEST_TIMEOUT_SECONDS, verify_tls=True, allow_redirects=False,
                )
        transport.close()
        self.assertTrue(fake_session.closed)


if __name__ == "__main__":
    unittest.main()
