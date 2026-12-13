"""Vietnamese ⇄ English user interface.

The Vietnamese text written in the code is the source language. When English is selected, `tr()` translates
each string at render time using the dictionary in ``ui/i18n_en.py`` (exact phrases, then f-string templates,
then known phrases found inside longer text).

Pages import ``from ui.i18n import st``: a thin proxy around Streamlit that translates labels, help texts,
messages, option labels, table headers/cells and Plotly titles/legends on the way out. Values returned by
widgets and the keys of internal data stay Vietnamese, so the analysis code does not change with the language.
"""
from __future__ import annotations

import functools
import os
import re
from typing import Any, Dict, List, Tuple

import pandas as pd
import streamlit as _st

from ui.i18n_en import EN, EN_TEMPLATES

LANGS = {"vi": "Tiếng Việt", "en": "English"}
DEFAULT_LANG = os.environ.get("ECHEM_LANG", "en") if os.environ.get("ECHEM_LANG", "en") in LANGS else "en"
VI_CHARS = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


# --------------------------------------------------------------------------------------
# Language state
# --------------------------------------------------------------------------------------
def lang() -> str:
    try:
        v = _st.session_state.get("lang", DEFAULT_LANG)
    except Exception:  # outside a Streamlit run
        return DEFAULT_LANG
    return v if v in LANGS else DEFAULT_LANG


def is_en() -> bool:
    return lang() == "en"


def L(vi: str, en: str) -> str:
    """Inline bilingual text (for long paragraphs that are easier to keep side by side)."""
    return en if is_en() else vi


# keys of file uploaders: their value cannot be written through the Session State API (Streamlit raises an error)
_NO_RESTORE = set()


def _keep_widget_values():
    """Radios, sliders and option widgets get a new identity when their label changes. Writing each value back
    through the Session State API lets the re-labelled widget pick it up instead of resetting to the default."""
    ss = _st.session_state
    for k in list(ss.keys()):
        if k == "lang" or k in _NO_RESTORE:
            continue
        try:
            v = ss[k]
        except Exception:
            continue
        if isinstance(v, bool) or v is None or not isinstance(v, (str, int, float, tuple, list)):
            continue
        if isinstance(v, list) and any(not isinstance(x, (str, int, float)) for x in v):
            continue
        try:
            ss[k] = v
        except Exception:
            pass


def init_lang():
    """Language of a new session: from the URL (?lang=vi) or the default (English). Call it before any text is
    built."""
    ss = _st.session_state
    if "lang" not in ss:
        q = _st.query_params.get("lang")
        ss["lang"] = q if q in LANGS else DEFAULT_LANG
    return ss


def language_selector(where=None, compact: bool = False):
    """Language switch (sidebar by default); the choice is kept in the session and in the URL (?lang=vi) so a
    reload keeps it. compact: "VI / EN" without a label (top bar)."""
    ss = init_lang()
    (where or _st.sidebar).radio(":material/language: Ngôn ngữ / Language", list(LANGS),
                                 index=list(LANGS).index(DEFAULT_LANG),  # shown while the first run loads
                                 format_func=(lambda k: k.upper()) if compact else LANGS.get,
                                 key="lang", horizontal=True, on_change=_keep_widget_values,
                                 label_visibility="collapsed" if compact else "visible",
                                 help="Ngôn ngữ / Language" if compact else None)
    return ss["lang"]


def sync_lang_url():
    """Put ?lang=.. in the URL. Call it after st.navigation(): switching page rewrites the URL without the query
    string, so the parameter is written again on every run."""
    cur = lang()
    if cur == DEFAULT_LANG:
        if "lang" in _st.query_params:
            del _st.query_params["lang"]
    else:
        _st.query_params["lang"] = cur


