"""365-day isolated soak: restart durability, uncertain commits and high-contention sessions.

All ledger files live in TemporaryDirectory. The test imports the established
fault-injection worker so it exercises the same dashboard/broker/store path as
the 180-day audit without touching any user paper account or live broker.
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

from test_dashboard_180day_fault_injection import DEFAULTS, TICKERS, WORKER
from research.revisioned_json_store import RevisionedJsonStore
from research.streamlit_state_adapter import load_session_state

DAYS = 365
RACE_DAYS = {90, 180, 270, 365}
UNCERTAIN_DAYS = {30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360}
CRASHES = {
    15: ("crash_before_save", 88, False),
    45: ("crash_before_replace", 89, False),
    75: ("crash_after_replace", 90, True),
    105: ("crash_after_directory_sync", 92, True),
    135: ("crash_before_replace", 89, False),
    225: ("crash_before_save", 88, False),
    285: ("crash_after_replace", 90, True),
    345: ("crash_after_directory_sync", 92, True),
}


class ExtendedSoakTests(unittest.TestCase):
    def _worker(self, path, mode, day=0, identity="", barrier="", ready="", expected=0):
        result = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(WORKER), str(path), mode,
             str(day), identity, str(barrier), str(ready)],
            cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
        )
        self.assertEqual(
            result.returncode, expected,
            msg=f"mode={mode} day={day} stdout={result.stdout} stderr={result.stderr}",
        )

    def _race_48_sessions(self, path, directory, revision, round_number):
        barrier = Path(directory) / f"soak-race-{round_number}.go"
        ready = [Path(directory) / f"soak-race-{round_number}-{i}.ready" for i in range(48)]
        processes = []
        for index in range(48):
            command = [
                sys.executable, "-c", textwrap.dedent(WORKER), str(path), "race", "0",
                f"soak-{round_number}-browser-{index:02d}", str(barrier), str(ready[index]),
            ]
            processes.append(subprocess.Popen(
                command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        deadline = time.time() + 180
        while not all(item.exists() for item in ready):
            if time.time() > deadline:
                for process in processes:
                    process.kill()
                self.fail(f"soak race {round_number}: sessions failed to reach barrier")
            time.sleep(0.02)
        barrier.write_text("release")
        results = [process.communicate(timeout=180) + (process.returncode,) for process in processes]
        codes = [item[2] for item in results]
        unexpected = [
            {"index": i, "code": item[2], "stdout": item[0], "stderr": item[1]}
            for i, item in enumerate(results) if item[2] not in (0, 91)
        ]
        self.assertEqual(codes.count(0), 1, msg=f"soak race {round_number}: {unexpected}")
        self.assertEqual(codes.count(91), 47, msg=f"soak race {round_number}: {unexpected}")
        state, next_revision = RevisionedJsonStore(path).read()
        self.assertEqual(next_revision, revision + 1)
        self.assertTrue(state["browser_stress_winner"].startswith(f"soak-{round_number}-"))
        return state, next_revision

    def _assert_durable_views(self, store, day, revision):
        state, actual_revision = store.read()
        self.assertEqual(actual_revision, revision)
        self.assertEqual(len(state["processed_candles"]), day * len(TICKERS))
        self.assertTrue(all(value is True for value in state["processed_candles"].values()))
        session = {}
        restored = load_session_state(store, session, DEFAULTS)
        self.assertEqual(restored, state)
        self.assertEqual(session["_safetrade_paper_state_revision"], revision)
        self.assertGreaterEqual(float(state["cash"]), 0.0)
        self.assertAlmostEqual(float(state["cash"]), float(restored["cash"]), places=10)
        self.assertEqual(restored["positions"], state["positions"])
        self.assertEqual(restored["trades"], state["trades"])
        return state

    def test_365_day_restart_crash_uncertainty_and_48_session_soak(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "isolated-365-day-soak-ledger.json"
            store = RevisionedJsonStore(path)
            revision = store.compare_and_swap(None, DEFAULTS.copy())

            for day in range(1, DAYS + 1):
                if day in CRASHES:
                    mode, exit_code, committed = CRASHES[day]
                    self._worker(path, mode, day, expected=exit_code)
                    durable, durable_revision = store.read()
                    if committed:
                        revision += 1
                        self.assertEqual(durable_revision, revision)
                        self.assertEqual(len(durable["processed_candles"]), day * len(TICKERS))
                    else:
                        self.assertEqual(durable_revision, revision)
                        self.assertEqual(len(durable["processed_candles"]), (day - 1) * len(TICKERS))
                        self._worker(path, "scan", day)
                        revision += 1
                    # Re-open a new process and prove a replay cannot double-apply.
                    self._worker(path, "replay", day)
                elif day in UNCERTAIN_DAYS:
                    self._worker(path, "uncertain_commit", day, expected=93)
                    durable, durable_revision = store.read()
                    revision += 1
                    self.assertEqual(durable_revision, revision)
                    self.assertEqual(len(durable["processed_candles"]), day * len(TICKERS))
                    self._worker(path, "replay", day)
                else:
                    self._worker(path, "scan", day)
                    revision += 1

                self._assert_durable_views(store, day, revision)

                if day in RACE_DAYS:
                    state, revision = self._race_48_sessions(
                        path, directory, revision, round_number=day,
                    )
                    self.assertEqual(len(state["processed_candles"]), day * len(TICKERS))
                    self._assert_durable_views(store, day, revision)

            final = self._assert_durable_views(store, DAYS, revision)
            self.assertEqual(len(final["processed_candles"]), DAYS * len(TICKERS))
            self.assertEqual(len(final["trades"]), 30)
            self.assertEqual(len(final["positions"]), 0)
            self.assertGreaterEqual(float(final["cash"]), 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
