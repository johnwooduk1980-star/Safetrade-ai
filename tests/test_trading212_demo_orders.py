import json
import unittest
from unittest.mock import patch

import trading212_demo as api


class Trading212DemoOrderTests(unittest.TestCase):
    def test_limit_buy_requires_explicit_approval(self):
        with patch.object(api, "urlopen") as urlopen:
            with self.assertRaises(api.Trading212DemoError):
                api.place_demo_limit_buy(
                    "key", "secret", "VUSA_GB_EQ", 1, 100.0, approved=False
                )
            urlopen.assert_not_called()

    def test_stop_sell_requires_explicit_approval(self):
        with patch.object(api, "urlopen") as urlopen:
            with self.assertRaises(api.Trading212DemoError):
                api.place_demo_stop_sell(
                    "key", "secret", "VUSA_GB_EQ", 1, 95.0, approved=False
                )
            urlopen.assert_not_called()

    def test_limit_buy_posts_only_to_fixed_demo_limit_endpoint(self):
        response = type("Response", (), {
            "status": 200,
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps({"id": 123, "status": "NEW"}).encode(),
        })()
        with patch.object(api, "urlopen", return_value=response) as urlopen:
            result = api.place_demo_limit_buy(
                "key", "secret", "VUSA_GB_EQ", 2, 100.0, approved=True
            )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, api.DEMO_BASE_URL + "/equity/orders/limit")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), {
            "ticker": "VUSA_GB_EQ", "quantity": 2.0,
            "limitPrice": 100.0, "timeValidity": "DAY"
        })
        self.assertEqual(result["id"], 123)

    def test_stop_sell_uses_negative_quantity(self):
        response = type("Response", (), {
            "status": 200,
            "__enter__": lambda self: self,
            "__exit__": lambda self, *args: None,
            "read": lambda self: json.dumps({"id": 124, "status": "NEW"}).encode(),
        })()
        with patch.object(api, "urlopen", return_value=response) as urlopen:
            api.place_demo_stop_sell(
                "key", "secret", "VUSA_GB_EQ", 2, 95.0, approved=True
            )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, api.DEMO_BASE_URL + "/equity/orders/stop")
        self.assertEqual(json.loads(request.data)["quantity"], -2.0)

    def test_uncertain_timeout_is_not_retried(self):
        from urllib.error import URLError
        with patch.object(api, "urlopen", side_effect=URLError("timeout")) as urlopen:
            with self.assertRaises(api.Trading212DemoError):
                api.place_demo_limit_buy(
                    "key", "secret", "VUSA_GB_EQ", 1, 100.0, approved=True
                )
        self.assertEqual(urlopen.call_count, 1)


if __name__ == "__main__":
    unittest.main()
