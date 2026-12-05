"""Repeated uncertain-commit recovery and high-contention browser-session audit.

All state is created under TemporaryDirectory. No production paper account is read
or modified; no broker connection or live order path is used.
"""
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_dashboard_180day_fault_injection import DEFAULTS, WORKER
from research.revisioned_json_store import RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state


class RepeatedRecoveryConcurrencyTests(unittest.TestCase):
    def _run_worker(self, path, mode, day=0, identity="", barrier="", ready="", expected=0):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path), mode,
             str(day), identity, str(barrier), str(ready)],
            cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
        )
        self.assertEqual(
            result.returncode, expected,
            msg=f"mode={mode} day={day} stdout={result.stdout} stderr={result.stderr}",
        )

    def _race(self, path, directory, revision, round_number, count=32):
        barrier = Path(directory) / f"race-{round_number}.go"
        ready = [Path(directory) / f"race-{round_number}-{i}.ready" for i in range(count)]
        processes = []
        for index in range(count):
            command = [
                sys.executable, "-c", textwrap.dedent(WORKER), str(path), "race", "0",
                f"round-{round_number}-browser-{index:02d}", str(barrier), str(ready[index]),
            ]
            processes.append(subprocess.Popen(
                command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        deadline = time.time() + 120
        while not all(item.exists() for item in ready):
            if time.time() > deadline:
                for process in processes:
                    process.kill()
                self.fail(f"round {round_number}: browser sessions did not reach barrier")
            time.sleep(0.01)
        barrier.write_text("release")
        results = [process.communicate(timeout=120) + (process.returncode,) for process in processes]
        codes = [item[2] for item in results]
        unexpected = [
            {"index": i, "code": item[2], "stdout": item[0], "stderr": item[1]}
            for i, item in enumerate(results) if item[2] not in (0, 91)
        ]
        self.assertEqual(codes.count(0), 1, msg=f"round {round_number}: {unexpected}")
        self.assertEqual(codes.count(91), count - 1, msg=f"round {round_number}: {unexpected}")
        state, next_revision = RevisionedJsonStore(path).read()
        self.assertEqual(next_revision, revision + 1)
        self.assertTrue(state["browser_stress_winner"].startswith(f"round-{round_number}-"))
        return state, next_revision

    def test_repeated_uncertain_commit_reload_replay_and_three_32_session_races(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-repeated-recovery.json"
            store = RevisionedJsonStore(path)
            revision = store.compare_and_swap(None, DEFAULTS.copy())

            # Repeated post-replace uncertain outcomes: every recovery reloads
            # the durable revision and proves replay is idempotent before moving on.
            for day in range(1, 6):
                self._run_worker(path, "uncertain_commit", day, expected=93)
                durable, revision = store.read()
                self.assertEqual(revision, day + 1)
                self.assertEqual(len(durable["processed_candles"]), day * 5)
                self._run_worker(path, "replay", day)
                replayed, replay_revision = store.read()
                self.assertEqual(replay_revision, revision)
                self.assertEqual(replayed, durable)

            # Repeat 32-way stale-session races three times. Exactly one
            # compare-and-swap may win in each round; all other sessions fail closed.
            for round_number in range(1, 4):
                state, revision = self._race(path, directory, revision, round_number)
                reloaded_session = {}
                reloaded = load_session_state(store, reloaded_session, DEFAULTS)
                self.assertEqual(reloaded, state)
                self.assertEqual(reloaded_session["_safetrade_paper_state_revision"], revision)
                self.assertAlmostEqual(float(reloaded["cash"]), float(state["cash"]), places=10)
                self.assertGreaterEqual(float(reloaded["cash"]), 0.0)
                self.assertEqual(len(reloaded["processed_candles"]), 25)
                self._run_worker(path, "replay", 5)
                after_replay, after_revision = store.read()
                self.assertEqual(after_revision, revision)
                self.assertEqual(after_replay, state)

            final_state, final_revision = store.read()
            self.assertEqual(final_revision, 9)
            self.assertEqual(len(final_state["processed_candles"]), 25)
            self.assertGreaterEqual(float(final_state["cash"]), 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