# --------------------------------------------------------------------------------------
# Translation of strings
# --------------------------------------------------------------------------------------
def _compile_template(tpl: str):
    parts = re.split(r"(\{\{|\}\}|\{\})", tpl)
    rx, lit, n = "", "", 0
    for p in parts:
        if p == "{{":
            rx, lit = rx + re.escape("{"), lit + "{"
        elif p == "}}":
            rx, lit = rx + re.escape("}"), lit + "}"
        elif p == "{}":
            rx, n = rx + "(.*?)", n + 1
        else:
            rx, lit = rx + re.escape(p), lit + p
    return re.compile(rx, re.S), lit, n


def _build_templates():
    out = []
    for vi, en in EN_TEMPLATES.items():
        rx, lit, n = _compile_template(vi)
        out.append((len(lit), rx, en, bool(VI_CHARS.search(lit))))
    out.sort(key=lambda x: -x[0])
    return [(rx, en) for _, rx, en, _ in out], [(rx, en) for _, rx, en, has_vi in out if not has_vi]


_TEMPLATES, _ASCII_TEMPLATES = _build_templates()


def _phrase_regex(keys: List[str]):
    keys = sorted(set(keys), key=len, reverse=True)
    alts = []
    for k in keys:
        a = re.escape(k)
        if re.match(r"\w", k[0]):
            a = r"(?<!\w)" + a
        if re.match(r"\w", k[-1]):
            a = a + r"(?!\w)"
        alts.append(a)
    return re.compile("|".join(alts)) if alts else None


# phrases that may appear inside longer runtime strings (dataset labels, legend names, error messages...)
_PHRASES_VI = _phrase_regex([k for k in EN if 2 <= len(k) <= 80 and VI_CHARS.search(k)
                             or (len(k) >= 4 and k.isalpha() and k in ("Anot", "Catot"))])
_PHRASES_ASCII = _phrase_regex(["Anot", "Catot"])


@functools.lru_cache(maxsize=50000)
def _en(s: str) -> str:
    hit = EN.get(s)
    if hit is not None:
        return hit
    core = s.strip()
    if core != s and core in EN:
        i = s.index(core)
        return s[:i] + EN[core] + s[i + len(core):]
    has_vi = bool(VI_CHARS.search(s))
    for rx, en in (_TEMPLATES if has_vi else _ASCII_TEMPLATES):
        m = rx.fullmatch(s)
        if m:
            try:
                return en.format(*[_en(g) for g in m.groups()])
            except (IndexError, KeyError, ValueError):
                break
    rx = _PHRASES_VI if has_vi else _PHRASES_ASCII
    if rx is not None:
        return rx.sub(lambda m: EN.get(m.group(0), m.group(0)), s)
    return s


def tr(s: Any) -> Any:
    """Translate a UI string to the current language (no-op for Vietnamese and for non-strings)."""
    if not isinstance(s, str) or not s or not is_en():
        return s
    return _en(s)


def tr_list(xs):
    return [tr(x) for x in xs] if isinstance(xs, (list, tuple)) else xs


def _dedupe(names: List[Any]) -> List[Any]:
    seen: Dict[Any, int] = {}
    out = []
    for n in names:
        if n in seen:
            seen[n] += 1
            n = f"{n} ({seen[n]})"
        else:
            seen[n] = 1
        out.append(n)
    return out


def tr_df(df: Any) -> Any:
    """Copy of a DataFrame with translated column names, index labels and text cells."""
    if not is_en() or not isinstance(df, pd.DataFrame):
        return df
    out = df.copy()
    out.columns = _dedupe([tr(c) if isinstance(c, str) else c for c in df.columns])
    if out.index.dtype == object:
        out.index = [tr(i) if isinstance(i, str) else i for i in out.index]
    for i, c in enumerate(out.columns):
        col = out.iloc[:, i]
        if col.dtype == object:
            out.iloc[:, i] = col.map(lambda v: tr(v) if isinstance(v, str) else v)
    return out


