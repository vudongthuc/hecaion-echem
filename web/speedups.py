"""Only in the browser version (see build.py): work that Streamlit repeats at every run and that is slow in
WebAssembly."""
import importlib
import json
import os
import sys
from collections.abc import Mapping
from importlib.machinery import PathFinder

import js


class _Packs:
    """Modules that are not in the first download: fetch their pack when one of them is imported before it came."""

    def __init__(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hecaion_packs.json")) as fh:
            self.pack_of = {m: p for p, names in json.load(fh).items() for m in names}
        self.seen = set()

    def find_spec(self, name, path=None, target=None):
        pack = self.pack_of.get(name)
        if pack is None:
            return None
        if pack not in self.seen:
            js.hecaionNeed(pack)
            importlib.invalidate_caches()
            self.seen.add(pack)
        return PathFinder.find_spec(name, path, target)

    def invalidate_caches(self):
        pass


if not any(type(f).__name__ == "_Packs" for f in sys.meta_path):
    sys.meta_path.insert(0, _Packs())


def need(pack):
    """Have the files of a pack in place ("samples": sample_data/)."""
    js.hecaionNeed(pack)

from streamlit.runtime import app_session
from streamlit.runtime.scriptrunner import script_runner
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


LIGHT = ("", "home", "data", "about")  # pages that need nothing but the first download


def _is_light(self, rerun):
    info = self._pages_manager.get_pages().get(rerun.page_script_hash) or {}
    page = info["url_pathname"] if "url_pathname" in info else rerun.page_name
    if (page or "").strip("/") not in LIGHT:
        return False
    for w in (rerun.widget_states.widgets if rerun.widget_states else ()):
        if w.trigger_value or w.file_uploader_state_value.uploaded_file_info:  # a button pressed, a file given
            return False
    return True


_run_script = script_runner.ScriptRunner._run_script


async def _run_when_ready(self, rerun_data):
    """Pages with an analysis wait for the pack "tools"; the page shows how far it is (index.html)."""
    if not js.hecaionOpen() and not _is_light(self, rerun_data):
        await js.hecaionGate()
    return await _run_script(self, rerun_data)


script_runner.ScriptRunner._run_script = _run_when_ready
