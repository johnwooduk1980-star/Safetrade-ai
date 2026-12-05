"""Authenticated, revision-checked SAFETRADE paper-state API.

No broker or order APIs. API token is supplied as Lambda environment secret.
"""
import base64
import hashlib
import hmac
import json
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr

TABLE_NAME = os.environ["STATE_TABLE"]
TOKEN_SHA256 = os.environ["APP_TOKEN_SHA256"]
TABLE = boto3.resource("dynamodb").Table(TABLE_NAME)


def _json_value(value):
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    return value


def _response(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json",
            "cache-control": "no-store"}, "body": json.dumps(body, allow_nan=False)}


def _authorized(event):
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied = headers.get("authorization", "")
    if not supplied.startswith("Bearer "):
        return False
    token = supplied[7:].encode()
    digest = hashlib.sha256(token).hexdigest()
    return hmac.compare_digest(digest, TOKEN_SHA256)


def handler(event, context):
    if not _authorized(event):
        return _response(401, {"error": "unauthorized"})
    method = (event.get("requestContext", {}).get("http", {}).get("method")
              or event.get("httpMethod", "GET")).upper()
    if method == "GET":
        result = TABLE.get_item(Key={"account_id": "paper"}, ConsistentRead=True)
        item = result.get("Item")
        if not item:
            return _response(200, {"revision": 0, "state": {}})
        return _response(200, {"revision": int(item["revision"]),
                               "state": _json_value(item["state"])})
    if method != "PUT":
        return _response(405, {"error": "method_not_allowed"})
    try:
        body = json.loads(event.get("body") or "{}")
        state = body["state"]
        expected = body["expected_revision"]
        if not isinstance(state, dict) or isinstance(expected, bool) or not isinstance(expected, int) or expected < 0:
            raise ValueError("invalid state or expected_revision")
        # Reject NaN/Infinity before DynamoDB conversion.
        encoded = json.dumps(state, allow_nan=False)
        state = json.loads(encoded, parse_float=Decimal)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return _response(400, {"error": "invalid_request"})
    next_revision = expected + 1
    try:
        if expected == 0:
            TABLE.put_item(Item={"account_id": "paper", "revision": next_revision,
                                 "state": state},
                           ConditionExpression=Attr("account_id").not_exists())
        else:
            TABLE.update_item(
                Key={"account_id": "paper"},
                UpdateExpression="SET #r = :next, #s = :state",
                ConditionExpression="#r = :expected",
                ExpressionAttributeNames={"#r": "revision", "#s": "state"},
                ExpressionAttributeValues={":next": next_revision,
                                           ":expected": expected, ":state": state},
            )
    except Exception as exc:
        if exc.__class__.__name__ == "ConditionalCheckFailedException":
            return _response(409, {"error": "revision_conflict", "reload_required": True})
        raise
    return _response(200, {"revision": next_revision})


def lambda_handler(event, context):
    return handler(event, context)
