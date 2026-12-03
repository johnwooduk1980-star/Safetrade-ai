"""Regression tests for the isolated Streamlit-session state adapter."""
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
from research.streamlit_state_adapter import (  # noqa: E402
    REVISION_SESSION_KEY,
    load_session_state,
    save_session_state,
)


class StreamlitStateAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "paper-state.json"
        self.store = RevisionedJsonStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_load_fills_defaults_without_losing_persisted_values(self):
        self.store.compare_and_swap(None, {"cash": 47.5, "watchlist": ["MSFT"]})
        session = {}
        state = load_session_state(
            self.store, session,
            {"cash": 50.0, "positions": {}, "watchlist": ["VUSA.L"]},
        )
        self.assertEqual(state, {
            "cash": 47.5, "positions": {}, "watchlist": ["MSFT"],
        })
        self.assertEqual(session[REVISION_SESSION_KEY], 1)

    def test_session_save_advances_only_its_own_revision(self):
        session = {}
        state = load_session_state(self.store, session, {"cash": 50.0})
        state["cash"] = 48.0
        revision = save_session_state(self.store, session, state)
        self.assertEqual(revision, 1)
        self.assertEqual(session[REVISION_SESSION_KEY], 1)
        self.assertEqual(self.store.read()[0]["cash"], 48.0)

    def test_two_sessions_cannot_overwrite_each_other(self):
        first_session, second_session = {}, {}
        first = load_session_state(self.store, first_session, {"cash": 50.0})
        second = load_session_state(self.store, second_session, {"cash": 50.0})
        first["cash"] = 46.0
        save_session_state(self.store, first_session, first)
        second["cash"] = 41.0
        with self.assertRaises(ConcurrentStateUpdate):
            save_session_state(self.store, second_session, second)
        self.assertEqual(self.store.read()[0]["cash"], 46.0)
        self.assertIsNone(second_session[REVISION_SESSION_KEY])

    def test_conflict_preserves_file_bytes_and_stale_session_revision(self):
        self.store.compare_and_swap(None, {"cash": 50.0, "trades": []})
        first_session, second_session = {}, {}
        first = load_session_state(self.store, first_session, {})
        second = load_session_state(self.store, second_session, {})
        first["cash"] = 48.0
        save_session_state(self.store, first_session, first)
        committed_bytes = self.path.read_bytes()

        second["cash"] = 40.0
        with self.assertRaises(ConcurrentStateUpdate):
            save_session_state(self.store, second_session, second)

        self.assertEqual(self.path.read_bytes(), committed_bytes)
        self.assertEqual(self.store.read()[0]["cash"], 48.0)
        self.assertEqual(second_session[REVISION_SESSION_KEY], 1)

    def test_nested_defaults_are_isolated_between_browser_sessions(self):
        defaults = {"cash": 50.0, "positions": {}, "watchlist": ["MSFT"]}
        first = load_session_state(self.store, {}, defaults)
        second = load_session_state(self.store, {}, defaults)
        first["watchlist"].append("AAPL")
        first["positions"]["MSFT"] = {"quantity": 1.0}
        self.assertEqual(second["watchlist"], ["MSFT"])
        self.assertEqual(second["positions"], {})
        self.assertEqual(defaults["watchlist"], ["MSFT"])

    def test_save_without_session_load_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "has not been loaded"):
            save_session_state(self.store, {}, {"cash": 45.0})
        self.assertFalse(self.path.exists())

    def test_legacy_state_migrates_through_session_adapter(self):
        self.path.write_text('{"cash": 50.0}', encoding="utf-8")
        session = {}
        state = load_session_state(self.store, session, {"cash": 25.0, "positions": {}})
        self.assertEqual(state, {"cash": 50.0, "positions": {}})
        state["cash"] = 49.0
        self.assertEqual(save_session_state(self.store, session, state), 1)
        self.assertEqual(self.store.read()[0], state)


if __name__ == "__main__":
    unittest.main()
