from __future__ import annotations
import unittest
from integrations.history_pagination import HistoryPaginationError, collect_historical_orders

class HistoricalOrderPaginationTests(unittest.TestCase):
    def test_collects_all_pages_and_only_then_marks_complete(self):
        calls = []
        pages = {
            None: {"items": [{"id": 10}, {"id": 9}], "nextPagePath": "/api/v0/equity/history/orders?limit=2&cursor=9"},
            9: {"items": [{"id": 8}], "nextPagePath": None},
        }
        def fetch_page(*, limit, cursor):
            calls.append((limit, cursor))
            return pages[cursor]
        result = collect_historical_orders(fetch_page, limit=2)
        self.assertTrue(result.complete)
        self.assertEqual(result.pages_fetched, 2)
        self.assertEqual([row["id"] for row in result.items], [10, 9, 8])
        self.assertEqual(calls, [(2, None), (2, 9)])

    def test_single_page_complete_when_next_path_is_null(self):
        result = collect_historical_orders(lambda **_: {"items": [{"id": 1}], "nextPagePath": None})
        self.assertTrue(result.complete)
        self.assertEqual(result.pages_fetched, 1)

    def test_page_limit_exhaustion_raises_instead_of_returning_partial_history(self):
        def fetch_page(*, limit, cursor):
            next_cursor = 1 if cursor is None else cursor + 1
            return {"items": [], "nextPagePath": f"/api/v0/equity/history/orders?limit={limit}&cursor={next_cursor}"}
        with self.assertRaises(HistoryPaginationError):
            collect_historical_orders(fetch_page, max_pages=2)

    def test_repeated_cursor_is_rejected(self):
        def fetch_page(*, limit, cursor):
            return {"items": [], "nextPagePath": "/api/v0/equity/history/orders?limit=50&cursor=7"}
        with self.assertRaises(HistoryPaginationError):
            collect_historical_orders(fetch_page)

    def test_external_or_unexpected_next_path_is_rejected(self):
        with self.assertRaises(HistoryPaginationError):
            collect_historical_orders(lambda **_: {"items": [], "nextPagePath": "https://live.trading212.com/api/v0/equity/history/orders?cursor=1"})

    def test_identical_duplicate_order_id_is_deduplicated(self):
        pages = {
            None: {"items": [{"id": 2}], "nextPagePath": "/api/v0/equity/history/orders?limit=50&cursor=2"},
            2: {"items": [{"id": 2}, {"id": 1}], "nextPagePath": None},
        }
        result = collect_historical_orders(lambda *, limit, cursor: pages[cursor])
        self.assertEqual([row["id"] for row in result.items], [2, 1])

    def test_conflicting_duplicate_order_id_is_rejected(self):
        pages = {
            None: {"items": [{"id": 2, "status": "PENDING"}], "nextPagePath": "/api/v0/equity/history/orders?limit=50&cursor=2"},
            2: {"items": [{"id": 2, "status": "FILLED"}], "nextPagePath": None},
        }
        with self.assertRaises(HistoryPaginationError):
            collect_historical_orders(lambda *, limit, cursor: pages[cursor])

if __name__ == "__main__":
    unittest.main()
