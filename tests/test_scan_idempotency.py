"""Tests for durable daily-candle scan idempotency helpers."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.scan_idempotency import (
    candle_session_key,
    has_processed_candle,
    mark_candle_processed,
)


class ScanIdempotencyTests(unittest.TestCase):
    def test_key_is_normalised_by_ticker_and_date(self):
        self.assertEqual(
            candle_session_key(" vusa.l ", date(2026, 12, 3)),
            "VUSA.L|2026-12-03",
        )

    def test_same_candle_is_not_processed_twice_after_state_recovery(self):
        state = {"processed_candles": {}}
        self.assertFalse(has_processed_candle(state, "MSFT", "2026-12-03"))
        mark_candle_processed(state, "MSFT", "2026-12-03")
        recovered_state = {"processed_candles": dict(state["processed_candles"])}
        self.assertTrue(has_processed_candle(recovered_state, "msft", date(2026, 12, 3)))

    def test_different_sessions_and_tickers_remain_independent(self):
        state = {"processed_candles": {}}
        mark_candle_processed(state, "MSFT", "2026-12-03")
        self.assertFalse(has_processed_candle(state, "MSFT", "2026-12-04"))
        self.assertFalse(has_processed_candle(state, "AAPL", "2026-12-03"))

    def test_malformed_ledger_fails_closed(self):
        state = {"processed_candles": []}
        with self.assertRaises(ValueError):
            has_processed_candle(state, "MSFT", "2026-12-03")
        with self.assertRaises(ValueError):
            mark_candle_processed(state, "MSFT", "2026-12-03")

    def test_invalid_inputs_rejected(self):
        for ticker, session in (("", "2026-12-03"), ("MSFT", "not-a-date")):
            with self.subTest(ticker=ticker, session=session):
                with self.assertRaises(ValueError):
                    candle_session_key(ticker, session)


    def test_false_or_non_boolean_processed_marker_is_corrupt_and_fails_closed(self):
        for marker in (False, None, 1, "true"):
            with self.subTest(marker=marker):
                state = {"processed_candles": {"MSFT|2026-12-03": marker}}
                with self.assertRaises(ValueError):
                    has_processed_candle(state, "MSFT", "2026-12-03")
                before = dict(state["processed_candles"])
                with self.assertRaises(ValueError):
                    mark_candle_processed(state, "AAPL", "2026-12-03")
                self.assertEqual(state["processed_candles"], before)


    def test_datetime_and_non_string_tickers_are_rejected_as_ambiguous_keys(self):
        from datetime import datetime
        for ticker, session in (
            (None, "2026-12-03"),
            (True, "2026-12-03"),
            (123, "2026-12-03"),
            ("MSFT", datetime(2026, 12, 3, 15, 30)),
        ):
            with self.subTest(ticker=ticker, session=session):
                with self.assertRaises(ValueError):
                    candle_session_key(ticker, session)


if __name__ == "__main__":
    unittest.main()
