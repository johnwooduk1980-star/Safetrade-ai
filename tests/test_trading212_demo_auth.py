import base64
import unittest

from research.trading212_demo_auth import (
    DEMO_ORIGIN, ALLOWED_READ_PATHS, DemoAuthError, DemoCredentials,
    validate_demo_origin, validate_read_request, load_demo_credentials,
    basic_auth_header,
)


class FakePrivateSecretStore:
    def __init__(self, values=None, fail=False):
        self.values = values if values is not None else {
            "TRADING212_DEMO_API_KEY": "fake-demo-key-123",
            "TRADING212_DEMO_API_SECRET": "fake-demo-secret-value-123456",
        }
        self.fail = fail
        self.requested = []

    def get_secret(self, name):
        self.requested.append(name)
        if self.fail:
            raise RuntimeError("sensitive provider failure")
        return self.values.get(name)


class DemoBoundaryTests(unittest.TestCase):
    def test_literal_demo_origin_only(self):
        self.assertEqual(validate_demo_origin(), DEMO_ORIGIN)
        for origin in (
            "https://live.trading212.com",
            "http://demo.trading212.com",
            "https://demo.trading212.com.attacker.example",
            "https://attacker.example/demo.trading212.com",
            "https://demo.trading212.com:444",
            "https://user:pass@demo.trading212.com",
            "https://demo.trading212.com/api/v0",
            "https://demo.trading212.com?host=live",
            "https://demo.trading212.com#fragment",
        ):
            with self.subTest(origin=origin), self.assertRaises(DemoAuthError):
                validate_demo_origin(origin)

    def test_only_allowlisted_get_endpoints(self):
        for path in ALLOWED_READ_PATHS:
            self.assertEqual(validate_read_request("GET", path), path)
        for method, path in (
            ("POST", "/api/v0/equity/orders"),
            ("DELETE", "/api/v0/equity/orders/1"),
            ("PUT", "/api/v0/equity/account/summary"),
            ("GET", "/api/v0/equity/orders"),
            ("GET", "https://live.trading212.com/api/v0/equity/account/summary"),
            ("GET", "/api/v0/equity/account/summary?x=1"),
        ):
            with self.subTest(method=method, path=path), self.assertRaises(DemoAuthError):
                validate_read_request(method, path)

    def test_secret_store_is_the_only_credential_source(self):
        store = FakePrivateSecretStore()
        creds = load_demo_credentials(store)
        self.assertEqual(store.requested, [
            "TRADING212_DEMO_API_KEY", "TRADING212_DEMO_API_SECRET"
        ])
        self.assertNotIn("fake-demo-key-123", repr(creds))
        self.assertNotIn("fake-demo-secret-value-123456", str(creds))

    def test_missing_malformed_and_store_failure_fail_closed(self):
        for values in (
            {},
            {"TRADING212_DEMO_API_KEY": "", "TRADING212_DEMO_API_SECRET": "x"*24},
            {"TRADING212_DEMO_API_KEY": "short", "TRADING212_DEMO_API_SECRET": "x"*24},
            {"TRADING212_DEMO_API_KEY": "fake-key-123", "TRADING212_DEMO_API_SECRET": "short"},
            {"TRADING212_DEMO_API_KEY": "fake key 123", "TRADING212_DEMO_API_SECRET": "x"*24},
        ):
            with self.subTest(values=list(values)), self.assertRaises(DemoAuthError) as caught:
                load_demo_credentials(FakePrivateSecretStore(values))
            self.assertNotIn("fake", str(caught.exception))
        with self.assertRaisesRegex(DemoAuthError, "unavailable"):
            load_demo_credentials(FakePrivateSecretStore(fail=True))

    def test_basic_header_is_correct_but_never_represented_by_credentials(self):
        creds = DemoCredentials("fake-demo-key-123", "fake-demo-secret-value-123456")
        header = basic_auth_header(creds)
        expected = base64.b64encode(
            b"fake-demo-key-123:fake-demo-secret-value-123456"
        ).decode("ascii")
        self.assertEqual(header.value, "Basic " + expected)
        self.assertNotIn("fake-demo-key-123", repr(creds))
        self.assertNotIn("fake-demo-secret-value-123456", repr(creds))
        self.assertNotIn(expected, repr(header))
        self.assertNotIn(expected, str(header))


if __name__ == "__main__":
    unittest.main()
