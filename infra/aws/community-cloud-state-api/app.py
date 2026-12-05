"""Authenticated, revision-checked SAFETRADE paper-state API.

No broker or order APIs. API token is supplied as a SHA-256 digest in Lambda
configuration; the plaintext token belongs only in Streamlit secrets.
"""
import base64
import hashlib
import hmac
import json
import os
from decimal import Decimal

import boto3

MAX_BODY_BYTES = 256 * 1024
TABLE_NAME = os.environ["STATE_TABLE"]
TOKEN_SHA256 = os.environ["APP_TOKEN_SHA256"].lower()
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
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, allow_nan=False),
    }


def _authorized(event):
    headers = {str(k).lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied = headers.get("authorization", "")
    if not isinstance(supplied, str) or not supplied.startswith("Bearer "):
        return False
    token = supplied[7:].encode("utf-8")
    if not token:
        return False
    digest = hashlib.sha256(token).hexdigest()
    return hmac.compare_digest(digest, TOKEN_SHA256)


def _decode_body(event):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw, validate=True)
    elif isinstance(raw, str):
        raw = raw.encode("utf-8")
    if not isinstance(raw, bytes) or len(raw) > MAX_BODY_BYTES:
        raise ValueError("request body too large")
    return json.loads(raw.decode("utf-8"))


def _validate_state(state):
    """Reject malformed account snapshots before any DynamoDB mutation."""
    if not isinstance(state, dict):
        raise ValueError("state must be an object")
    for key in ("starting_cash", "cash"):
        value = state.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be numeric")
        if value < 0 or not (float("-inf") < float(value) < float("inf")):
            raise ValueError(f"{key} must be finite and non-negative")
    if not isinstance(state.get("positions"), dict):
        raise ValueError("positions must be an object")
    if not isinstance(state.get("trades"), list):
        raise ValueError("trades must be an array")
    if "watchlist" in state and (
        not isinstance(state["watchlist"], list)
        or any(not isinstance(item, str) or not item.strip() for item in state["watchlist"])
    ):
        raise ValueError("watchlist must contain non-empty ticker strings")
    # Validate all nested values are JSON-safe and reject NaN/Infinity.
    json.dumps(state, allow_nan=False, separators=(",", ":"))


def handler(event, context):
    if not _authorized(event):
        return _response(401, {"error": "unauthorized"})
    method = (
        event.get("requestContext", {}).get("http", {}).get("method")
        or event.get("httpMethod", "GET")
    ).upper()
    if method == "GET":
        result = TABLE.get_item(Key={"account_id": "paper"}, ConsistentRead=True)
        item = result.get("Item")
        if not item:
            return _response(200, {"revision": 0, "state": {}})
        return _response(
            200,
            {"revision": int(item["revision"]), "state": _json_value(item["state"])},
        )
    if method != "PUT":
        return _response(405, {"error": "method_not_allowed"})
    try:
        body = _decode_body(event)
        if not isinstance(body, dict):
            raise ValueError("body must be an object")
        state = body["state"]
        expected = body["expected_revision"]
        if (
            isinstance(expected, bool)
            or not isinstance(expected, int)
            or expected < 0
        ):
            raise ValueError("invalid expected_revision")
        _validate_state(state)
        # Decimal avoids binary-float conversion errors in DynamoDB.
        state = json.loads(
            json.dumps(state, allow_nan=False), parse_float=Decimal
        )
    except (KeyError, TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return _response(400, {"error": "invalid_request"})
    next_revision = expected + 1
    try:
        if expected == 0:
            TABLE.put_item(
                Item={"account_id": "paper", "revision": next_revision, "state": state},
                ConditionExpression="attribute_not_exists(account_id)",
            )
        else:
            TABLE.update_item(
                Key={"account_id": "paper"},
                UpdateExpression="SET #r = :next, #s = :state",
                ConditionExpression="#r = :expected",
                ExpressionAttributeNames={"#r": "revision", "#s": "state"},
                ExpressionAttributeValues={
                    ":next": next_revision,
                    ":expected": expected,
                    ":state": state,
                },
            )
    except Exception as exc:
        if exc.__class__.__name__ == "ConditionalCheckFailedException":
            return _response(409, {"error": "revision_conflict", "reload_required": True})
        raise
    return _response(200, {"revision": next_revision})


def lambda_handler(event, context):
    return handler(event, context)
