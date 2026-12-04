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


class SessionRevisionAcknowledgementUnknown(OSError):
    """Disk CAS committed, but this browser session could not record its revision."""

    def __init__(self, revision: int):
        self.revision = revision
        super().__init__(
            f"Paper state revision {revision} was committed, but the browser "
            "session could not record the new revision; reload before retrying."
        )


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
    """Compare-and-swap using this browser session's last loaded revision.

    A stale save raises ConcurrentStateUpdate and deliberately leaves the
    session revision unchanged; callers must reload and reconcile, never retry
    the old snapshot against a newer account revision.
    """
    expected_revision = session_state.get(REVISION_SESSION_KEY, _MISSING)
    if expected_revision is _MISSING:
        raise RuntimeError(
            "Paper state has not been loaded in this session; refusing an unversioned save."
        )
    next_revision = store.compare_and_swap(expected_revision, state)
    try:
        session_state[REVISION_SESSION_KEY] = next_revision
    except Exception as exc:
        raise SessionRevisionAcknowledgementUnknown(next_revision) from exc
    return next_revision
