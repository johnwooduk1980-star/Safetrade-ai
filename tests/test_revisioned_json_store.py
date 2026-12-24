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
    CommitOutcomeUnknown,
    ConcurrentStateUpdate,
    RevisionedJsonStore,
)


def _snapshot_reader(path, stop_event, results):
    store = RevisionedJsonStore(path)
    reads = 0
    try:
        while not stop_event.is_set():
            state, revision = store.read()
            if revision is not None:
                generation = state["generation"]
                if state["mirror"] != generation or state["payload"] != [generation] * 128:
                    results.put(("torn-snapshot", revision, generation))
                    return
                reads += 1
        results.put(("ok", reads))
    except BaseException as exc:
        results.put(("error", type(exc).__name__, str(exc)))


def _terminate_writer_at_replace(path, revision, state, reached_replace, after_replace):
    """Crash a spawned writer immediately before or after atomic replacement."""
    import os
    import research.revisioned_json_store as store_module

    real_replace = store_module.os.replace

    def controlled_replace(source, destination):
        if after_replace:
            real_replace(source, destination)
            os._exit(23)
        reached_replace.set()
        # Parent forcibly terminates this process while it holds the store lock.
        while True:
            reached_replace.wait(60)

    store_module.os.replace = controlled_replace
    RevisionedJsonStore(path).compare_and_swap(revision, state)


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

    def test_nested_store_path_creates_parent_and_commits_revision_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research" / "accounts" / "paper-state.json"
            store = RevisionedJsonStore(target)
            state, revision = store.read()
            self.assertEqual(state, {})
            self.assertIsNone(revision)
            committed = {"cash": 50.0, "positions": {}, "trades": []}
            self.assertEqual(store.compare_and_swap(revision, committed), 1)
            loaded, loaded_revision = store.read()
            self.assertEqual(loaded, committed)
            self.assertEqual(loaded_revision, 1)
            self.assertTrue(target.is_file())
            self.assertTrue(target.with_name(target.name + ".lock").is_file())
            self.assertEqual(list(target.parent.glob(f".{target.name}.*.tmp")), [])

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

    def test_concurrent_process_reader_never_observes_partial_snapshot(self):
        self.store.compare_and_swap(None, {
            "generation": 0, "mirror": 0, "payload": [0] * 128,
        })
        context = multiprocessing.get_context("spawn")
        stop_event = context.Event()
        results = context.Queue()
        reader = context.Process(
            target=_snapshot_reader, args=(str(self.path), stop_event, results)
        )
        reader.start()
        try:
            for generation in range(1, 81):
                _, revision = self.store.read()
                self.store.compare_and_swap(revision, {
                    "generation": generation,
                    "mirror": generation,
                    "payload": [generation] * 128,
                })
        finally:
            stop_event.set()
            reader.join(15)
            if reader.is_alive():
                reader.terminate()
                reader.join()
                self.fail("Concurrent snapshot reader did not finish")
        self.assertEqual(reader.exitcode, 0)
        outcome = results.get(timeout=5)
        self.assertEqual(outcome[0], "ok", outcome)
        final_state, final_revision = self.store.read()
        self.assertEqual(final_revision, 81)
        self.assertEqual(final_state["generation"], 80)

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

        # A failed replace must release the cross-process lock so a later
        # valid writer can recover without hanging or corrupting the revision.
        self.assertEqual(
            self.store.compare_and_swap(first_revision, {"cash": 49.0}), 2
        )
        self.assertEqual(self.store.read(), ({"cash": 49.0}, 2))

    def test_malformed_revision_envelope_is_rejected(self):
        self.path.write_text('{"_store_revision": true, "_store_state": {}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()

    def test_corrupt_non_object_json_is_rejected(self):
        self.path.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()


    def test_process_termination_before_replace_preserves_old_committed_snapshot(self):
        revision = self.store.compare_and_swap(None, {"cash": 50.0})
        context = multiprocessing.get_context("spawn")
        reached = context.Event()
        process = context.Process(
            target=_terminate_writer_at_replace,
            args=(str(self.path), revision, {"cash": 45.0}, reached, False),
        )
        process.start()
        self.assertTrue(reached.wait(10), "writer did not reach pre-replace boundary")
        process.terminate()
        process.join(10)
        self.assertFalse(process.is_alive())
        self.assertNotEqual(process.exitcode, 0)

        # The killed writer cannot run its finally block, so its temp file
        # remains until the next store operation obtains the released lock.
        orphaned = list(self.path.parent.glob(f".{self.path.name}.*.tmp"))
        self.assertEqual(len(orphaned), 1)
        self.assertTrue(orphaned[0].is_file())

        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 50.0})
        self.assertEqual(recovered_revision, revision)
        self.assertEqual(list(self.path.parent.glob(f".{self.path.name}.*.tmp")), [])

    def test_read_cleans_only_regular_orphan_temp_files_for_this_store(self):
        self.store.compare_and_swap(None, {"cash": 50.0})
        orphan = self.path.parent / f".{self.path.name}.abandoned.tmp"
        unrelated = self.path.parent / ".another-store.abandoned.tmp"
        matching_directory = self.path.parent / f".{self.path.name}.directory.tmp"
        orphan.write_text("incomplete", encoding="utf-8")
        unrelated.write_text("leave alone", encoding="utf-8")
        matching_directory.mkdir()

        state, revision = self.store.read()

        self.assertEqual(state, {"cash": 50.0})
        self.assertEqual(revision, 1)
        self.assertFalse(orphan.exists())
        self.assertTrue(unrelated.is_file())
        self.assertTrue(matching_directory.is_dir())

    def test_unremovable_orphan_does_not_block_committed_state_read(self):
        self.store.compare_and_swap(None, {"cash": 50.0})
        orphan = self.path.parent / f".{self.path.name}.locked.tmp"
        orphan.write_text("abandoned", encoding="utf-8")
        real_unlink = Path.unlink

        def deny_orphan_unlink(candidate, *args, **kwargs):
            if candidate == orphan:
                raise PermissionError("synthetic locked temporary file")
            return real_unlink(candidate, *args, **kwargs)

        with patch.object(Path, "unlink", deny_orphan_unlink):
            state, revision = self.store.read()

        self.assertEqual(state, {"cash": 50.0})
        self.assertEqual(revision, 1)
        self.assertTrue(orphan.is_file())

    def test_directory_scan_failure_does_not_block_committed_state_read(self):
        self.store.compare_and_swap(None, {"cash": 50.0})
        with patch("research.revisioned_json_store.os.scandir",
                   side_effect=PermissionError("synthetic directory enumeration denial")):
            state, revision = self.store.read()

        self.assertEqual(state, {"cash": 50.0})
        self.assertEqual(revision, 1)

    def test_directory_scan_failure_does_not_block_valid_compare_and_swap(self):
        self.store.compare_and_swap(None, {"cash": 50.0})
        with patch("research.revisioned_json_store.os.scandir",
                   side_effect=PermissionError("synthetic directory enumeration denial")):
            revision = self.store.compare_and_swap(1, {"cash": 45.0})

        self.assertEqual(revision, 2)
        state, actual_revision = self.store.read()
        self.assertEqual(state, {"cash": 45.0})
        self.assertEqual(actual_revision, 2)

    def test_process_termination_immediately_after_replace_recovers_new_snapshot(self):
        revision = self.store.compare_and_swap(None, {"cash": 50.0})
        context = multiprocessing.get_context("spawn")
        reached = context.Event()
        process = context.Process(
            target=_terminate_writer_at_replace,
            args=(str(self.path), revision, {"cash": 45.0}, reached, True),
        )
        process.start()
        process.join(10)
        self.assertFalse(process.is_alive(), "writer did not terminate after replacement")
        self.assertEqual(process.exitcode, 23)

        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 45.0})
        self.assertEqual(recovered_revision, revision + 1)



    def test_fsync_failure_preserves_previous_snapshot_and_removes_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "research-paper-state.json"
            store = RevisionedJsonStore(target)
            revision = store.compare_and_swap(None, {"cash": 50.0, "positions": {}})
            original_bytes = target.read_bytes()

            with patch("research.revisioned_json_store.os.fsync",
                       side_effect=OSError("synthetic fsync interruption")):
                with self.assertRaisesRegex(OSError, "fsync interruption"):
                    store.compare_and_swap(
                        revision, {"cash": 49.0, "positions": {}}
                    )

            self.assertEqual(target.read_bytes(), original_bytes)
            self.assertEqual(
                {path.name for path in Path(directory).iterdir()},
                {target.name, target.name + ".lock"},
            )
            recovered, recovered_revision = store.read()
            self.assertEqual(recovered, {"cash": 50.0, "positions": {}})
            self.assertEqual(recovered_revision, revision)



    @unittest.skipIf(__import__("os").name == "nt", "POSIX directory fsync contract")
    def test_directory_fsync_failure_reports_unknown_after_new_revision_is_visible(self):
        import os

        first_revision = self.store.compare_and_swap(None, {"cash": 50.0})
        real_fsync = os.fsync
        calls = []

        def fail_directory_fsync(fd):
            calls.append(fd)
            if len(calls) == 1:
                return real_fsync(fd)  # temporary file contents are durable
            raise OSError("synthetic parent-directory fsync failure")

        with patch("research.revisioned_json_store.os.fsync", side_effect=fail_directory_fsync):
            with self.assertRaises(CommitOutcomeUnknown) as caught:
                self.store.compare_and_swap(first_revision, {"cash": 45.0})

        self.assertEqual(caught.exception.revision, first_revision + 1)
        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 45.0})
        self.assertEqual(recovered_revision, first_revision + 1)
        # The caller must reload the durable revision rather than replay the save.

    @unittest.skipIf(__import__("os").name == "nt", "POSIX directory open contract")
    def test_directory_open_failure_reports_unknown_after_replacement(self):
        import os
        first_revision = self.store.compare_and_swap(None, {"cash": 50.0})
        real_open = os.open
        def fail_only_parent_directory_open(candidate, flags, *args, **kwargs):
            if Path(candidate) == self.path.parent:
                raise OSError("synthetic parent-directory open failure")
            return real_open(candidate, flags, *args, **kwargs)
        with patch("research.revisioned_json_store.os.open",
                   side_effect=fail_only_parent_directory_open):
            with self.assertRaises(CommitOutcomeUnknown) as caught:
                self.store.compare_and_swap(first_revision, {"cash": 45.0})
        self.assertEqual(caught.exception.revision, first_revision + 1)
        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 45.0})
        self.assertEqual(recovered_revision, first_revision + 1)

    def test_temporary_file_write_failure_preserves_snapshot_and_cleans_up(self):
        real_named_temporary_file = tempfile.NamedTemporaryFile

        class InterruptedWrite:
            def __init__(self, handle):
                self.handle = handle

            def __enter__(self):
                self.handle.__enter__()
                return self

            def __exit__(self, exc_type, exc, traceback):
                return self.handle.__exit__(exc_type, exc, traceback)

            def write(self, payload):
                raise OSError("synthetic temporary-file write interruption")

            def __getattr__(self, name):
                return getattr(self.handle, name)

        def interrupted_tempfile(*args, **kwargs):
            return InterruptedWrite(real_named_temporary_file(*args, **kwargs))

        revision = self.store.compare_and_swap(None, {"cash": 50.0, "positions": {}})
        original_bytes = self.path.read_bytes()
        with patch("research.revisioned_json_store.tempfile.NamedTemporaryFile",
                   side_effect=interrupted_tempfile):
            with self.assertRaisesRegex(OSError, "temporary-file write interruption"):
                self.store.compare_and_swap(
                    revision, {"cash": 49.0, "positions": {}}
                )

        self.assertEqual(self.path.read_bytes(), original_bytes)
        self.assertEqual(
            {path.name for path in self.path.parent.iterdir()},
            {self.path.name, self.path.name + ".lock"},
        )
        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 50.0, "positions": {}})
        self.assertEqual(recovered_revision, revision)


    def test_temporary_file_flush_failure_preserves_snapshot_and_cleans_up(self):
        real_named_temporary_file = tempfile.NamedTemporaryFile

        class InterruptedFlush:
            def __init__(self, handle):
                self.handle = handle

            def __enter__(self):
                self.handle.__enter__()
                return self

            def __exit__(self, exc_type, exc, traceback):
                return self.handle.__exit__(exc_type, exc, traceback)

            def flush(self):
                raise OSError("synthetic temporary-file flush interruption")

            def __getattr__(self, name):
                return getattr(self.handle, name)

        def interrupted_tempfile(*args, **kwargs):
            return InterruptedFlush(real_named_temporary_file(*args, **kwargs))

        revision = self.store.compare_and_swap(None, {"cash": 50.0, "positions": {}})
        original_bytes = self.path.read_bytes()
        with patch("research.revisioned_json_store.tempfile.NamedTemporaryFile",
                   side_effect=interrupted_tempfile):
            with self.assertRaisesRegex(OSError, "temporary-file flush interruption"):
                self.store.compare_and_swap(
                    revision, {"cash": 49.0, "positions": {}}
                )

        self.assertEqual(self.path.read_bytes(), original_bytes)
        self.assertEqual(
            {path.name for path in self.path.parent.iterdir()},
            {self.path.name, self.path.name + ".lock"},
        )
        recovered, recovered_revision = self.store.read()
        self.assertEqual(recovered, {"cash": 50.0, "positions": {}})
        self.assertEqual(recovered_revision, revision)


    def test_unreadable_committed_state_fails_closed_without_overwrite(self):
        revision = self.store.compare_and_swap(None, {"cash": 50.0})
        committed_bytes = self.path.read_bytes()
        real_read_bytes = Path.read_bytes

        def deny_committed_state(candidate, *args, **kwargs):
            if candidate == self.path:
                raise PermissionError("synthetic committed-state read denial")
            return real_read_bytes(candidate, *args, **kwargs)

        with patch.object(Path, "read_bytes", deny_committed_state):
            with self.assertRaisesRegex(PermissionError, "committed-state read denial"):
                self.store.read()
            with self.assertRaisesRegex(PermissionError, "committed-state read denial"):
                self.store.compare_and_swap(revision, {"cash": 1.0})

        self.assertEqual(real_read_bytes(self.path), committed_bytes)
        self.assertEqual(self.store.read(), ({"cash": 50.0}, revision))


if __name__ == "__main__":
    unittest.main()