def tr_column_config(cc: Any) -> Any:
    if not is_en() or not isinstance(cc, dict):
        return cc
    out = {}
    for k, v in cc.items():
        if isinstance(v, dict):
            v = dict(v)
            for f in ("label", "help"):
                if isinstance(v.get(f), str):
                    v[f] = tr(v[f])
        elif isinstance(v, str):
            v = tr(v)
        out[tr(k) if isinstance(k, str) else k] = v
    return out


def _tt(obj):
    """Translate the `.text` of a Plotly title-like object in place."""
    try:
        if obj is not None and obj.text:
            obj.text = tr(obj.text)
    except Exception:
        pass


def tr_fig(fig: Any) -> Any:
    """Translate titles, legend names, annotations and hover templates of a Plotly figure (in place)."""
    if not is_en() or fig is None or not hasattr(fig, "layout"):
        return fig
    try:
        lay = fig.layout
        _tt(lay.title)
        for ax in list(fig.select_xaxes()) + list(fig.select_yaxes()):
            _tt(ax.title)
        _tt(lay.legend.title)
        _tt(lay.coloraxis.colorbar.title)
        for ann in lay.annotations or ():
            if ann.text:
                ann.text = tr(ann.text)
        for t in fig.data:
            own = isinstance(t.meta, dict) and t.meta.get("own")  # a name typed by the user stays as it is
            if getattr(t, "name", None) and not own:
                t.name = tr(t.name)
            if getattr(t, "hovertemplate", None):
                t.hovertemplate = tr(t.hovertemplate)
            for path in ("colorbar", "marker.colorbar", "legendgrouptitle"):
                o = t
                try:
                    for p in path.split("."):
                        o = getattr(o, p)
                except AttributeError:
                    continue
                _tt(getattr(o, "title", None) if path != "legendgrouptitle" else o)
    except Exception:  # never break a plot because of translation
        pass
    return fig


def _tr_json(x):
    if isinstance(x, str):
        return tr(x)
    if isinstance(x, dict):
        return {k: _tr_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_tr_json(v) for v in x]
    return x


# --------------------------------------------------------------------------------------
# Streamlit proxy
# --------------------------------------------------------------------------------------
_TEXT_FIRST = {
    "title", "header", "subheader", "markdown", "caption", "text", "info", "warning", "error", "success", "toast",
    "button", "download_button", "link_button", "form_submit_button", "checkbox", "toggle", "radio", "selectbox",
    "multiselect", "slider", "select_slider", "number_input", "text_input", "text_area", "date_input",
    "time_input", "file_uploader", "color_picker", "camera_input", "expander", "popover", "metric", "spinner",
    "status", "pills", "segmented_control",
}
_TEXT_KW = ("label", "body", "help", "placeholder", "text")
_OPTION_WIDGETS = {"radio", "selectbox", "multiselect", "select_slider", "pills", "segmented_control"}
_CONTAINERS = {"columns", "tabs", "container", "empty", "expander", "popover", "form", "status", "chat_message"}
_DATA = {"dataframe", "table", "data_editor", "write", "plotly_chart", "json", "progress", "page_link"}
_HANDLED = _TEXT_FIRST | _OPTION_WIDGETS | _CONTAINERS | _DATA


def _wrap_format_func(ff):
    ff = ff or str
    return lambda x: tr(str(ff(x)))


