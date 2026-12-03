"""Tests for the isolated revisioned JSON store; never touch paper_state.json."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.revisioned_json_store import (  # noqa: E402
    ConcurrentStateUpdate,
    RevisionedJsonStore,
)


class RevisionedJsonStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "sandbox-state.json"
        self.store = RevisionedJsonStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_two_stale_sessions_cannot_silently_overwrite(self):
        first_state, first_revision = self.store.read()
        second_state, second_revision = self.store.read()
        first_state["cash"] = 45.0
        second_state["cash"] = 42.0

        self.store.compare_and_swap(first_revision, first_state)

        with self.assertRaises(ConcurrentStateUpdate):
            self.store.compare_and_swap(second_revision, second_state)

        final_state, _ = self.store.read()
        self.assertEqual(final_state["cash"], 45.0)

    def test_sequential_updates_succeed_with_refreshed_revision(self):
        state, revision = self.store.read()
        state["cash"] = 48.0
        revision = self.store.compare_and_swap(revision, state)
        state["cash"] = 47.0
        self.store.compare_and_swap(revision, state)

        final_state, _ = self.store.read()
        self.assertEqual(final_state["cash"], 47.0)

    def test_missing_file_has_stable_empty_revision(self):
        state, revision = self.store.read()
        self.assertEqual(state, {})
        self.assertIsNone(revision)
        new_revision = self.store.compare_and_swap(revision, {"cash": 50.0})
        self.assertTrue(new_revision)

    def test_invalid_state_does_not_replace_existing_file(self):
        state, revision = self.store.read()
        self.store.compare_and_swap(revision, {"cash": 50.0})
        original = self.path.read_bytes()
        _, revision = self.store.read()

        with self.assertRaises(ValueError):
            self.store.compare_and_swap(revision, {"cash": float("nan")})

        self.assertEqual(self.path.read_bytes(), original)

    def test_stale_revision_after_external_change_is_rejected(self):
        state, revision = self.store.read()
        self.store.compare_and_swap(revision, {"cash": 49.0})
        state["cash"] = 48.0
        with self.assertRaises(ConcurrentStateUpdate):
            self.store.compare_and_swap(revision, state)

    def test_corrupt_non_object_json_is_rejected(self):
        self.path.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()


if __name__ == "__main__":
    unittest.main()
