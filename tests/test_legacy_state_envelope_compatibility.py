"""Compatibility tests for legacy bot state loading of revisioned envelopes."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bot
from research.revisioned_json_store import ConcurrentStateUpdate, RevisionedJsonStore


class LegacyStateEnvelopeCompatibilityTests(unittest.TestCase):
    def test_load_state_unwraps_revisioned_dashboard_account(self):
        account = {
            "starting_cash": 50.0,
            "cash": 43.25,
            "positions": {"MSFT": {"quantity": 0.1}},
            "trades": [],
            "watchlist": ["MSFT"],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper_state.json"
            path.write_text(json.dumps({
                "_store_revision": 7,
                "_store_state": account,
            }), encoding="utf-8")
            with patch.object(bot, "STATE_FILE", path):
                loaded = bot.load_state()
        self.assertEqual(loaded["cash"], 43.25)
        self.assertEqual(loaded["positions"], account["positions"])
        self.assertEqual(loaded["watchlist"], ["MSFT"])
        self.assertNotIn("_store_revision", loaded)
        self.assertNotIn("_store_state", loaded)

    def test_load_state_rejects_malformed_revisioned_envelope(self):
        malformed = [
            {"_store_revision": True, "_store_state": {"cash": 10}},
            {"_store_revision": 0, "_store_state": {"cash": 10}},
            {"_store_revision": 1, "_store_state": []},
            {"_store_revision": 1},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper_state.json"
            for document in malformed:
                with self.subTest(document=document):
                    path.write_text(json.dumps(document), encoding="utf-8")
                    with patch.object(bot, "STATE_FILE", path):
                        with self.assertRaisesRegex(ValueError, "revision envelope"):
                            bot.load_state()

    def test_legacy_save_refuses_to_overwrite_revisioned_envelope(self):
        envelope = {
            "_store_revision": 9,
            "_store_state": {"cash": 31.0, "positions": {}, "trades": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper_state.json"
            original = json.dumps(envelope, sort_keys=True).encode("utf-8")
            path.write_bytes(original)
            with patch.object(bot, "STATE_FILE", path):
                with self.assertRaisesRegex(RuntimeError, "revisioned paper account"):
                    bot.save_state({"cash": 1.0})
            self.assertEqual(path.read_bytes(), original)

    def test_legacy_writer_and_revisioned_writer_cannot_clobber_each_other(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper_state.json"
            path.write_text('{"cash": 50.0}', encoding="utf-8")
            store = RevisionedJsonStore(path)
            _, legacy_revision = store.read()

            # If the old writer wins first, the revisioned writer must see a
            # changed legacy hash and reject its stale compare-and-swap.
            with patch.object(bot, "STATE_FILE", path):
                bot.save_state({"cash": 49.0})
            with self.assertRaises(ConcurrentStateUpdate):
                store.compare_and_swap(legacy_revision, {"cash": 48.0})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["cash"], 49.0)

            # If the revisioned writer wins first, the old writer must refuse
            # to strip the envelope or replace the newer account state.
            _, current_revision = store.read()
            store.compare_and_swap(current_revision, {"cash": 47.0})
            committed = path.read_bytes()
            with patch.object(bot, "STATE_FILE", path):
                with self.assertRaisesRegex(RuntimeError, "revisioned paper account"):
                    bot.save_state({"cash": 1.0})
            self.assertEqual(path.read_bytes(), committed)
            self.assertEqual(store.read()[0]["cash"], 47.0)

    def test_load_state_keeps_legacy_plain_json_compatibility(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "paper_state.json"
            path.write_text('{"cash": 37.5}', encoding="utf-8")
            with patch.object(bot, "STATE_FILE", path):
                loaded = bot.load_state()
        self.assertEqual(loaded["cash"], 37.5)
        self.assertEqual(loaded["positions"], {})
        self.assertIn("watchlist", loaded)


if __name__ == "__main__":
    unittest.main()
