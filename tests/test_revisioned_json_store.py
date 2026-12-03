"""Tests for the isolated revisioned JSON store; never touch paper_state.json."""
import multiprocessing
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


def _race_writer(path, revision, cash, barrier, results):
    store = RevisionedJsonStore(path)
    barrier.wait(timeout=10)
    try:
        store.compare_and_swap(revision, {"cash": cash})
        results.put("saved")
    except ConcurrentStateUpdate:
        results.put("conflict")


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

    def test_two_processes_racing_same_revision_have_one_winner(self):
        initial_revision = self.store.compare_and_swap(None, {"cash": 50.0})
        context = multiprocessing.get_context("spawn")
        barrier = context.Barrier(2)
        results = context.Queue()
        processes = [
            context.Process(
                target=_race_writer,
                args=(str(self.path), initial_revision, cash, barrier, results),
            )
            for cash in (45.0, 42.0)
        ]
        for process in processes:
            process.start()
        for process in processes:
            process.join(15)
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join()
                self.fail("Concurrent writer process did not finish")
            self.assertEqual(process.exitcode, 0)
        outcomes = sorted(results.get(timeout=3) for _ in processes)
        self.assertEqual(outcomes, ["conflict", "saved"])
        final_state, _ = self.store.read()
        self.assertIn(final_state["cash"], (45.0, 42.0))

    def test_monotonic_revision_rejects_aba_state_reversion(self):
        original = {"cash": 50.0}
        first_revision = self.store.compare_and_swap(None, original)
        intermediate_revision = self.store.compare_and_swap(first_revision, {"cash": 45.0})
        final_revision = self.store.compare_and_swap(intermediate_revision, original)
        self.assertGreater(final_revision, first_revision)
        with self.assertRaises(ConcurrentStateUpdate):
            self.store.compare_and_swap(first_revision, {"cash": 42.0})
        final_state, current_revision = self.store.read()
        self.assertEqual(final_state, original)
        self.assertEqual(current_revision, final_revision)

    def test_legacy_plain_json_is_read_and_migrated_on_first_save(self):
        legacy = {"cash": 50.0, "positions": {}, "trades": []}
        self.path.write_text(__import__("json").dumps(legacy), encoding="utf-8")
        state, revision = self.store.read()
        self.assertEqual(state, legacy)
        self.assertTrue(str(revision).startswith("legacy:"))
        state["cash"] = 49.0
        next_revision = self.store.compare_and_swap(revision, state)
        self.assertEqual(next_revision, 1)
        migrated, stored_revision = self.store.read()
        self.assertEqual(migrated, state)
        self.assertEqual(stored_revision, 1)
        self.assertIn("_store_revision", self.path.read_text(encoding="utf-8"))

    def test_legacy_state_changed_before_migration_rejects_stale_save(self):
        legacy = {"cash": 50.0}
        self.path.write_text(__import__("json").dumps(legacy), encoding="utf-8")
        stale_state, stale_revision = self.store.read()
        self.path.write_text(__import__("json").dumps({"cash": 48.0}), encoding="utf-8")
        with self.assertRaises(ConcurrentStateUpdate):
            self.store.compare_and_swap(stale_revision, stale_state)

    def test_replace_failure_preserves_committed_state_and_cleans_temp(self):
        import json

        first_revision = self.store.compare_and_swap(None, {"cash": 50.0})
        committed = self.path.read_bytes()
        with patch(
            "research.revisioned_json_store.os.replace",
            side_effect=OSError("synthetic replace failure"),
        ):
            with self.assertRaisesRegex(OSError, "synthetic replace failure"):
                self.store.compare_and_swap(first_revision, {"cash": 45.0})

        self.assertEqual(self.path.read_bytes(), committed)
        self.assertEqual(self.store.read(), ({"cash": 50.0}, first_revision))
        self.assertEqual(
            sorted(item.name for item in self.path.parent.iterdir()),
            ["sandbox-state.json", "sandbox-state.json.lock"],
        )
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["_store_state"]["cash"], 50.0)

    def test_malformed_revision_envelope_is_rejected(self):
        self.path.write_text('{"_store_revision": true, "_store_state": {}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()

    def test_corrupt_non_object_json_is_rejected(self):
        self.path.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()


if __name__ == "__main__":
    unittest.main()
