"""Streamlit-session adapter for the research-only revisioned paper store.

The research dashboard uses this adapter to retain each browser session's
loaded revision. Stale writes fail closed instead of being replayed or merged.
The adapter is covered by isolated tests and does not enable broker connectivity.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, MutableMapping

from research.revisioned_json_store import RevisionedJsonStore

REVISION_SESSION_KEY = "_safetrade_paper_state_revision"
_MISSING = object()


def load_session_state(
    store: RevisionedJsonStore,
    session_state: MutableMapping[str, Any],
    defaults: dict[str, Any],
) -> dict[str, Any]:
    """Load the latest persisted state, fill missing defaults, and pin revision."""
    state, revision = store.read()
    merged = deepcopy(defaults)
    merged.update(state)
    session_state[REVISION_SESSION_KEY] = revision
    return merged


def save_session_state(
    store: RevisionedJsonStore,
    session_state: MutableMapping[str, Any],
    state: dict[str, Any],
) -> int:
    """Compare-and-swap using this browser session's last loaded revision."""
    expected_revision = session_state.get(REVISION_SESSION_KEY, _MISSING)
    if expected_revision is _MISSING:
        raise RuntimeError(
            "Paper state has not been loaded in this session; refusing an unversioned save."
        )
    next_revision = store.compare_and_swap(expected_revision, state)
    session_state[REVISION_SESSION_KEY] = next_revision
    return next_revision
