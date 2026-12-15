"""Only in the browser version (see build.py): work that Streamlit repeats at every run and that is slow in
WebAssembly."""
from collections.abc import Mapping

import js
from streamlit.runtime import app_session
from streamlit.runtime.state import safe_session_state as sss
from streamlit.watcher import local_sources_watcher as lsw


class _Lookup(Mapping):
    """The session state as widgets read it ("is this key set?"), without copying all of it for every widget."""

    def __init__(self, state):
        self._state = state

    def __getitem__(self, key):
        return self._state[key]

    def __iter__(self):
        return iter(self._state.filtered_state)

    def __len__(self):
        return len(self._state.filtered_state)

    def __repr__(self):
        return repr(self._state.filtered_state)


def _filtered_state(self):
    with self._lock:
        return _Lookup(self._state)


sss.SafeSessionState.filtered_state = property(_filtered_state)
lsw.LocalSourcesWatcher.update_watched_modules = lambda self: None  # no source files that could change


_flush = app_session.AppSession.flush_browser_queue


def _together(messages):
    js.hecaionHold(True)
    try:
        yield from messages
    finally:
        js.hecaionHold(False)


def _flush_together(self):
    """The parts of one run of the page, sent to the browser in one go (see worker_head.js)."""
    messages = _flush(self)
    return _together(messages) if len(messages) > 1 else messages


app_session.AppSession.flush_browser_queue = _flush_together
