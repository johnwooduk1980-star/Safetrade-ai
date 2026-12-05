from __future__ import annotations

import copy
import concurrent.futures
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import bot
from transaction_store import (
    ConcurrentStateError,
    StateIntegrityError,
    atomic_write_json,
    commit_state,
    create_state_backup,
    load_transactional_state,
    recover_state,
    restore_state_backup,
    state_digest,
)


def _concurrent_commit(path, expected_hash, worker_id):
    from transaction_store import ConcurrentStateError, commit_state
    state = load_transactional_state(path)
    state["cash"] = 50.0 - (worker_id + 1) * 0.01
    state["last_worker"] = worker_id
    try:
        commit_state(
            path, state, operation=f"WORKER:{worker_id}",
            expected_before_hash=expected_hash,
        )
        return "committed"
    except ConcurrentStateError:
        return "stale"



def _backup_or_commit(path, backup_path, expected_hash, mode):
    from transaction_store import create_state_backup, commit_state, load_transactional_state
    if mode == "backup":
        return create_state_backup(path, backup_path)
    state = load_transactional_state(path)
    state["cash"] = 48.0
    state["transaction_marker"] = "committed"
    try:
        commit_state(
            path, state, operation="CONCURRENT_BACKUP_TEST",
            expected_before_hash=expected_hash,
        )
        return "committed"
    except ConcurrentStateError:
        return "stale"


class TransactionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper_state.json"
        self.before = {
            "starting_cash": 50.0,
            "cash": 50.0,
            "positions": {},
            "trades": [],
            "day_start_equity": 50.0,
            "day": "2026-12-05",
            "peak_equity": 50.0,
            "locked": False,
            "watchlist": ["AAPL"],
        }
        atomic_write_json(self.path, self.before)

    def tearDown(self):
        self.temp.cleanup()

    def test_buy_or_sell_snapshot_is_committed_as_one_complete_state(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 39.95
        after["positions"]["AAPL"] = {
            "quantity": 0.1, "entry": 100.0, "cost": 10.01,
            "stop": 95.0, "high_water": 100.0, "opened": "2026-12-05",
        }
        commit_state(
            self.path, after, operation="BUY:AAPL",
            expected_before_hash=state_digest(self.before),
        )
        saved = load_transactional_state(self.path)
        self.assertEqual(saved, after)
        self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_recovery_discards_prepared_intent_when_state_is_still_before(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "before-replace",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        self.assertEqual(recover_state(self.path), "rolled_back")
        self.assertEqual(load_transactional_state(self.path), self.before)

    def test_recovery_completes_cleanup_when_state_replacement_already_happened(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        atomic_write_json(self.path, after)
        journal = {
            "tx_id": "after-replace",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        self.assertEqual(recover_state(self.path), "completed")
        self.assertEqual(load_transactional_state(self.path), after)

    def test_recovery_runs_successfully_in_a_fresh_process(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "restart-check",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path, after)
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        script = (
            "from transaction_store import load_transactional_state; "
            f"state=load_transactional_state({str(self.path)!r}); "
            "assert state['cash'] == 40.0"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_unknown_intermediate_state_fails_closed(self):
        after = copy.deepcopy(self.before)
        after["cash"] = 40.0
        journal = {
            "tx_id": "uncertain",
            "operation": "BUY:AAPL",
            "before_hash": state_digest(self.before),
            "after_hash": state_digest(after),
            "after_state": after,
        }
        atomic_write_json(self.path.with_name(self.path.name + ".transaction.json"), journal)
        unknown = copy.deepcopy(self.before)
        unknown["cash"] = 42.0
        atomic_write_json(self.path, unknown)
        with self.assertRaisesRegex(StateIntegrityError, "matches neither side"):
            load_transactional_state(self.path)

    def test_concurrent_stale_commit_is_rejected(self):
        first = copy.deepcopy(self.before)
        first["cash"] = 45.0
        commit_state(
            self.path, first, operation="BUY:AAPL",
            expected_before_hash=state_digest(self.before),
        )
        stale = copy.deepcopy(self.before)
        stale["cash"] = 40.0
        with self.assertRaises(ConcurrentStateError):
            commit_state(
                self.path, stale, operation="BUY:MSFT",
                expected_before_hash=state_digest(self.before),
            )

    def test_crash_at_every_commit_boundary_recovers_consistently_repeatedly(self):
        phases = ("journal_durable", "state_durable", "before_journal_cleanup")
        for cycle in range(30):
            before = load_transactional_state(self.path)
            after = copy.deepcopy(before)
            after["cash"] = 50.0 - (cycle + 1) * 0.01
            phase = phases[cycle % len(phases)]

            def crash(current_phase):
                if current_phase == phase:
                    raise SystemExit(f"simulated process death at {phase}")

            with self.assertRaisesRegex(SystemExit, "simulated process death"):
                commit_state(
                    self.path, after, operation=f"FAULT:{cycle}",
                    expected_before_hash=state_digest(before),
                    fault_hook=crash,
                )
            recovered = recover_state(self.path)
            saved = load_transactional_state(self.path)
            if phase == "journal_durable":
                self.assertEqual(recovered, "rolled_back")
                self.assertEqual(saved, before)
            else:
                self.assertIn(recovered, {"completed", "clean"})
                self.assertEqual(saved, after)
            self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_abrupt_process_termination_at_each_durable_boundary(self):
        phases = ("journal_durable", "state_durable", "before_journal_cleanup")
        for cycle, phase in enumerate(phases * 3):
            before = load_transactional_state(self.path)
            after = copy.deepcopy(before)
            after["cash"] = 50.0 - (cycle + 1) * 0.02
            script = (
                "import os; "
                "from transaction_store import commit_state, load_transactional_state, state_digest; "
                f"p={str(self.path)!r}; "
                "before=load_transactional_state(p); "
                f"after={after!r}; "
                f"phase={phase!r}; "
                "hook=lambda current: os._exit(73) if current == phase else None; "
                f"commit_state(p, after, operation={'HARD_CRASH:'+str(cycle)!r}, "
                "expected_before_hash=state_digest(before), fault_hook=hook)"
            )
            killed = subprocess.run(
                [sys.executable, "-c", script],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(killed.returncode, 73, killed.stderr)
            recovery = recover_state(self.path)
            saved = load_transactional_state(self.path)
            if phase == "journal_durable":
                self.assertEqual(recovery, "rolled_back")
                self.assertEqual(saved, before)
            else:
                self.assertEqual(recovery, "completed")
                self.assertEqual(saved, after)
            self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_many_sequential_commits_survive_fresh_process_restart(self):
        for index in range(100):
            current = load_transactional_state(self.path)
            updated = copy.deepcopy(current)
            updated["cash"] = 50.0 - (index + 1) * 0.001
            updated["sequence"] = index + 1
            commit_state(
                self.path, updated, operation=f"SEQUENCE:{index + 1}",
                expected_before_hash=state_digest(current),
            )
        script = (
            "from transaction_store import load_transactional_state; "
            f"s=load_transactional_state({str(self.path)!r}); "
            "assert s['sequence'] == 100; assert abs(s['cash'] - 49.9) < 1e-9"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(load_transactional_state(self.path)["sequence"], 100)

    def test_simultaneous_processes_only_allow_one_commit_from_same_revision(self):
        expected = state_digest(self.before)
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(
                _concurrent_commit,
                [str(self.path)] * 8,
                [expected] * 8,
                list(range(8)),
            ))
        self.assertEqual(outcomes.count("committed"), 1)
        self.assertEqual(outcomes.count("stale"), 7)
        saved = load_transactional_state(self.path)
        self.assertIn(saved["last_worker"], range(8))
        self.assertEqual(saved["cash"], 50.0 - (saved["last_worker"] + 1) * 0.01)

    def test_invalid_cash_or_position_financials_are_rejected_before_commit(self):
        invalid = copy.deepcopy(self.before)
        invalid["cash"] = -0.01
        with self.assertRaisesRegex(StateIntegrityError, "cash is negative"):
            commit_state(self.path, invalid, operation="INVALID:CASH")
        invalid = copy.deepcopy(self.before)
        invalid["positions"]["AAPL"] = {
            "quantity": float("nan"), "entry": 100.0,
            "cost": 10.0, "stop": 95.0,
        }
        with self.assertRaisesRegex(StateIntegrityError, "non-finite"):
            commit_state(self.path, invalid, operation="INVALID:POSITION")
        self.assertEqual(load_transactional_state(self.path), self.before)

    def test_corrupt_financial_ledger_fails_closed_even_without_journal(self):
        invalid = copy.deepcopy(self.before)
        invalid["cash"] = -5.0
        atomic_write_json(self.path, invalid)
        with self.assertRaisesRegex(StateIntegrityError, "cash is negative"):
            load_transactional_state(self.path)

    def test_long_dashboard_and_broker_session_interleaving_survives_reloads(self):
        for index in range(120):
            current = load_transactional_state(self.path)
            financial_revision = __import__(
                "transaction_store"
            ).financial_state_digest(current)

            dashboard = copy.deepcopy(current)
            dashboard["scan_sequence"] = index + 1
            dashboard["last_scan_date"] = f"cycle-{index + 1}"
            commit_state(
                self.path, dashboard, operation=f"DASHBOARD:{index + 1}",
                expected_financial_hash=financial_revision,
            )

            broker_candidate = copy.deepcopy(current)
            broker_candidate["cash"] -= 0.001
            commit_state(
                self.path, broker_candidate, operation=f"BROKER:{index + 1}",
                expected_financial_hash=financial_revision,
                replace_financial=True,
            )

            saved = load_transactional_state(self.path)
            self.assertAlmostEqual(saved["cash"], 50.0 - (index + 1) * 0.001)
            self.assertEqual(saved["scan_sequence"], index + 1)
            self.assertEqual(saved["last_scan_date"], f"cycle-{index + 1}")

            if (index + 1) % 10 == 0:
                script = (
                    "from transaction_store import load_transactional_state; "
                    f"s=load_transactional_state({str(self.path)!r}); "
                    f"assert s['scan_sequence'] == {index + 1}; "
                )
                restarted = subprocess.run(
                    [sys.executable, "-c", script],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(restarted.returncode, 0, restarted.stderr)

    def test_checksumming_backup_round_trip_restores_exact_account_snapshot(self):
        backup_path = Path(self.temp.name) / "paper_state.backup.json"
        original = load_transactional_state(self.path)
        backup_hash = create_state_backup(self.path, backup_path)
        self.assertEqual(backup_hash, state_digest(original))

        changed = copy.deepcopy(original)
        changed["cash"] = 42.0
        changed["watchlist"] = ["MSFT"]
        commit_state(
            self.path, changed, operation="TEST:CHANGE_BEFORE_RESTORE",
            expected_before_hash=state_digest(original),
        )
        current_hash = state_digest(load_transactional_state(self.path))
        restore_state_backup(
            backup_path, self.path, expected_before_hash=current_hash,
        )
        restored = load_transactional_state(self.path)
        self.assertEqual(restored, original)
        self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_backup_checksum_tampering_is_rejected_without_target_mutation(self):
        backup_path = Path(self.temp.name) / "paper_state.backup.json"
        create_state_backup(self.path, backup_path)
        envelope = __import__("json").loads(backup_path.read_text(encoding="utf-8"))
        envelope["state"]["cash"] = 1.0
        atomic_write_json(backup_path, envelope)
        before = load_transactional_state(self.path)
        with self.assertRaisesRegex(StateIntegrityError, "checksum"):
            restore_state_backup(
                backup_path, self.path, expected_before_hash=state_digest(before),
            )
        self.assertEqual(load_transactional_state(self.path), before)

    def test_backup_restore_rejects_stale_target_revision(self):
        backup_path = Path(self.temp.name) / "paper_state.backup.json"
        create_state_backup(self.path, backup_path)
        stale_hash = state_digest(self.before)
        changed = copy.deepcopy(self.before)
        changed["cash"] = 49.0
        commit_state(
            self.path, changed, operation="TEST:ADVANCE_TARGET",
            expected_before_hash=stale_hash,
        )
        with self.assertRaises(ConcurrentStateError):
            restore_state_backup(
                backup_path, self.path, expected_before_hash=stale_hash,
            )
        self.assertEqual(load_transactional_state(self.path)["cash"], 49.0)


    def test_backup_rejects_malformed_version_and_invalid_ledger(self):
        backup_path = Path(self.temp.name) / "damaged.backup.json"
        before = load_transactional_state(self.path)
        backup_path.write_text("{not-json", encoding="utf-8")
        with self.assertRaisesRegex(StateIntegrityError, "unreadable"):
            restore_state_backup(
                backup_path, self.path, expected_before_hash=state_digest(before),
            )
        atomic_write_json(backup_path, {
            "format_version": 999, "state_hash": state_digest(before), "state": before,
        })
        with self.assertRaisesRegex(StateIntegrityError, "format version"):
            restore_state_backup(
                backup_path, self.path, expected_before_hash=state_digest(before),
            )
        invalid = copy.deepcopy(before)
        invalid["cash"] = -1.0
        atomic_write_json(backup_path, {
            "format_version": 1, "state_hash": state_digest(invalid), "state": invalid,
        })
        with self.assertRaisesRegex(StateIntegrityError, "cash is negative"):
            restore_state_backup(
                backup_path, self.path, expected_before_hash=state_digest(before),
            )
        self.assertEqual(load_transactional_state(self.path), before)

    def test_interrupted_backup_before_replace_preserves_previous_backup(self):
        backup_path = Path(self.temp.name) / "paper_state.backup.json"
        create_state_backup(self.path, backup_path)
        original_bytes = backup_path.read_bytes()
        script = (
            "import os; from transaction_store import create_state_backup; "
            f"create_state_backup({str(self.path)!r}, {str(backup_path)!r}, "
            "fault_hook=lambda phase: os._exit(81) if phase == 'backup_temp_durable' else None)"
        )
        crashed = subprocess.run([sys.executable, "-c", script], capture_output=True, check=False)
        self.assertEqual(crashed.returncode, 81)
        self.assertEqual(backup_path.read_bytes(), original_bytes)
        envelope = __import__("json").loads(backup_path.read_text(encoding="utf-8"))
        self.assertEqual(state_digest(envelope["state"]), envelope["state_hash"])

    def test_interrupted_backup_after_replace_leaves_complete_verified_backup(self):
        backup_path = Path(self.temp.name) / "new.backup.json"
        script = (
            "import os; from transaction_store import create_state_backup; "
            f"create_state_backup({str(self.path)!r}, {str(backup_path)!r}, "
            "fault_hook=lambda phase: os._exit(82) if phase == 'backup_replaced_durable' else None)"
        )
        crashed = subprocess.run([sys.executable, "-c", script], capture_output=True, check=False)
        self.assertEqual(crashed.returncode, 82)
        envelope = __import__("json").loads(backup_path.read_text(encoding="utf-8"))
        self.assertEqual(envelope["format_version"], 1)
        self.assertEqual(state_digest(envelope["state"]), envelope["state_hash"])

    def test_repeated_restore_attempts_are_idempotent_and_reconciled(self):
        backup_path = Path(self.temp.name) / "repeated.backup.json"
        original = load_transactional_state(self.path)
        create_state_backup(self.path, backup_path)
        changed = copy.deepcopy(original)
        changed["cash"] = 41.0
        commit_state(
            self.path, changed, operation="TEST:REPEAT_RESTORE_SETUP",
            expected_before_hash=state_digest(original),
        )
        for attempt in range(25):
            current = load_transactional_state(self.path)
            restore_state_backup(
                backup_path, self.path, expected_before_hash=state_digest(current),
            )
            restored = load_transactional_state(self.path)
            self.assertEqual(restored, original, f"restore attempt {attempt + 1}")
            self.assertFalse(self.path.with_name(self.path.name + ".transaction.json").exists())

    def test_simultaneous_backup_and_transaction_capture_one_atomic_revision(self):
        backup_path = Path(self.temp.name) / "racing.backup.json"
        before = load_transactional_state(self.path)
        expected = state_digest(before)
        with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
            backup_future = pool.submit(_backup_or_commit, str(self.path), str(backup_path), expected, "backup")
            commit_future = pool.submit(_backup_or_commit, str(self.path), str(backup_path), expected, "commit")
            backup_result = backup_future.result()
            commit_result = commit_future.result()
        self.assertIn(commit_result, ("committed", "stale"))
        envelope = __import__("json").loads(backup_path.read_text(encoding="utf-8"))
        self.assertEqual(state_digest(envelope["state"]), envelope["state_hash"])
        saved = load_transactional_state(self.path)
        expected_after = {**before, "cash": 48.0, "transaction_marker": "committed"}
        self.assertIn(envelope["state"], (before, expected_after))
        self.assertEqual(backup_result, envelope["state_hash"])
        self.assertEqual(saved, expected_after)


    def test_restore_into_completely_separate_environment_preserves_source(self):
        backup_path = Path(self.temp.name) / "recovery-media" / "paper_state.backup.json"
        isolated_root = Path(self.temp.name) / "separate-environment"
        isolated_root.mkdir()
        target_path = isolated_root / "accounts" / "recovered_state.json"
        original = load_transactional_state(self.path)
        create_state_backup(self.path, backup_path)

        isolated_initial = {
            "starting_cash": 7.0, "cash": 7.0, "positions": {}, "trades": [],
            "day_start_equity": 7.0, "day": "2026-12-04",
            "peak_equity": 7.0, "locked": False, "environment": "recovery-target",
        }
        atomic_write_json(target_path, isolated_initial)
        target_before_hash = state_digest(isolated_initial)

        source_changed = copy.deepcopy(original)
        source_changed["cash"] = 44.0
        source_changed["watchlist"] = ["MSFT"]
        commit_state(
            self.path, source_changed, operation="TEST:CHANGE_SOURCE_AFTER_BACKUP",
            expected_before_hash=state_digest(original),
        )

        restore_hash = restore_state_backup(
            backup_path, target_path, expected_before_hash=target_before_hash,
        )
        recovered = load_transactional_state(target_path)
        self.assertEqual(recovered, original)
        self.assertEqual(restore_hash, state_digest(original))
        self.assertEqual(load_transactional_state(self.path), source_changed)
        self.assertNotEqual(self.path.resolve(), target_path.resolve())
        self.assertNotEqual(self.path.parent.resolve(), target_path.parent.resolve())
        self.assertFalse(target_path.with_name(target_path.name + ".transaction.json").exists())

    def test_separate_environment_restore_rejects_tampering_without_target_mutation(self):
        backup_path = Path(self.temp.name) / "separate.backup.json"
        target_path = Path(self.temp.name) / "isolated" / "account.json"
        create_state_backup(self.path, backup_path)
        target_initial = {"cash": 12.0, "positions": {}, "trades": []}
        atomic_write_json(target_path, target_initial)
        envelope = __import__("json").loads(backup_path.read_text(encoding="utf-8"))
        envelope["state"]["cash"] = 999.0
        atomic_write_json(backup_path, envelope)
        with self.assertRaisesRegex(StateIntegrityError, "checksum"):
            restore_state_backup(
                backup_path, target_path,
                expected_before_hash=state_digest(target_initial),
            )
        self.assertEqual(load_transactional_state(target_path), target_initial)
        self.assertEqual(load_transactional_state(self.path), self.before)

    def test_separate_environment_restore_recovers_after_process_death_at_each_commit_boundary(self):
        backup_path = Path(self.temp.name) / "restore-crash.backup.json"
        create_state_backup(self.path, backup_path)
        original = load_transactional_state(self.path)
        phases = (("journal_durable", 91), ("state_durable", 92), ("before_journal_cleanup", 93))
        for phase, exit_code in phases:
            target_path = Path(self.temp.name) / f"isolated-{phase}" / "account.json"
            target_initial = {"cash": 8.0, "positions": {}, "trades": []}
            atomic_write_json(target_path, target_initial)
            script = (
                "import os; from transaction_store import restore_state_backup, state_digest; "
                f"restore_state_backup({str(backup_path)!r}, {str(target_path)!r}, "
                f"expected_before_hash={state_digest(target_initial)!r}, "
                f"fault_hook=lambda current: os._exit({exit_code}) if current == {phase!r} else None)"
            )
            crashed = subprocess.run(
                [sys.executable, "-c", script], capture_output=True, check=False,
            )
            self.assertEqual(crashed.returncode, exit_code, phase)
            recovered = load_transactional_state(target_path)
            self.assertIn(recovered, (target_initial, original), phase)
            self.assertFalse(
                target_path.with_name(target_path.name + ".transaction.json").exists(),
                phase,
            )
            self.assertEqual(load_transactional_state(self.path), original, phase)

    def test_corrupt_journal_fails_closed(self):
        atomic_write_json(
            self.path.with_name(self.path.name + ".transaction.json"),
            {"tx_id": "bad", "operation": "BUY:AAPL"},
        )
        with self.assertRaisesRegex(StateIntegrityError, "incomplete"):
            load_transactional_state(self.path)


class PaperBrokerTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper_state.json"
        self.state = {
            "starting_cash": 50.0,
            "cash": 50.0,
            "positions": {},
            "trades": [],
            "watchlist": ["AAPL"],
            "day_start_equity": 50.0,
            "day": str(bot.date.today()),
            "peak_equity": 50.0,
            "locked": False,
        }
        atomic_write_json(self.path, self.state)
        self.original_path = bot.STATE_FILE
        bot.STATE_FILE = self.path

    def tearDown(self):
        bot.STATE_FILE = self.original_path
        self.temp.cleanup()

    def test_cash_fee_and_realised_pnl_reconcile_exactly_across_round_trip(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        entry_price, exit_price = 100.0, 110.0
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", entry_price, 0.05))
        after_buy = load_transactional_state(self.path)
        position = after_buy["positions"]["AAPL"]
        quantity = float(position["quantity"])
        entry_fee = quantity * entry_price * bot.CONFIG["cost_per_side"]
        self.assertAlmostEqual(
            50.0 - after_buy["cash"],
            quantity * entry_price + entry_fee,
            places=9,
        )
        self.assertAlmostEqual(position["cost"], quantity * entry_price + entry_fee, places=9)

        self.assertTrue(broker.sell("AAPL", exit_price, "fee reconciliation"))
        after_sell = load_transactional_state(self.path)
        exit_fee = quantity * exit_price * bot.CONFIG["cost_per_side"]
        proceeds = quantity * exit_price - exit_fee
        expected_pnl = proceeds - position["cost"]
        self.assertAlmostEqual(after_sell["cash"], 50.0 - position["cost"] + proceeds, places=9)
        self.assertAlmostEqual(after_sell["trades"][-1]["pnl"], round(expected_pnl, 2), places=9)
        self.assertEqual(after_sell["positions"], {})
        self.assertEqual(len(after_sell["trades"]), 1)

    def test_buy_and_sell_keep_cash_positions_and_trade_ledger_consistent(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.05))
        saved_buy = load_transactional_state(self.path)
        self.assertIn("AAPL", saved_buy["positions"])
        self.assertAlmostEqual(saved_buy["cash"], broker.cash)
        self.assertEqual(saved_buy["trades"], [])

        quantity = saved_buy["positions"]["AAPL"]["quantity"]
        exit_price = 110.0
        self.assertTrue(broker.sell("AAPL", exit_price, "test exit"))
        saved_sell = load_transactional_state(self.path)
        self.assertNotIn("AAPL", saved_sell["positions"])
        self.assertEqual(len(saved_sell["trades"]), 1)
        self.assertAlmostEqual(saved_sell["cash"], broker.cash)
        self.assertAlmostEqual(saved_sell["trades"][0]["quantity"], round(quantity, 6))

    def test_trailing_stop_and_high_water_are_durably_committed(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.10))
        stop = broker.update_trailing_stop("AAPL", 120.0, 0.02)
        saved = load_transactional_state(self.path)
        position = saved["positions"]["AAPL"]
        self.assertEqual(position["high_water"], 120.0)
        self.assertAlmostEqual(position["stop"], stop)
        self.assertGreaterEqual(stop, 100.0 * (1 - 0.10))

    def test_dashboard_metadata_save_cannot_overwrite_newer_financial_ledger(self):
        stale = copy.deepcopy(self.state)
        newer = copy.deepcopy(self.state)
        newer["cash"] = 45.0
        commit_state(self.path, newer, operation="BUY:AAPL")
        original = bot.STATE_FILE
        bot.STATE_FILE = self.path
        try:
            with self.assertRaises(ConcurrentStateError):
                bot.save_state(stale)
        finally:
            bot.STATE_FILE = original
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["cash"], 45.0)

    def test_legacy_account_defaults_are_persisted_before_broker_revision(self):
        legacy = {
            "starting_cash": 50.0,
            "cash": 50.0,
            "positions": {},
            "trades": [],
        }
        atomic_write_json(self.path, legacy)
        original = bot.STATE_FILE
        bot.STATE_FILE = self.path
        try:
            loaded = bot.load_state()
            self.assertIn("day", loaded)
            self.assertIn("peak_equity", loaded)
            broker = bot.PaperBroker(loaded)
            self.assertEqual(
                broker._revision_financial_hash,
                bot.financial_state_digest(load_transactional_state(self.path)),
            )
        finally:
            bot.STATE_FILE = original

    def test_dashboard_metadata_save_preserves_current_financial_ledger(self):
        current = copy.deepcopy(self.state)
        current["cash"] = 45.0
        commit_state(self.path, current, operation="BUY:AAPL")
        metadata = copy.deepcopy(current)
        metadata["last_scan_date"] = "05 Dec 2026, 13:00"
        original = bot.STATE_FILE
        bot.STATE_FILE = self.path
        try:
            bot.save_state(metadata)
        finally:
            bot.STATE_FILE = original
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["cash"], 45.0)
        self.assertEqual(saved["last_scan_date"], "05 Dec 2026, 13:00")

    def test_broker_financial_commit_preserves_newer_dashboard_metadata(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        metadata = copy.deepcopy(self.state)
        metadata["last_scan_date"] = "05 Dec 2026, 14:00"
        commit_state(
            self.path, metadata, operation="DASHBOARD:SCAN",
            expected_financial_hash=bot.financial_state_digest(self.state),
        )
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.05))
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["last_scan_date"], "05 Dec 2026, 14:00")
        self.assertIn("AAPL", saved["positions"])

    def test_dashboard_metadata_update_does_not_invalidate_broker_revision(self):
        broker = bot.PaperBroker(copy.deepcopy(self.state))
        metadata = copy.deepcopy(self.state)
        metadata["last_scan_date"] = "05 Dec 2026, 14:01"
        commit_state(
            self.path, metadata, operation="DASHBOARD:SCAN",
            expected_financial_hash=bot.financial_state_digest(self.state),
        )
        with patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(broker.buy("AAPL", 100.0, 0.05))
        saved = load_transactional_state(self.path)
        self.assertEqual(saved["last_scan_date"], "05 Dec 2026, 14:01")
        self.assertEqual(saved["cash"], broker.cash)

    def test_two_broker_sessions_cannot_both_commit_from_same_snapshot(self):
        first = bot.PaperBroker(copy.deepcopy(self.state))
        second = bot.PaperBroker(copy.deepcopy(self.state))
        with unittest.mock.patch.object(bot.PaperBroker, "equity", return_value=50.0):
            self.assertTrue(first.buy("AAPL", 100.0, 0.05))
            with self.assertRaises(ConcurrentStateError):
                second.buy("MSFT", 100.0, 0.05)
        saved = load_transactional_state(self.path)
        self.assertEqual(set(saved["positions"]), {"AAPL"})
        self.assertAlmostEqual(saved["cash"], first.cash)


if __name__ == "__main__":
    unittest.main()
