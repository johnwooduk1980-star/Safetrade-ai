"""Offline security and concurrency tests for the Community Cloud state API."""
import hashlib
import importlib
import json
import os
import sys
import types
import unittest
from unittest.mock import patch


class FakeTable:
    def __init__(self):
        self.item = None
        self.last_put = None

    def get_item(self, **kwargs):
        self.read_options = kwargs
        return {"Item": self.item} if self.item else {}

    def put_item(self, **kwargs):
        if self.item is not None:
            raise ConditionalCheckFailedException()
        self.last_put = kwargs
        self.item = kwargs["Item"]

    def update_item(self, **kwargs):
        expected = kwargs["ExpressionAttributeValues"][":expected"]
        if not self.item or self.item["revision"] != expected:
            raise ConditionalCheckFailedException()
        values = kwargs["ExpressionAttributeValues"]
        self.item = {"account_id": "paper", "revision": values[":next"],
                     "state": values[":state"]}


class ConditionalCheckFailedException(Exception):
    pass


class StateApiTests(unittest.TestCase):
    def setUp(self):
        self.table = FakeTable()
        boto3 = types.ModuleType("boto3")
        boto3.resource = lambda *_args, **_kwargs: types.SimpleNamespace(
            Table=lambda _name: self.table
        )
        conditions = types.ModuleType("boto3.dynamodb.conditions")
        conditions.Attr = lambda *_args: None
        dynamodb = types.ModuleType("boto3.dynamodb")
        dynamodb.conditions = conditions
        boto3.dynamodb = dynamodb
        self.modules = {
            "boto3": boto3,
            "boto3.dynamodb": dynamodb,
            "boto3.dynamodb.conditions": conditions,
        }
        self.env = patch.dict(os.environ, {
            "STATE_TABLE": "paper-state-test",
            "APP_TOKEN_SHA256": hashlib.sha256(b"test-token").hexdigest(),
        })
        self.env.start()
        self.module_patch = patch.dict(sys.modules, self.modules)
        self.module_patch.start()
        self.sys_path_patch = patch.object(
            sys, "path", [os.path.abspath("."), *sys.path]
        )
        self.sys_path_patch.start()
        self.api = importlib.import_module(
            "infra.aws.community-cloud-state-api.app"
        ) if False else self._load_by_path()

    def _load_by_path(self):
        import importlib.util
        path = os.path.join(
            os.path.dirname(__file__), "..", "infra", "aws",
            "community-cloud-state-api", "app.py"
        )
        spec = importlib.util.spec_from_file_location("community_state_api_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def tearDown(self):
        self.sys_path_patch.stop()
        self.module_patch.stop()
        self.env.stop()

    def event(self, method="GET", body=None, token="test-token"):
        return {
            "headers": {"Authorization": f"Bearer {token}"},
            "requestContext": {"http": {"method": method}},
            "body": json.dumps(body) if body is not None else None,
        }

    def payload(self):
        return {
            "expected_revision": 0,
            "state": {
                "starting_cash": 50.0, "cash": 50.0,
                "positions": {}, "trades": [], "watchlist": ["VUSA.L"],
            },
        }

    def test_unauthenticated_request_is_rejected_before_storage(self):
        response = self.api.handler(self.event(token="wrong"), None)
        self.assertEqual(response["statusCode"], 401)
        self.assertIsNone(self.table.item)

    def test_get_uses_consistent_read_and_returns_empty_revision_zero(self):
        response = self.api.handler(self.event(), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(json.loads(response["body"]), {"revision": 0, "state": {}})
        self.assertTrue(self.table.read_options["ConsistentRead"])

    def test_initial_import_is_conditional_and_preserves_fifty_pounds(self):
        response = self.api.handler(self.event("PUT", self.payload()), None)
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(self.table.item["revision"], 1)
        self.assertEqual(float(self.table.item["state"]["cash"]), 50.0)
        self.assertEqual(self.table.item["state"]["positions"], {})
        self.assertEqual(self.table.item["state"]["trades"], [])
        self.assertIn("ConditionExpression", self.table.last_put)

    def test_second_initial_import_cannot_overwrite_existing_account(self):
        self.api.handler(self.event("PUT", self.payload()), None)
        response = self.api.handler(self.event("PUT", self.payload()), None)
        self.assertEqual(response["statusCode"], 409)
        self.assertEqual(self.table.item["revision"], 1)

    def test_stale_revision_is_rejected(self):
        self.api.handler(self.event("PUT", self.payload()), None)
        payload = self.payload()
        payload["expected_revision"] = 0
        response = self.api.handler(self.event("PUT", payload), None)
        self.assertEqual(response["statusCode"], 409)

    def test_malformed_account_state_is_rejected(self):
        for key, value in [
            ("cash", -1), ("cash", float("nan")),
            ("positions", []), ("trades", {}),
        ]:
            payload = self.payload()
            payload["state"][key] = value
            response = self.api.handler(self.event("PUT", payload), None)
            self.assertEqual(response["statusCode"], 400)
        self.assertIsNone(self.table.item)

    def test_oversized_body_is_rejected(self):
        event = self.event("PUT", self.payload())
        event["body"] = " " * (self.api.MAX_BODY_BYTES + 1)
        response = self.api.handler(event, None)
        self.assertEqual(response["statusCode"], 400)
        self.assertIsNone(self.table.item)

    def test_unknown_http_method_is_rejected(self):
        response = self.api.handler(self.event("DELETE"), None)
        self.assertEqual(response["statusCode"], 405)


if __name__ == "__main__":
    unittest.main()