def _translate_args(name: str, args: List[Any], kw: Dict[str, Any]):
    if name in _TEXT_FIRST and args and isinstance(args[0], str):
        args[0] = tr(args[0])
    for k in _TEXT_KW:
        if isinstance(kw.get(k), str):
            kw[k] = tr(kw[k])
    if name in _OPTION_WIDGETS:
        kw["format_func"] = _wrap_format_func(kw.get("format_func"))
        if "captions" in kw:
            kw["captions"] = tr_list(kw["captions"])
    if name == "tabs" and args:
        args[0] = tr_list(args[0])
    elif name == "metric":
        for i in (1, 2):
            if len(args) > i and isinstance(args[i], str):
                args[i] = tr(args[i])
        for k in ("value", "delta"):
            if isinstance(kw.get(k), str):
                kw[k] = tr(kw[k])
    elif name in ("dataframe", "table"):
        if args:
            args[0] = tr_df(args[0])
        if "data" in kw:
            kw["data"] = tr_df(kw["data"])
        if "column_config" in kw:
            kw["column_config"] = tr_column_config(kw["column_config"])
        if "column_order" in kw:
            kw["column_order"] = tr_list(kw["column_order"])
    elif name == "write":
        args[:] = [tr(a) if isinstance(a, str) else tr_df(a) if isinstance(a, pd.DataFrame)
                   else tr_fig(a) if hasattr(a, "layout") else a for a in args]
    elif name == "plotly_chart":
        if args:
            tr_fig(args[0])
        if "figure_or_data" in kw:
            tr_fig(kw["figure_or_data"])
    elif name == "json" and args:
        args[0] = _tr_json(args[0])
    return args, kw


def _data_editor(fn, args, kw):
    """Show translated headers/cells, give the caller back the original (Vietnamese) ones."""
    data = args[0] if args else kw.get("data")
    if not is_en() or not isinstance(data, pd.DataFrame):
        return fn(*args, **kw)
    cols = list(data.columns)
    en_cols = _dedupe([tr(c) if isinstance(c, str) else c for c in cols])
    back_cols = dict(zip(en_cols, cols))
    shown = data.copy()
    shown.columns = en_cols
    back_vals = {}
    for c_vi, c_en in zip(cols, en_cols):
        if shown[c_en].dtype == object:
            fwd = {v: tr(v) for v in shown[c_en].dropna().unique() if isinstance(v, str) and tr(v) != v}
            if fwd:
                shown[c_en] = shown[c_en].map(lambda v, f=fwd: f.get(v, v) if isinstance(v, str) else v)
                back_vals[c_vi] = {e: v for v, e in fwd.items()}
    if args:
        args[0] = shown
    else:
        kw["data"] = shown
    if "column_config" in kw:
        kw["column_config"] = tr_column_config(kw["column_config"])
    for k in ("disabled", "column_order"):
        if isinstance(kw.get(k), (list, tuple)):
            kw[k] = tr_list(kw[k])
    res = fn(*args, **kw)
    if isinstance(res, pd.DataFrame):
        res = res.rename(columns=back_cols)
        for c, bv in back_vals.items():
            if c in res:
                res[c] = res[c].map(lambda v, b=bv: b.get(v, v) if isinstance(v, str) else v)
    return res


def _wrap_result(res):
    if isinstance(res, (list, tuple)):
        return [_Proxy(r) for r in res]
    return _Proxy(res) if res is not None else res


class _Proxy:
    """Wraps the streamlit module or a DeltaGenerator; every text-bearing call is translated."""

    __slots__ = ("_obj",)

    def __init__(self, obj):
        object.__setattr__(self, "_obj", obj)

    def __getattr__(self, name):
        attr = getattr(self._obj, name)
        if name == "sidebar":
            return _Proxy(attr)
        if name not in _HANDLED or not callable(attr):
            return attr

        def call(*args, **kw):
            args = list(args)
            if name == "data_editor":
                return _data_editor(attr, args, kw)
            if name == "file_uploader" and kw.get("key"):
                _NO_RESTORE.add(kw["key"])
            if is_en():
                args, kw = _translate_args(name, args, kw)
            res = attr(*args, **kw)
            return _wrap_result(res) if name in _CONTAINERS else res

        return call

    def __setattr__(self, name, value):
        setattr(self._obj, name, value)

    def __enter__(self):
        self._obj.__enter__()
        return self

    def __exit__(self, *exc):
        return self._obj.__exit__(*exc)

    def __iter__(self):
        return iter(self._obj)

    def __getitem__(self, item):
        return self._obj[item]


st = _Proxy(_st)
