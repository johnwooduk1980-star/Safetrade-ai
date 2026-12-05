"""Offline tests for the opt-in Community Cloud HTTPS state adapter."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from research.community_cloud_state_store import (
    CommunityCloudStateStore, RemoteStateError
)
from research.revisioned_json_store import ConcurrentStateUpdate


class FakeResponse:
    status = 200
    def __init__(self, body):
        self.body = json.dumps(body).encode()
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def read(self, _limit=-1):
        return self.body


class RemoteStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = CommunityCloudStateStore(
            "https://example.execute-api.eu-north-1.amazonaws.com/state",
            "x" * 40,
        )

    def test_requires_https_and_high_entropy_token_length(self):
        with self.assertRaises(ValueError):
            CommunityCloudStateStore("http://example.test", "x" * 40)
        with self.assertRaises(ValueError):
            CommunityCloudStateStore("https://example.test", "short")

    @patch("research.community_cloud_state_store.urlopen")
    def test_read_returns_state_and_revision_and_uses_consistent_api_endpoint(self, open_url):
        open_url.return_value = FakeResponse({
            "revision": 3, "state": {"cash": 50.0, "positions": {}, "trades": []}
        })
        state, revision = self.store.read()
        self.assertEqual(revision, 3)
        self.assertEqual(state["cash"], 50.0)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, self.store.api_url)
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + "x" * 40)

    @patch("research.community_cloud_state_store.urlopen")
    def test_compare_and_swap_sends_expected_revision_and_state(self, open_url):
        open_url.return_value = FakeResponse({"revision": 4})
        state = {"cash": 50.0, "positions": {}, "trades": []}
        self.assertEqual(self.store.compare_and_swap(3, state), 4)
        request = open_url.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload, {"expected_revision": 3, "state": state})
        self.assertEqual(request.get_method(), "PUT")

    @patch("research.community_cloud_state_store.urlopen")
    def test_conflict_is_not_retried_or_merged(self, open_url):
        open_url.side_effect = HTTPError(
            self.store.api_url, 409, "conflict", {}, io.BytesIO(b"{}")
        )
        with self.assertRaises(ConcurrentStateUpdate):
            self.store.compare_and_swap(0, {"cash": 50.0, "positions": {}, "trades": []})
        self.assertEqual(open_url.call_count, 1)

    @patch("research.community_cloud_state_store.urlopen")
    def test_auth_failure_fails_closed(self, open_url):
        open_url.side_effect = HTTPError(
            self.store.api_url, 401, "unauthorized", {}, io.BytesIO(b"{}")
        )
        with self.assertRaisesRegex(RemoteStateError, "authentication failed"):
            self.store.read()

    @patch("research.community_cloud_state_store.urlopen")
    def test_network_failure_does_not_claim_save(self, open_url):
        from urllib.error import URLError
        open_url.side_effect = URLError("offline")
        with self.assertRaisesRegex(RemoteStateError, "not assumed saved"):
            self.store.read()

    @patch("research.community_cloud_state_store.urlopen")
    def test_non_finite_state_is_rejected_before_network_call(self, open_url):
        with self.assertRaises(ValueError):
            self.store.compare_and_swap(0, {"cash": float("nan")})
        open_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
