"""Shared Streamlit helpers: session state, plot style, dataset pickers, figures, downloads."""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import re
import time
import zipfile
from collections import Counter
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import qualitative

from echem import drt as edrt
from echem import samples
from echem.io import KINDS, Dataset
from echem.plotting import DEFAULT_STYLE, SEQUENTIAL, color_scale, place_legend, plotly_config
from ui.i18n import L, is_en, st, tr, tr_df, tr_fig

FONTS = ["Arial", "Helvetica", "Times New Roman", "Calibri", "Courier New"]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_NAME = "Hecaion"
LOGO = os.path.join(ROOT, "assets", "hecaion_logo.svg")
ICON = os.path.join(ROOT, "assets", "hecaion_icon.svg")
CREDIT = "Developed by **Dr. Vu Dong Thuc**"
# url_path of every page in app.py (the theme choice is stored per path by Streamlit)
PAGE_PATHS = ["home", "data", "about", "eis", "cv", "lsv", "tafel", "gcd", "gitt", "tplus", "state"]


# UI font: a light sans-serif (Helvetica Neue on macOS/iOS, Arial on Windows) for all text, except icons, formulas,
# code, the line drawings, the monospaced labels and the Plotly figures (those use the plot-style font).
_FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif"
_CSS = f"""
[data-testid='stHeaderLogo'], [data-testid='stSidebarLogo'] {{ height: 2.25rem; min-width: 7.25rem; }}
body, body *:not([data-testid='stIconMaterial']):not([translate='no']):not(.katex):not(.katex *):not(code):not(code *):not(pre):not(pre *):not(.js-plotly-plot *):not(svg *):not(.ele-eyebrow):not(.ele-eyebrow *):not(.ele-code):not(.ele-num):not(.ele-meta):not(.ele-meta *):not(.ele-caption):not(.ele-step-n):not(.ele-foot-h):not(.ele-mono):not(.ele-mono *):not(.ele-index .n) {{
  font-family: {_FONT} !important; }}
h1, h2, h3, h4, h5, h6 {{ font-weight: 500 !important; letter-spacing: -0.005em; }}
.st-key-hecaion_theme_js, .st-key-hecaion_hidden {{ display: none !important; }}
.st-key-page_header {{ flex-wrap: nowrap !important; }}
.st-key-page_header > .stElementContainer:first-child {{ flex: 0 1 auto !important; min-width: 0; }}
"""


def brand():
    """Logo in the top-left corner (left of the navigation), UI font and the page styles (ui/layout.py)."""
    from ui import layout
    st.logo(LOGO, size="large")
    # Streamlit's largest logo is 32 px high; 36 px still fits the 60 px header and reads better. The minimum width
    # (36 px × the 206:64 shape of the file) keeps the navigation from squeezing it
    st.html(f"<style>{_CSS}{layout.CSS}</style>")


# --------------------------------------------------------------------------------------
# Light / dark mode
# --------------------------------------------------------------------------------------
# Streamlit (1.50) has no Python call to change the theme; viewers change it in ⋮ → Settings. The button below
# performs those same clicks in the page (hidden from view), so the choice is Streamlit's own: per browser, kept
# across visits, no page reload and no loss of the workspace.
_THEME_JS = r"""
<script>
(async () => {
  const target = "__TARGET__";
  const doc = window.parent.document;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const waitFor = async (fn, t = 3000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < t) { const v = fn(); if (v) return v; await sleep(25); }
    return null;
  };
  const hide = doc.createElement("style");
  hide.textContent = "[data-testid='stMainMenuPopover'],[data-baseweb='modal'],[role='dialog'],"
    + "[data-baseweb='popover'],[data-baseweb='layer']{opacity:0 !important;}";
  doc.head.appendChild(hide);
  try {
    const menu = doc.querySelector("[data-testid='stMainMenu'] button");
    if (!menu) return;
    menu.click();
    const item = await waitFor(() => [...doc.querySelectorAll("[data-testid='stMainMenuList'] [role=option]")]
      .find((e) => e.innerText.trim().startsWith("Settings")));
    if (!item) return;
    item.click();
    const input = await waitFor(() => doc.querySelector("[role=dialog] [data-testid='stSelectbox'] input[role=combobox]"));
    if (!input) return;
    // the dialog's theme list opens with ArrowDown, but only once the dialog has settled: retry a few times
    const findOpt = () => [...doc.querySelectorAll("[role=option]")].find((o) => o.innerText.trim() === target);
    let opt = null;
    for (let i = 0; i < 15 && !opt; i++) {
      input.focus();
      input.dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowDown", code: "ArrowDown", keyCode: 40, bubbles: true}));
      opt = await waitFor(findOpt, 150);
    }
    if (opt) {
      opt.click();
      // Streamlit remembers the theme per URL path; store the choice for every page of the app
      const pages = __PAGES__;
      const segs = window.parent.location.pathname.split("/");
      const base = pages.includes(segs[segs.length - 1]) ? segs.slice(0, -1).join("/") : segs.join("/").replace(/\/$/, "");
      try {
        for (const pg of pages) window.parent.localStorage.setItem(`stActiveTheme-${base}/${pg}-v1`, JSON.stringify({name: target}));
      } catch (e) {}
    }
    await sleep(80);
  } finally {
    const close = doc.querySelector("[role=dialog] button[aria-label=Close]");
    if (close) close.click();
    await sleep(150);
    hide.remove();
  }
})();
</script>
<!-- __NONCE__ -->
"""


def _request_theme(target: str):
    st.session_state["theme_req"] = target
    st.session_state["theme_nonce"] = st.session_state.get("theme_nonce", 0) + 1


def theme_toggle(where):
    """One button: moon → switch to dark mode, sun → switch to light mode."""
    import streamlit.components.v1 as components

    req = st.session_state.pop("theme_req", None)
    cur = req or getattr(st.context.theme, "type", None) or "light"
    target = "light" if cur == "dark" else "dark"
    where.button("", icon=":material/dark_mode:" if target == "dark" else ":material/light_mode:",
                 help=tr("Chuyển sang giao diện tối") if target == "dark" else tr("Chuyển sang giao diện sáng"),
                 key="theme_btn", on_click=_request_theme, args=(target,))
    if req:
        js = _THEME_JS.replace("__TARGET__", "Dark" if req == "dark" else "Light").replace(
            "__PAGES__", json.dumps([""] + PAGE_PATHS))
        with where.container(key="hecaion_theme_js"):
            components.html(js.replace("__NONCE__", str(st.session_state.get("theme_nonce", 0))), height=0)


# --------------------------------------------------------------------------------------
# Deployment settings (environment variables, or Streamlit secrets on Streamlit Community Cloud)
# --------------------------------------------------------------------------------------
def setting(name: str, default: str = "") -> str:
    v = os.environ.get(name)
    if v is None:
        try:
            v = st.secrets.get(name)
        except Exception:  # no secrets file
            v = None
    return default if v is None else str(v)


def check_password() -> bool:
    """Optional simple gate: set APP_PASSWORD (env var or secret) to require a shared group password."""
    pw = setting("APP_PASSWORD", "")
    if not pw or st.session_state.get("authed"):
        return True
    st.image(LOGO, width=260)
    st.subheader("Đăng nhập")
    st.caption("App này được bảo vệ bằng mật khẩu của nhóm.")
    with st.form("login", width=420):
        typed = st.text_input("Mật khẩu", type="password")
        ok = st.form_submit_button("Vào app", type="primary", icon=":material/login:")
    if ok:
        if hmac.compare_digest(typed.encode("utf-8"), pw.encode("utf-8")):
            st.session_state["authed"] = True
            st.rerun()
        st.error("Sai mật khẩu.")
    st.caption(CREDIT)
    return False


# --------------------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------------------
# Web app: every visitor (browser tab) has its own workspace in the memory of that session only. Nothing is written
# to the server's disk and nothing is kept for the next visit: users download their results (CSV, images) or the
# whole workspace (.zip) and open it again later with the "Mở" button.
def init_state():
    st.session_state.setdefault("datasets", {})
    st.session_state.setdefault("style", dict(DEFAULT_STYLE))
    st.session_state.setdefault("shared", {})
    st.session_state.setdefault("ref_electrode", "Li/Li⁺")
    _take_figsize_event()


def all_datasets() -> Dict[str, Dataset]:
    return st.session_state["datasets"]


def datasets(kind: Optional[str] = None) -> Dict[str, Dataset]:
    d = st.session_state["datasets"]
    return {k: v for k, v in d.items() if kind is None or v.kind == kind}


def unique_key(name: str) -> str:
    keys = st.session_state["datasets"].keys()
    if name not in keys:
        return name
    k = 2
    while f"{name} ({k})" in keys:
        k += 1
    return f"{name} ({k})"


def add_dataset(ds: Dataset) -> str:
    key = unique_key(ds.name)
    ds.name = key
    st.session_state["datasets"][key] = ds
    return key


def load_demo():
    for item in samples.all_demo():
        add_dataset(Dataset(item["name"], item["kind"], item["df"], dict(item["meta"], demo=True)))


def is_demo(ds: Dataset) -> bool:
    """A dataset of the example workspace (older saved workspaces only carry the mark default_for)."""
    return bool(ds.meta.get("demo") or ds.meta.get("default_for"))


def S() -> Dict:
    return st.session_state["style"]


def ref_label() -> str:
    r = st.session_state.get("ref_electrode", "").strip()
    return f" vs. {r}" if r else ""


def potential_title() -> str:
    return L("Điện thế", "Potential") + f" (V{ref_label()})"


def voltage_title() -> str:
    return L("Điện áp (V)", "Voltage (V)")


def time_title(unit: str = "h") -> str:
    return L("Thời gian", "Time") + f" ({unit})"


def current_title(unit: str = "mA") -> str:
    """Axis title of a current in any of the units used here ("mA", "mA/cm²", "A/g" …)."""
    name = L("Mật độ dòng", "Current density") if "/" in unit else L("Dòng điện", "Current")
    return f"{name} ({unit.replace('/cm²', ' cm⁻²').replace('/g', ' g⁻¹')})"


def capacity_title(unit: str) -> str:
    name = L("Dung lượng riêng", "Specific capacity") if "g⁻¹" in unit else \
        L("Dung lượng theo diện tích", "Areal capacity") if "cm⁻²" in unit else L("Dung lượng", "Capacity")
    return f"{name} ({unit})"


# --------------------------------------------------------------------------------------
# Widgets
# --------------------------------------------------------------------------------------
def page_header(title: str, topic: Optional[str] = None):
    """Page title followed by a help button that opens the theory behind the measurement (ui/theory.py). The pages
    themselves use ui/layout.py (page_intro, tool_intro), which add an eyebrow line and a lead paragraph."""
    if not topic:
        st.title(title)
        return
    row = st.container(horizontal=True, vertical_alignment="center", gap="small", key="page_header")
    row.title(title, width="content")
    if row.button("", icon=":material/help:", key=f"theory_btn_{topic}", type="tertiary",
                  help="Lý thuyết của phép đo"):
        _theory_dialog(title, topic)


def _theory_dialog(title: str, topic: str):
    from ui import theory

    @st.dialog(f"{tr('Lý thuyết')} · {tr(title)}", width="large")
    def _show():
        secs = theory.sections(topic)
        if len(secs) == 1:
            st.markdown(secs[0][1])
        else:
            for tab, (_, body) in zip(st.tabs([t for t, _ in secs]), secs):
                with tab:
                    st.markdown(body)
        refs = theory.references(topic)
        if refs:
            st.caption(f"**{tr('Tham khảo')}:** {refs}")

    _show()


# --------------------------------------------------------------------------------------
# Axis settings of the figures (range, tick step, minor ticks, linear/log, number format)
# --------------------------------------------------------------------------------------
_AX_RX = re.compile(r"[xy]axis\d*$")
_SCALES = {"auto": "Mặc định", "linear": "Tuyến tính", "log": "Log"}
_FORMATS = {"auto": "Tự động", "dec": "Thập phân (0.25)", "sci": "Khoa học (2.5e-1)", "pow": "Lũy thừa (10ⁿ)"}
_LOG_STEPS = {"auto": "Tự động", "1": "Mỗi decade", "2": "2 decade", "3": "3 decade", "D2": "1, 2, 5",
              "D1": "1, 2, 3 … 9"}
_MINOR = [0, 2, 4, 5, 10]


def _nice_step(x: float) -> float:
    if not np.isfinite(x) or x <= 0:
        return 1.0
    e = np.floor(np.log10(x))
    f = x / 10 ** e
    return float((1 if f < 1.5 else 2 if f < 3 else 5 if f < 7 else 10) * 10 ** e)


def _clean(x: float) -> float:
    return float(f"{x:.12g}")


def nice_bounds(vmin: float, vmax: float, log: bool = False):
    """Round data limits outwards to tidy numbers (decades for a log axis)."""
    if log:
        lo, hi = 10 ** np.floor(np.log10(vmin)), 10 ** np.ceil(np.log10(vmax))
        return _clean(lo), _clean(hi if hi > lo else lo * 10)
    if vmax <= vmin:
        pad = abs(vmin) * 0.1 or 1.0
        return _clean(vmin - pad), _clean(vmax + pad)
    st_ = _nice_step((vmax - vmin) / 5)
    return _clean(np.floor(vmin / st_) * st_), _clean(np.ceil(vmax / st_) * st_)


def _axis_ref(ax: str) -> str:
    return ax[0] + ax[5:]  # xaxis2 -> x2


def axis_info(fig) -> Dict[str, Dict]:
    """Numeric axes of a figure with their title, current type and data limits (axes that only mirror another
    one through `matches` are left out: they follow it)."""
    lay = fig.layout
    names = {k for k in lay.to_plotly_json() if _AX_RX.match(k)}
    vals: Dict[str, List[np.ndarray]] = {}
    for t in fig.data:
        for a in ("x", "y"):
            if a + "axis" not in t:
                continue
            ref = getattr(t, a + "axis", None) or a
            ax = a + "axis" + ref[1:]
            names.add(ax)
            arr = getattr(t, a, None)
            if arr is None:
                continue
            try:
                v = np.asarray(arr, dtype=float).ravel()
            except (TypeError, ValueError):
                vals.setdefault(ax, []).append(None)  # text / dates → not a numeric axis
                continue
            vals.setdefault(ax, []).append(v[np.isfinite(v)])
    locked = set()
    for ax in names:
        anchor = getattr(lay[ax], "scaleanchor", None)
        if anchor:
            locked |= {ax, anchor[0] + "axis" + anchor[1:]}
    out = {}
    for ax in sorted(names, key=lambda a: (a[0], int(a[5:] or 1))):
        la = lay[ax]
        if la.matches or la.visible is False or la.type in ("category", "multicategory", "date"):
            continue
        parts = vals.get(ax, [])
        if not parts or any(p is None for p in parts):
            continue
        v = np.concatenate(parts) if parts else np.array([])
        if not v.size:
            continue
        pos = v[v > 0]
        title = re.sub(r"<[^>]+>", "", (la.title.text or "") if la.title else "").strip()
        out[ax] = {"label": title, "type": "log" if la.type == "log" else "linear",
                   "vmin": float(v.min()), "vmax": float(v.max()),
                   "pmin": float(pos.min()) if pos.size else None, "pmax": float(pos.max()) if pos.size else None,
                   "nonpos": bool((v <= 0).any()), "reversed": la.autorange == "reversed",
                   "minor": bool(la.minor and la.minor.ticks),
                   "range": list(la.range) if la.range is not None else None, "locked": ax in locked}
    return out


def _default_bounds(inf: Dict, log: bool):
    rng = inf["range"]
    if rng and not log and inf["type"] == "linear":
        lo, hi = sorted(rng)
        return _clean(lo), _clean(hi)
    if rng and log and inf["type"] == "log":
        lo, hi = sorted(rng)
        return _clean(10 ** lo), _clean(10 ** hi)
    if log:
        if inf["pmin"] is None:
            return 0.1, 10.0
        return nice_bounds(inf["pmin"], inf["pmax"], log=True)
    return nice_bounds(inf["vmin"], inf["vmax"])


def apply_axis_settings(fig, info: Dict[str, Dict], cfg: Dict[str, Dict]):
    """Write the user's axis settings (cfg[axis] from the Trục popover) into the figure layout."""
    for ax, c in cfg.items():
        inf = info.get(ax)
        if not inf or not c:
            continue
        scale = c.get("scale", "auto")
        log = (scale == "log") or (scale == "auto" and inf["type"] == "log")
        upd: Dict = {}
        if scale in ("linear", "log"):
            upd["type"] = scale
        if not c.get("auto", True):
            lo, hi = c.get("lo"), c.get("hi")
            if lo is not None and hi is not None and lo != hi and (not log or (lo > 0 and hi > 0)):
                rng = [np.log10(lo), np.log10(hi)] if log else [lo, hi]
                if inf["reversed"] and rng[0] < rng[1]:
                    rng = rng[::-1]
                upd.update(range=[float(r) for r in rng], autorange=False)
        step = c.get("step") or 0
        if not log and step > 0:
            upd.update(tickmode="linear", tick0=0, dtick=float(step))
        lstep = c.get("logstep", "auto")
        if log and lstep != "auto":
            upd.update(tickmode="linear", dtick=int(lstep) if lstep.isdigit() else lstep)
            if lstep.isdigit():
                upd["tick0"] = 0
        minor = int(c.get("minor") or 0)
        if minor:
            mn: Dict = {"ticks": fig.layout[ax].ticks or "outside", "ticklen": 3, "showgrid": False}
            if log:
                mn["dtick"] = "D1"
            elif step > 0:
                mn.update(tick0=0, dtick=float(step) / minor)
            else:
                mn["nticks"] = minor
            upd["minor"] = mn
        elif log and inf.get("minor"):
            upd["minor"] = {"ticks": ""}
        fmt, dec = c.get("fmt", "auto"), int(c.get("dec", 2))
        if fmt == "dec":
            upd.update(tickformat=f".{dec}f", exponentformat="none")
        elif fmt == "sci":
            upd.update(tickformat=f".{dec}e")
        elif fmt == "pow":
            upd.update(tickformat="", exponentformat="power", showexponent="all")
        if upd:
            fig.update_layout({ax: upd})
    return fig


def log_ticks(fig):
    """Log axes as in print: a number at every decade and short minor ticks (2 … 9) between them, unless the axis is
    too short (Plotly then writes the numbers between the decades too) or too long for that."""
    for ax, inf in axis_info(fig).items():
        if inf["type"] != "log" or not inf["pmin"] or fig.layout[ax].dtick is not None:
            continue
        rng = inf["range"]
        decades = abs(rng[1] - rng[0]) if rng else np.log10(inf["pmax"] / inf["pmin"])
        if 1.3 <= decades <= 12:
            side = fig.layout[ax].ticks or "outside"
            every = 2 if decades > (5.5 if ax[0] == "x" else 8) else 1  # room for the numbers side by side
            fig.update_layout({ax: dict(tickmode="linear", tick0=0, dtick=every,
                                        minor=dict(ticks=side, ticklen=3, dtick="D1", showgrid=False))})
    return fig


def _seed(key: str, value):
    if key not in st.session_state:
        st.session_state[key] = value
    return key


def _reset_axes(fkey: str):
    st.session_state.get("axes_cfg", {}).pop(fkey, None)
    for k in [k for k in st.session_state.keys() if str(k).startswith(f"ax_{fkey}__")]:
        del st.session_state[k]


def _axis_controls(fig, fkey: str, bar=None):
    info = axis_info(fig)
    if not info:
        return
    store = st.session_state.setdefault("axes_cfg", {}).setdefault(fkey, {})
    if bar is None:
        bar = st.container(horizontal=True, horizontal_alignment="right")
    with bar.popover("Trục", icon=":material/tune:", help="Chỉnh trục: khoảng hiển thị, bước vạch chia, thang "
                     "tuyến tính / log, định dạng số"):
        axes = list(info)
        k = f"ax_{fkey}__"
        if st.session_state.get(k + "sel") not in axes:
            st.session_state[k + "sel"] = axes[0]

        def _name(a):
            ref = _axis_ref(a) if sum(b[0] == a[0] for b in axes) > 1 else a[0]
            lab = tr(info[a]["label"])
            return f"{ref} – {lab}" if lab else ref

        ax = st.selectbox("Trục", axes, format_func=_name, key=k + "sel")
        inf, c = info[ax], dict(store.get(ax, {}))
        k += ax + "_"
        scale = st.radio("Thang đo", list(_SCALES), format_func=_SCALES.get, horizontal=True,
                         key=_seed(k + "scale", c.get("scale", "auto")),
                         help="Mặc định: như đồ thị gốc. Log: các giá trị ≤ 0 không hiển thị.")
        log = scale == "log" or (scale == "auto" and inf["type"] == "log")
        auto = st.toggle("Khoảng tự động", key=_seed(k + "auto", c.get("auto", True)))
        lo = hi = None
        if not auto:
            d_lo, d_hi = _default_bounds(inf, log)
            if c.get("lo") is None or c.get("hi") is None or (log and min(c["lo"], c["hi"]) <= 0):
                # first time, or bounds typed for a linear axis: start from tidy limits of the data
                c["lo"], c["hi"] = d_lo, d_hi
                for b in ("lo", "hi"):
                    if k + b in st.session_state:
                        del st.session_state[k + b]
            c1, c2 = st.columns(2)
            lo = c1.number_input("Min", key=_seed(k + "lo", float(c["lo"])), format="%g", step=None)
            hi = c2.number_input("Max", key=_seed(k + "hi", float(c["hi"])), format="%g", step=None)
            if lo is None or hi is None:
                lo = hi = None
            elif log and (lo <= 0 or hi <= 0):
                st.caption(":material/warning: Thang log cần min và max > 0.")
            elif lo == hi:
                st.caption(":material/warning: Min và max phải khác nhau.")
        if inf["locked"]:
            st.caption("Đồ thị giữ tỉ lệ 1:1 giữa hai trục (Nyquist): khung trục giữ đúng kích thước, khoảng của một "
                       "trục được nới ra để giữ tỉ lệ.")
        step, lstep = c.get("step", 0.0), c.get("logstep", "auto")
        if log:
            lstep = st.selectbox("Vạch chia chính", list(_LOG_STEPS), format_func=_LOG_STEPS.get,
                                 key=_seed(k + "logstep", lstep))
            minor = 1 if st.toggle("Vạch phụ (2 … 9)", key=_seed(k + "minor_log", bool(c.get("minor", inf["minor"])))) else 0
        else:
            step = st.number_input("Bước vạch chia (0 = tự động)", min_value=0.0, key=_seed(k + "step", step),
                                   format="%g", step=None, help="Khoảng cách giữa hai vạch chia chính, theo đơn vị "
                                   "của trục. Ví dụ 0.5 → 0, 0.5, 1.0 …")
            minor = st.selectbox("Vạch phụ (số khoảng giữa hai vạch chính)", _MINOR,
                                 format_func=lambda m: "Không" if not m else str(m),
                                 key=_seed(k + "minor", c.get("minor", 0) if c.get("minor", 0) in _MINOR else 0))
        c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
        fmt = c1.selectbox("Định dạng số", list(_FORMATS), format_func=_FORMATS.get, key=_seed(k + "fmt",
                           c.get("fmt", "auto")))
        dec = c2.number_input("Số lẻ", 0, 8, key=_seed(k + "dec", int(c.get("dec", 2))),
                              disabled=fmt not in ("dec", "sci"), help="Số chữ số sau dấu thập phân")
        store[ax] = {"scale": scale, "auto": auto, "lo": lo if lo is not None else c.get("lo"),
                     "hi": hi if hi is not None else c.get("hi"), "step": float(step or 0), "logstep": lstep,
                     "minor": int(minor), "fmt": fmt, "dec": int(dec)}
        st.button("Đặt lại tất cả trục", icon=":material/restart_alt:", key=k + "reset", on_click=_reset_axes,
                  args=(fkey,), width="stretch")
    apply_axis_settings(fig, info, store)


# --------------------------------------------------------------------------------------
# Series: colours of lines and markers, line width, marker size (the "Chuỗi" popover above each plot)
# --------------------------------------------------------------------------------------
_SERIES_TYPES = ("scatter", "scattergl", "bar")
_MAX_SERIES = 60
_SERIES_COLS = [7, 1.2, 1.2]  # name, line colour, marker colour
_MODES = {"lines": "Đường", "markers": "Điểm", "lines+markers": "Đường + điểm"}


def _colorway(fig) -> List[str]:
    cw = fig.layout.colorway
    if not cw:
        try:
            cw = fig.layout.template.layout.colorway
        except AttributeError:
            cw = None
    return list(cw) if cw else list(qualitative.Plotly)


def _plain(s) -> str:
    return re.sub(r"<[^>]+>", "", str(s if s is not None else "")).strip()


def _trace_look(t, i: int, cw: List[str]) -> Optional[Dict]:
    """Current colours, line width, marker size and mode of one trace (None: nothing to edit)."""
    default = cw[i % len(cw)]
    mc = t.marker.color
    if t.type == "bar":
        marker = mc if isinstance(mc, str) else default if mc is None else None
        if marker is None:
            return None
        return {"index": i, "type": "bar", "base": "", "text": False, "fill": False, "line": None, "marker": marker,
                "lw": None, "ms": None}
    n = len(t.x) if t.x is not None else len(t.y) if t.y is not None else 0
    mode = t.mode or ("lines+markers" if n < 20 else "lines")
    base = "+".join(m for m in ("lines", "markers") if m in mode.split("+"))
    fill = bool(t.fill) and t.fill != "none"
    if not base and not fill:
        return None  # text labels only
    lc = t.line.color if isinstance(t.line.color, str) else default
    size = t.marker.size
    return {"index": i, "type": "scatter", "base": base, "text": "text" in mode.split("+"), "fill": fill, "line": lc,
            "marker": mc if isinstance(mc, str) else lc if mc is None else None,
            "lw": float(t.line.width) if t.line.width is not None else 2.0,
            "ms": 6.0 if size is None else float(size) if isinstance(size, (int, float)) else None}


def series_info(fig) -> List[Dict]:
    """Editable series of a figure. Traces sharing a legend group (e.g. charge and discharge of one cycle, |Z| and
    phase of one spectrum) form one series; each entry keeps the look of its first trace and lists all of them."""
    cw, seen, groups, out = _colorway(fig), Counter(), {}, []
    for i, t in enumerate(fig.data):
        if t.type not in _SERIES_TYPES or t.visible is False:
            continue
        look = _trace_look(t, i, cw)
        if look is None:
            continue
        name = _plain(t.name)
        gk = (name, str(t.legendgroup), look["type"]) if t.legendgroup else None
        if gk in groups:
            groups[gk]["members"].append(look)
            continue
        seen[name] += 1
        it = dict(look, id=f"{name}#{seen[name]}", name=name, members=[look])
        if gk:
            groups[gk] = it
        out.append(it)
    return out


def apply_series_settings(fig, info: List[Dict], cfg: Dict[str, Dict]):
    """Write the user's choices (cfg[series id] = {line, marker, lw, ms, mode}; cfg['__all__'] = {lw, ms}) into fig."""
    allc = cfg.get("__all__", {})
    for it in info:
        c = cfg.get(it["id"], {})
        if not c and not allc:
            continue
        for m in it["members"]:
            t = fig.data[m["index"]]
            if m["type"] == "bar":
                if c.get("marker"):
                    t.marker.color = c["marker"]
                continue
            mode = c.get("mode")
            if mode in _MODES and mode != m["base"]:
                t.mode = mode + ("+text" if m["text"] else "")
            if c.get("line") or c.get("marker"):
                # both colours written out, so that changing one never drags the other along
                t.line.color = c.get("line") or m["line"]
                if m["marker"] is not None:
                    t.marker.color = c.get("marker") or m["marker"]
            lw = c.get("lw", allc.get("lw"))
            if lw is not None:
                t.line.width = float(lw)
            ms = c.get("ms", allc.get("ms"))
            if ms is not None and m["ms"] is not None:
                t.marker.size = float(ms)
    return fig


def style_sizes(fig, style: Dict):
    """Curves drawn without a size of their own follow the line width and marker size of the plot style."""
    for t in fig.data:
        if t.type in ("scatter", "scattergl"):
            mode = (t.mode or "").split("+")
            if "lines" in mode and t.line.width is None:
                t.line.width = style["line_width"]
            if "markers" in mode and t.marker.size is None:
                t.marker.size = style["marker_size"]
    return fig


def drop_zero_sizes(fig):
    """Line width 0 = no line, marker size 0 = no marker. The part is taken out of the drawing mode: at size 0 the
    outline of a marker, its legend symbol or a PDF hairline would still show."""
    for t in fig.data:
        if t.type not in ("scatter", "scattergl"):
            continue
        n = len(t.x) if t.x is not None else len(t.y) if t.y is not None else 0
        mode = (t.mode or ("lines+markers" if n < 20 else "lines")).split("+")
        off = {m for m, size in (("lines", t.line.width), ("markers", t.marker.size))
               if isinstance(size, (int, float)) and size <= 0}
        if off & set(mode):
            t.mode = "+".join(m for m in mode if m not in off) or "none"
    return fig


def _series_set(fkey: str, sid: str, attr: str, wkey: str):
    v = st.session_state.get(wkey)
    if v is None:
        return
    store = st.session_state.setdefault("series_cfg", {}).setdefault(fkey, {})
    if sid == "__all__":
        store.setdefault("__all__", {})[attr] = v
        for k, c in store.items():
            if k != "__all__":
                c.pop(attr, None)
    else:
        store.setdefault(sid, {})[attr] = v


def _reset_series(fkey: str):
    st.session_state.get("series_cfg", {}).pop(fkey, None)


def _md_text(s: str, n: int = 34) -> str:
    s = s if len(s) <= n else s[:n - 1] + "…"
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~<>$:])", r"\\\1", s)


def _series_controls(fig, fkey: str, bar):
    from echem.figure_export import to_hex
    info = series_info(fig)
    if not info:
        return
    ss = st.session_state
    store = ss.setdefault("series_cfg", {}).setdefault(fkey, {})
    k = f"sr_{fkey}__"
    shown = info[:_MAX_SERIES]
    names = _series_names(info, fkey)
    with bar.popover("Chuỗi", icon=":material/palette:", help=L(
            "Đổi tên mẫu trên đồ thị, màu đường và màu điểm (chọn riêng từng chuỗi), độ dày đường, cỡ điểm",
            "Rename the samples in the plot, line and marker colours (per series), line width, marker size")):
        st.container(width=520).toggle(
            L("Dùng tên mới cho mọi đồ thị", "Use the new name in every plot"), value=True, key=k + "every", help=L("Bật: tên mới của một bộ dữ liệu hiện trên mọi đồ thị và được lưu cùng workspace. Tắt: chỉ đổi "
                         "trên đồ thị này. Tên file và tên trong workspace luôn giữ nguyên. Để trống ô tên để trở về "
                         "tên gốc. Chỉ số trên, dưới và chữ nghiêng: <sup>…</sup>, <sub>…</sub>, <i>…</i>.",
                         "On: the new name of a dataset shows in every plot and is saved with the workspace. Off: in "
                         "this plot only. The file name and the workspace name never change. Empty the box to return "
                         "to the original name. Superscript, subscript and italics: <sup>…</sup>, <sub>…</sub>, "
                         "<i>…</i>."))
        head = st.columns(_SERIES_COLS)
        head[0].caption(L("Tên trên đồ thị", "Name in the plot"))
        head[1].caption("Đường")
        head[2].caption("Điểm")
        for j, it in enumerate(shown):
            c = store.get(it["id"], {})
            mode = c.get("mode") or it["base"]
            label = tr(it["name"]) or f"{tr('Chuỗi')} {j + 1}"
            row = st.columns(_SERIES_COLS, vertical_alignment="center")
            wk = f"{k}{j}_name"
            ss[wk] = names[it["id"]] or label
            row[0].text_input(label, key=wk, label_visibility="collapsed", placeholder=label, on_change=_series_rename,
                              args=(fkey, it["id"], it["name"], label, wk))
            if it["type"] == "scatter" and ("lines" in mode or it["fill"]):
                wk = f"{k}{j}_line"
                ss[wk] = to_hex(c.get("line") or it["line"])
                row[1].color_picker("Màu đường", key=wk, label_visibility="collapsed", on_change=_series_set,
                                    args=(fkey, it["id"], "line", wk))
            if it["marker"] is not None and (it["type"] == "bar" or "markers" in mode):
                wk = f"{k}{j}_marker"
                ss[wk] = to_hex(c.get("marker") or it["marker"])
                row[2].color_picker("Màu điểm", key=wk, label_visibility="collapsed", on_change=_series_set,
                                    args=(fkey, it["id"], "marker", wk))
        if len(info) > _MAX_SERIES:
            st.caption(f"Chỉ hiện {_MAX_SERIES} chuỗi đầu tiên.")
        lines = [it for it in shown if it["type"] == "scatter"]
        if lines:
            st.divider()
            by_id = {it["id"]: it for it in lines}
            opts = ["__all__"] + list(by_id)
            if ss.get(k + "target") not in opts:
                ss[k + "target"] = "__all__"
            sid = st.selectbox("Áp dụng cho", opts, key=k + "target",
                               format_func=lambda o: "Tất cả chuỗi" if o == "__all__" else
                               (_plain(names[o]) or tr(by_id[o]["name"]) or
                                f"{tr('Chuỗi')} {shown.index(by_id[o]) + 1}"))
            allc, it = store.get("__all__", {}), by_id.get(sid)
            if it is None:
                lw0 = allc.get("lw", lines[0]["lw"])
                ms0 = allc.get("ms", next((x["ms"] for x in lines if x["ms"] is not None), 6))
            else:
                c = store.get(sid, {})
                lw0 = c.get("lw", allc.get("lw", it["lw"]))
                ms0 = c.get("ms", allc.get("ms", 6 if it["ms"] is None else it["ms"]))
            ss[k + "lw"] = float(min(max(round(lw0 * 4) / 4, 0.0), 10.0))
            ss[k + "ms"] = int(min(max(round(ms0), 0), 30))
            c1, c2 = st.columns(2)
            c1.slider("Độ dày đường (px)", 0.0, 10.0, step=0.25, key=k + "lw", on_change=_series_set,
                      args=(fkey, sid, "lw", k + "lw"))
            c2.slider("Cỡ điểm (px)", 0, 30, key=k + "ms", on_change=_series_set, args=(fkey, sid, "ms", k + "ms"),
                      disabled=it is not None and it["ms"] is None)
            if it is not None:
                ss[k + "mode"] = store.get(sid, {}).get("mode") or it["base"] or None
                st.segmented_control("Hiển thị", list(_MODES), format_func=_MODES.get, key=k + "mode",
                                     on_change=_series_set, args=(fkey, sid, "mode", k + "mode"))
        st.button("Đặt lại màu và nét", icon=":material/restart_alt:", key=k + "reset", on_click=_reset_series,
                  args=(fkey,), width="stretch")
    apply_series_settings(fig, info, store)


# --------------------------------------------------------------------------------------
# Names of the series in the plots (independent of the file / workspace names)
# --------------------------------------------------------------------------------------
# A name typed in the "Chuỗi" popover goes to the dataset (meta["display"]: every plot, saved with the workspace) or
# to one plot (session "names_cfg"). Plots are built with the dataset names; the new names are written last, so the
# colours and removed elements of a series, which are stored under its original name, stay with it.
def display_name(ds: Dataset) -> str:
    return str(ds.meta.get("display") or "").strip() or ds.name


def _dataset_renames() -> Dict[str, str]:
    return {k: display_name(d) for k, d in all_datasets().items() if display_name(d) != k}


def _renamed(name: str, renames: Dict[str, str]) -> Optional[str]:
    """New text of a trace name that is, or contains, the name of a renamed dataset (None: nothing to change)."""
    if not name or not renames:
        return None
    if name in renames:
        return renames[name]
    keys = sorted((k for k in renames if len(k) >= 3), key=len, reverse=True)
    if not keys:
        return None
    rx = re.compile("|".join(r"(?<!\w)" + re.escape(k) + r"(?!\w)" for k in keys))
    if not rx.search(name):
        return None
    return rx.sub(lambda m: renames[m.group(0)], tr(name))


def _series_names(info: List[Dict], fkey: str) -> Dict[str, Optional[str]]:
    """{series id: name given by the user, or None}."""
    own = st.session_state.get("names_cfg", {}).get(fkey, {})
    ren = _dataset_renames()
    return {it["id"]: own.get(it["id"]) or _renamed(it["name"], ren) for it in info}


def _series_rename(fkey: str, sid: str, name: str, label: str, wkey: str):
    """A name typed for one series. name: the original one; empty or the original text → back to the original."""
    ss = st.session_state
    new = str(ss.get(wkey) or "").strip()[:120]
    own = ss.setdefault("names_cfg", {}).setdefault(fkey, {})
    own.pop(sid, None)
    ds = all_datasets().get(name)
    if ds is not None and ss.get(f"sr_{fkey}__every", True):
        ds.meta.pop("display", None)
        if new and new not in (name, label):
            ds.meta["display"] = new
    elif new and new != (_renamed(name, _dataset_renames()) or label):
        own[sid] = new


def apply_names(fig, fkey: str):
    """Write the user's names into the figure. A single named curve gets a legend, else its name would not show."""
    info = series_info(fig)
    names = _series_names(info, fkey)
    for it in info:
        new = names[it["id"]]
        if not new:
            continue
        for m in it["members"]:
            t = fig.data[m["index"]]
            t.name = new
            t.meta = {**(t.meta if isinstance(t.meta, dict) else {}), "own": True}  # not translated
        if fig.layout.showlegend is None and fig.data[it["index"]].showlegend is not False:
            fig.layout.showlegend = True
    return fig


# --------------------------------------------------------------------------------------
# Colours and intensity range of the contour / heat maps (the "Màu" popover above each map)
# --------------------------------------------------------------------------------------
_MAP_TYPES = ("heatmap", "contour")


def _presets2():
    return {L("Trắng → đỏ", "White → red"): ("#ffffff", "#c4161c"),
            L("Trắng → xanh dương", "White → blue"): ("#ffffff", "#0b4ea2"),
            L("Trắng → đen", "White → black"): ("#ffffff", "#000000"),
            L("Xanh dương → vàng", "Blue → yellow"): ("#0b2a6b", "#ffe14d"),
            L("Xanh dương → đỏ", "Blue → red"): ("#1f4fd8", "#e3211c")}


def _presets3():
    return {L("Xanh dương – trắng – đỏ", "Blue – white – red"): ("#1f4fd8", "#ffffff", "#e3211c"),
            L("Xanh dương – vàng – đỏ", "Blue – yellow – red"): ("#1f4fd8", "#fff04d", "#d7191c"),
            L("Xanh dương – xanh lá – đỏ", "Blue – green – red"): ("#1f3fd8", "#2fb84c", "#e3211c"),
            L("Trắng – cam – đỏ đậm", "White – orange – dark red"): ("#ffffff", "#fd9a3c", "#8b0000"),
            L("Tím – trắng – xanh lá", "Purple – white – green"): ("#6a1b9a", "#ffffff", "#1b7837")}


_DEFAULT2, _DEFAULT3 = ("#ffffff", "#c4161c"), ("#1f4fd8", "#ffffff", "#e3211c")


def map_colorscale(cfg: Dict):
    """Plotly colour scale of the chosen colours: 2 or 3 of them, or a named scale (None: leave the map alone)."""
    mode = cfg.get("mode", "style")
    if mode == "2":
        a, b = cfg.get("c2") or _DEFAULT2
        return [[0.0, a], [1.0, b]]
    if mode == "3":
        a, m, b = cfg.get("c3") or _DEFAULT3
        pos = min(max(float(cfg.get("mid", 50)) / 100, 0.02), 0.98)
        return [[0.0, a], [pos, m], [1.0, b]]
    if mode == "scale":
        return color_scale(cfg.get("scale"))
    return None


def apply_map_settings(fig, cfg: Dict, rng=None):
    """Colours (cfg) and colour range (rng = (low, high) in the units of z, or None for automatic) of every map."""
    cs = map_colorscale(cfg)
    for t in fig.data:
        if t.type not in _MAP_TYPES:
            continue
        if cs is not None:
            t.colorscale = cs
            t.reversescale = bool(cfg.get("rev"))
        elif cfg.get("rev"):
            t.reversescale = not t.reversescale
        if rng and rng[1] > rng[0]:
            lo, hi = float(rng[0]), float(rng[1])
            t.update(zmin=lo, zmax=hi, zauto=False)
            if t.type == "contour":  # values beyond the range take the colours of its ends
                t.update(autocontour=False, contours=dict(start=lo, end=hi, size=(hi - lo) / int(t.ncontours or 20)))
    return fig


def _map_preset(fkey: str, n: int, wkey: str, pickers: List[str]):
    ss = st.session_state
    cols = (_presets2() if n == 2 else _presets3()).get(ss.get(wkey))
    if cols:
        ss.setdefault("map_cfg", {}).setdefault(fkey, {})[f"c{n}"] = tuple(cols)
        for wk, c in zip(pickers, cols):
            ss[wk] = c


def _reset_map(fkey: str):
    ss = st.session_state
    ss.get("map_cfg", {}).pop(fkey, None)
    for k in [k for k in ss.keys() if str(k).startswith(f"mp_{fkey}__")]:
        del ss[k]


def _map_controls(fig, fkey: str, bar):
    from echem.figure_export import to_hex
    maps = [t for t in fig.data if t.type in _MAP_TYPES]
    if not maps:
        return
    t0 = maps[0]
    z = np.concatenate([np.asarray(t.z, dtype=float).ravel() for t in maps])
    z = z[np.isfinite(z)]
    if not z.size:
        return
    ss = st.session_state
    cfg = ss.setdefault("map_cfg", {}).setdefault(fkey, {})
    k = f"mp_{fkey}__"
    zt = _plain(t0.colorbar.title.text if t0.colorbar.title else "") or "z"
    dmin, dmax = float(z.min()), float(z.max())
    if abs(dmin) < 1e-9 * abs(dmax):
        dmin = 0.0  # rounding noise of the calculation
    with bar.popover(L("Màu", "Colours"), icon=":material/gradient:", help=L(
            "Hệ màu của bản đồ (2 màu, 3 màu hoặc dải có sẵn) và khoảng cường độ",
            "Colour scale of the map (2 colours, 3 colours or a ready-made scale) and intensity range")):
        modes = {"style": L("Mặc định", "Default"), "2": L("2 màu", "2 colours"), "3": L("3 màu", "3 colours"),
                 "scale": L("Dải có sẵn", "Ready-made")}
        mode = st.segmented_control(L("Hệ màu", "Colour scale"), list(modes), format_func=modes.get,
                                    key=_seed(k + "mode", cfg.get("mode", "style"))) or cfg.get("mode", "style")
        cfg["mode"] = mode
        if mode in ("2", "3"):
            n = int(mode)
            base = list(cfg.get(f"c{n}") or (_DEFAULT2 if n == 2 else _DEFAULT3))
            pickers = [f"{k}c{n}_{i}" for i in range(n)]
            pk = f"{k}preset{n}"
            st.selectbox(L("Bộ màu gợi ý", "Suggested colours"), list(_presets2() if n == 2 else _presets3()),
                         index=None, key=pk, placeholder=L("Chọn nhanh…", "Quick pick…"), on_change=_map_preset,
                         args=(fkey, n, pk, pickers))
            labels = [L("Thấp", "Low"), L("Cao", "High")] if n == 2 else \
                [L("Thấp", "Low"), L("Giữa", "Middle"), L("Cao", "High")]
            cols = st.columns(n)
            cfg[f"c{n}"] = tuple(col.color_picker(lab, key=_seed(wk, to_hex(c)))
                                 for col, lab, wk, c in zip(cols, labels, pickers, base))
            if n == 3:
                cfg["mid"] = st.slider(L("Vị trí màu giữa (%)", "Position of the middle colour (%)"), 5, 95, step=1,
                                       key=_seed(k + "mid", int(cfg.get("mid", 50))),
                                       help=L("Vị trí trong khoảng cường độ: 0 % = giá trị nhỏ nhất, 100 % = lớn "
                                              "nhất.", "Place within the intensity range: 0 % = lowest value, "
                                                       "100 % = highest."))
        elif mode == "scale":
            from ui.layout import style_name
            cfg["scale"] = st.selectbox(L("Dải màu", "Scale"), SEQUENTIAL, format_func=style_name,
                                        key=_seed(k + "scale", cfg.get("scale") or "Jet"))
        cfg["rev"] = st.toggle(L("Đảo chiều màu", "Reverse the colours"), key=_seed(k + "rev", bool(cfg.get("rev"))))
        st.divider()
        st.markdown("**" + L("Khoảng cường độ", "Intensity range") + "** · " + _md_text(zt))
        # the range belongs to one quantity: normalised and absolute maps keep their own
        zk = hashlib.md5(zt.encode()).hexdigest()[:6]
        rngs = cfg.setdefault("range", {})
        c = rngs.setdefault(zk, {"auto": True, "lo": None, "hi": None})
        c["auto"] = st.toggle(L("Tự động", "Automatic"), key=_seed(f"{k}{zk}_auto", c["auto"]))
        rng = None
        if not c["auto"]:
            if c["lo"] is None:
                c["lo"] = float(t0.zmin) if t0.zmin is not None else _clean(float(f"{dmin:.3g}"))
                c["hi"] = float(t0.zmax) if t0.zmax is not None else _clean(float(f"{dmax:.3g}"))
            c.setdefault("step", _clean(_nice_step((c["hi"] - c["lo"]) / 50)))
            c1, c2 = st.columns(2)
            lo = c1.number_input(L("Thấp nhất", "Lowest"), key=_seed(f"{k}{zk}_lo", c["lo"]), format="%g", step=c.get("step"))
            hi = c2.number_input(L("Cao nhất", "Highest"), key=_seed(f"{k}{zk}_hi", c["hi"]), format="%g", step=c.get("step"))
            if lo is not None and hi is not None and hi > lo:
                c["lo"], c["hi"] = float(lo), float(hi)
                rng = (c["lo"], c["hi"])
            else:
                st.caption(":material/warning: " + L("Giá trị cao nhất phải lớn hơn giá trị thấp nhất.",
                                                     "The highest value must be above the lowest one."))
        st.caption(L("Dữ liệu: {:.4g} đến {:.4g}. Giá trị ngoài khoảng lấy màu của đầu gần nhất.",
                     "Data: {:.4g} to {:.4g}. Values outside the range take the colour of the nearest end.")
                   .format(dmin, dmax))
        apply_map_settings(fig, cfg, rng)
        bar_colors = _map_preview(t0)
        if bar_colors:
            a, b = rng or (t0.zmin if t0.zmin is not None else dmin, t0.zmax if t0.zmax is not None else dmax)
            st.html(f'<div style="height:14px;border-radius:4px;border:1px solid rgba(128,128,128,.4);'
                    f'background:linear-gradient(90deg,{bar_colors})"></div><div style="display:flex;'
                    f'justify-content:space-between;font-size:.75rem;opacity:.75"><span>{a:.4g}</span>'
                    f'<span>{b:.4g}</span></div>')
        st.button(L("Đặt lại màu và khoảng", "Reset colours and range"), icon=":material/restart_alt:",
                  key=k + "reset", on_click=_reset_map, args=(fkey,), width="stretch")


def _map_preview(t) -> str:
    """CSS colour stops of a map's colour scale."""
    from echem.figure_export import to_hex
    try:
        cs = [(float(p), to_hex(c)) for p, c in (t.colorscale or ())]
    except (TypeError, ValueError):
        return ""
    if t.reversescale:
        cs = [(1 - p, c) for p, c in reversed(cs)]
    return ",".join(f"{c} {p * 100:.0f}%" for p, c in cs)


# --------------------------------------------------------------------------------------
# Axes frame size, deleting single plot elements, vector export
# --------------------------------------------------------------------------------------
# One hidden component (ui/components/figsize/index.html) installs a script in the page that puts drag handles on
# the axes frame of every plot, covers removable elements with clickable boxes in delete mode and takes snapshots
# of the plot as drawn for the export. It sends Python a list of events, each with an increasing id.
_FIGSIZE = None
_EXPORT_MIME = {"svg": "image/svg+xml", "eps": "application/postscript", "pdf": "application/pdf",
                "png": "image/png", "csv": "text/csv"}
_RX_AX = re.compile(r"[xy]axis\d*")
_RX_SUB = re.compile(r"(x\d*)(y\d*)")
_SIDES = ("bottom", "top", "left", "right")
_SIDE_NAMES = {"bottom": "dưới", "top": "trên", "left": "trái", "right": "phải"}
_DEL_NAMES = {"spine": "Cạnh khung", "tick": "Vạch chia", "label": "Số trên trục", "title": "Tên trục",
              "legend": "Mục chú thích", "legendtitle": "Tiêu đề chú thích", "ann": "Ghi chú", "shape": "Hình vẽ",
              "figtitle": "Tiêu đề đồ thị", "trace": "Chuỗi số liệu", "pt": "Điểm số liệu", "ptext": "Nhãn điểm",
              "texts": "Tất cả nhãn điểm", "err": "Thanh sai số", "cbar": "Thanh màu", "cbtitle": "Tên thanh màu",
              "cblabel": "Số trên thanh màu", "cblabels": "Tất cả số trên thanh màu", "grid": "Lưới",
              "ticks": "Tất cả vạch chia", "labels": "Tất cả số trên trục", "legendall": "Toàn bộ chú thích"}
_TRACE_ITEMS = ("trace", "pt", "ptext", "texts", "err", "cbar", "cbtitle", "cblabel", "cblabels")
_CM = 0.75 / 72 * 2.54  # CSS px → cm


def _skey(fkey: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", str(fkey))[:80]


def _nonce() -> int:
    return int(time.time() * 1e6)


def _num(v, lo: float = -1e300, hi: float = 1e300) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if np.isfinite(f) and lo <= f <= hi else None


def hidden_tail(where):
    """Page scripts without anything to show: the figure tools (drag-resize, remove, export) and the warning before
    closing a tab that still holds data. `where` is a hidden container created before the page, so their place in
    the page never changes (a moved component would reload); they are filled after the page with its final state."""
    with where:
        _unload_guard(len(all_datasets()))
        _figsize_component()


def _figsize_component():
    """The hidden page script (see above); rendered last, with the current targets, delete modes and requests."""
    global _FIGSIZE
    import streamlit.components.v1 as components
    if _FIGSIZE is None:
        _FIGSIZE = components.declare_component("hecaion_figsize", path=os.path.join(ROOT, "ui", "components",
                                                                                   "figsize"))
    ss = st.session_state
    targets = {k: [v.get("pw") or 0, v.get("ph") or 0, v.get("n", 0)] for k, v in ss.get("fig_sizes", {}).items()
               if v.get("pw") or v.get("ph")}
    edit = [k[3:-4] for k in list(ss.keys()) if isinstance(k, str) and k.startswith("rm_") and k.endswith("__on")
            and ss.get(k)]
    req = {k: v["n"] for k, v in ss.get("export_req", {}).items() if not v.get("done")}
    hidden = {k: [[it["ax"], it["val"], it["minor"]] for it in v if it["k"] == "tick"]
              for k, v in ss.get("fig_hidden", {}).items()}
    tips = {"frame": tr("Khung trục"), "del": tr("Bấm để xoá"), "mode": tr("Chế độ xoá: bấm vào thành phần cần xoá"),
            "edge": tr("Cạnh khung"), "tick": tr("Vạch chia"), "cbar": tr("Thanh màu"), "point": tr("Điểm số liệu"),
            "shift": L("Shift + bấm: xoá cả chuỗi", "Shift + click: the whole series"),
            **{k: tr(v) for k, v in _SIDE_NAMES.items()}}
    with st.container():
        _FIGSIZE(targets=targets, edit=edit, req=req, hidden={k: v for k, v in hidden.items() if v},
                 ack=ss.get("_figsize_last", 0), tips=tips,
                 key="hecaion_figsize", default=None)


def _clean_item(it) -> Optional[Dict]:
    """A removed element as sent by the page (validated: it is stored and applied to figures)."""
    if not isinstance(it, dict) or it.get("k") not in _DEL_NAMES:
        return None
    k = it["k"]
    out: Dict = {"k": k}
    if k == "spine":
        if not (_RX_SUB.fullmatch(str(it.get("sub", ""))) and it.get("side") in _SIDES):
            return None
        out.update(sub=it["sub"], side=it["side"])
    elif k in _TRACE_ITEMS:
        out["eid"] = str(it.get("eid") or "")[:240]
        if not out["eid"]:
            return None
        if k in ("pt", "ptext"):
            v = _num(it.get("i"), 0, 1e7)
            if v is None:
                return None
            out["i"] = int(v)
        if k == "cblabel":
            out["text"] = str(it.get("text") or "")[:120]
            if not out["text"]:
                return None
        out["name"] = _plain(it.get("name"))[:80]
    elif k in ("grid", "ticks", "labels"):
        if not _RX_AX.fullmatch(str(it.get("ax", ""))):
            return None
        out["ax"] = it["ax"]
    elif k in ("tick", "label", "title"):
        if not _RX_AX.fullmatch(str(it.get("ax", ""))):
            return None
        out["ax"] = it["ax"]
        if k == "tick":
            v = _num(it.get("val"))
            if v is None:
                return None
            out.update(val=v, minor=bool(it.get("minor")), text=_plain(it.get("text"))[:40])
        elif k == "label":
            out.update(text=str(it.get("text", ""))[:120], val=_num(it.get("val")))
            if not out["text"]:
                return None
    elif k == "legend" and it.get("eid"):
        out.update(eid=str(it["eid"])[:240], name=_plain(it.get("name"))[:80])
    elif k in ("legend", "ann", "shape"):
        try:
            out["idx"] = int(it.get("idx"))
        except (TypeError, ValueError):
            return None
        out["name"] = _plain(it.get("name"))[:80]
    return out


def _clean_snap(s) -> Optional[Dict]:
    """Snapshot of a drawn plot: frame size and, per axis, range, tick values and labels as shown."""
    if not isinstance(s, dict):
        return None
    fr = s.get("frame") or []
    frame = [_num(v, 10, 10000) for v in list(fr)[:2]]
    if len(frame) != 2 or None in frame:
        return None
    axes = {}
    for name, a in (s.get("axes") or {}).items():
        if not _RX_AX.fullmatch(str(name)) or not isinstance(a, dict):
            continue
        rng = [_num(v) for v in list(a.get("range") or [])[:2]]
        vals = [_num(v) for v in list(a.get("vals") or [])[:300]]
        texts = [str(t)[:80] for t in list(a.get("text") or [])[:300]]
        minor = [x for x in (_num(v) for v in list(a.get("minor") or [])[:2000]) if x is not None]
        if len(rng) != 2 or None in rng or None in vals or len(vals) != len(texts):
            continue
        axes[name] = {"range": rng, "vals": vals, "text": texts, "minor": minor}
    fig = [_num(v, 50, 12000) for v in list(s.get("fig") or [])[:2]]
    return {"frame": frame, "fig": fig if len(fig) == 2 and None not in fig else None, "axes": axes}


def _figsize_event(e: Dict):
    ss = st.session_state
    key = str(e.get("key") or "")
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,80}", key):
        return
    sizes = ss.setdefault("fig_sizes", {})
    kind = e.get("kind")
    if kind == "reset":
        sizes.pop(key, None)
    elif kind in ("size", "fix"):
        w, h = _num(e.get("w"), 0, 6000), _num(e.get("h"), 80, 4000)
        if w is None or h is None or 0 < w < 120:
            return
        if kind == "size":
            pw, ph = _num(e.get("pw"), 0, 6000) or 0, _num(e.get("ph"), 0, 4000) or 0
            sizes[key] = {"w": int(w) or None, "h": int(h), "pw": int(pw) or None, "ph": int(ph) or None,
                          "n": e["id"]}
        else:  # correction so that the frame reaches the size asked for
            cur = sizes.get(key)
            if cur and cur.get("n") == e.get("n"):
                cur["h"] = int(h)
                if cur.get("w") and w:
                    cur["w"] = int(w)
    elif kind == "del":
        it = _clean_item(e.get("item"))
        if it:
            _hide_item(key, it)
    elif kind == "snap":
        req = ss.get("export_req", {}).get(key)
        if req and req.get("n") == e.get("req"):
            req.update(done=True, snap=_clean_snap(e.get("snap")))


def _take_figsize_event():
    """Events from the page script, read at the start of the run, before any plot is drawn."""
    ss = st.session_state
    val = ss.get("hecaion_figsize")
    if not isinstance(val, dict):
        return
    last = ss.get("_figsize_last", 0)
    evs = [e for e in (val.get("events") or []) if isinstance(e, dict) and isinstance(e.get("id"), (int, float))
           and e["id"] > last]
    for e in sorted(evs, key=lambda e: e["id"]):
        last = e["id"]
        try:
            _figsize_event(e)
        except Exception:  # pragma: no cover - a malformed event must not break the page
            pass
    ss["_figsize_last"] = last


# ---- removed elements --------------------------------------------------------------------
# Each removed element is a small dict ({"k": kind, ...}); elements of a curve or map name it by its "eid" (name and
# occurrence, see tag_traces), so they stay with that curve when other datasets are added to or left out of the plot.
def _item_id(it: Dict):
    return tuple(it.get(a) for a in ("k", "sub", "side", "ax", "val", "minor", "eid", "i", "idx")) + (
        it.get("text") if it.get("k") in ("label", "cblabel") else None,)


def _hide_item(skey: str, it: Dict):
    items = st.session_state.setdefault("fig_hidden", {}).setdefault(skey, [])
    if all(_item_id(x) != _item_id(it) for x in items):
        items.append(it)


def _show_item(skey: str, it: Dict):
    items = st.session_state.get("fig_hidden", {}).get(skey, [])
    items[:] = [x for x in items if _item_id(x) != _item_id(it)]


def tag_traces(fig):
    """Give every trace an id (meta["eid"] = its original name and occurrence) that the page script sends back."""
    seen = Counter()
    for t in fig.data:
        nm = _plain(t.name) or t.type
        seen[nm] += 1
        t.meta = {**(t.meta if isinstance(t.meta, dict) else {}), "eid": f"{nm}#{seen[nm]}"}
    return fig


def _eid(t) -> str:
    return str(t.meta.get("eid", "")) if isinstance(t.meta, dict) else ""


def _drop_points(t, idx):
    """Leave single points out of a trace. They become gaps, so the other points keep their index; a line that had
    no gap is joined again over them."""
    horiz = t.type == "bar" and t.orientation == "h"
    v = t.x if horiz else t.y
    if v is None:
        return
    try:
        arr = np.array(v, dtype=float)
        gaps = not np.isfinite(arr).all()
        none = np.nan
    except (TypeError, ValueError):
        arr, gaps, none = list(v), any(x is None for x in v), None
    for i in idx:
        if i < len(arr):
            arr[i] = none
    if horiz:
        t.x = arr
    else:
        t.y = arr
    if t.type in ("scatter", "scattergl"):
        if not gaps:
            t.connectgaps = True
        _drop_texts(t, idx)


def _drop_texts(t, idx=None):
    """Remove the text labels of single points (idx), or all of them."""
    if t.text is None or "text" not in (t.mode or ""):
        return
    if idx is None:
        t.mode = "+".join(m for m in t.mode.split("+") if m != "text") or "none"
        return
    n = len(t.x) if t.x is not None else len(t.y)
    txt = [t.text] * n if isinstance(t.text, str) else list(t.text)
    t.text = ["" if i in idx else x for i, x in enumerate(txt)]


def _hide_label(la, it: Dict):
    """Remove one number of an axis."""
    if la.tickmode == "array" and la.ticktext is not None:  # texts given one by one: labelalias has no effect
        val, vals, txt = it.get("val"), list(la.tickvals), list(la.ticktext)

        def same(v, s):
            if val is None or not isinstance(v, (int, float)):
                return str(s) == it["text"]
            return abs(v - val) <= 1e-9 * max(1.0, abs(v), abs(val))

        la.ticktext = ["" if same(v, s) else s for v, s in zip(vals, txt)]
        return
    la.labelalias = {**dict(la.labelalias or {}), it["text"]: ""}


def apply_hidden(fig, items: List[Dict]):
    """Remove single elements (curves, points, frame edges, numbers, titles, legend entries, colour bar, grid, notes,
    shapes) from the figure. Tick marks stay in it: Plotly cannot drop one mark and keep its number, so the page
    hides them on screen and the exported file leaves them out (hidden_ticks)."""
    lay = fig.layout
    present = {k for k in lay if _RX_AX.fullmatch(k)}
    by_eid = {_eid(t): t for t in fig.data if _eid(t)}
    spines: Dict[str, set] = {}
    points: Dict[str, set] = {}
    for it in items:
        k = it.get("k")
        try:
            if k == "spine":
                spines.setdefault(it["sub"], set()).add(it["side"])
            elif "ax" in it and it["ax"] not in present:
                continue
            elif "eid" in it and it["eid"] not in by_eid:
                continue
            elif k == "tick":
                continue
            elif k == "label":
                _hide_label(lay[it["ax"]], it)
            elif k == "labels":
                lay[it["ax"]].showticklabels = False
            elif k == "ticks":
                lay[it["ax"]].update(ticks="", minor=dict(ticks=""))
            elif k == "grid":
                lay[it["ax"]].update(showgrid=False, minor=dict(showgrid=False))
            elif k == "title":
                lay[it["ax"]].title.text = ""
            elif k == "trace":
                by_eid[it["eid"]].visible = False
            elif k == "pt":
                points.setdefault(it["eid"], set()).add(it["i"])
            elif k == "ptext":
                _drop_texts(by_eid[it["eid"]], {it["i"]})
            elif k == "texts":
                _drop_texts(by_eid[it["eid"]])
            elif k == "err":
                by_eid[it["eid"]].update(error_x=dict(visible=False), error_y=dict(visible=False))
            elif k == "cbar":
                by_eid[it["eid"]].showscale = False
            elif k == "cbtitle":
                by_eid[it["eid"]].colorbar.title.text = ""
            elif k == "cblabels":
                by_eid[it["eid"]].colorbar.showticklabels = False
            elif k == "cblabel":
                cb = by_eid[it["eid"]].colorbar
                cb.labelalias = {**dict(cb.labelalias or {}), it["text"]: ""}
            elif k == "legendall":
                lay.showlegend = False
            elif k == "legend":
                (by_eid[it["eid"]] if "eid" in it else fig.data[it["idx"]]).showlegend = False
            elif k == "legendtitle":
                lay.legend.title.text = ""
            elif k == "ann":
                lay.annotations[it["idx"]].visible = False
            elif k == "shape":
                lay.shapes[it["idx"]].visible = False
            elif k == "figtitle":
                lay.title.text = ""
        except (IndexError, KeyError, ValueError, TypeError, AttributeError):
            continue
    for eid, idx in points.items():
        _drop_points(by_eid[eid], idx)
    for sub, hidden in spines.items():
        _replace_spines(fig, sub, hidden, present)
    return fig


def _frame_edges(fig, sub: str) -> Dict[str, bool]:
    """Which edges of the frame of a subplot ("xy", "x2y2") are drawn by its axis lines."""
    lay = fig.layout
    m = _RX_SUB.fullmatch(sub)
    xn, yn = "xaxis" + m.group(1)[1:], "yaxis" + m.group(2)[1:]
    overlays = [a for a in lay if _RX_AX.fullmatch(a) and a.startswith("yaxis") and lay[a].overlaying == m.group(2)]
    opp = {"bottom": "top", "top": "bottom", "left": "right", "right": "left"}
    on = dict.fromkeys(_SIDES, False)
    for a, default in [(xn, "bottom"), (yn, "left")] + [(o, "left") for o in overlays]:
        la = lay[a]
        if la.showline is False:
            continue
        side = la.side or default
        on[side] = True
        if la.mirror:
            on[opp[side]] = True
    return on


def _replace_spines(fig, sub: str, hidden: set, present: set):
    """Plotly draws an axis line on its own side and (mirror) on the opposite one, both or neither: to drop one
    edge of the frame, the axis lines of the subplot are switched off and the other edges drawn as lines."""
    lay = fig.layout
    m = _RX_SUB.fullmatch(sub)
    xn, yn = "xaxis" + m.group(1)[1:], "yaxis" + m.group(2)[1:]
    if xn not in present or yn not in present:
        return
    overlays = [a for a in present if a.startswith("yaxis") and lay[a].overlaying == m.group(2)]
    on = _frame_edges(fig, sub)
    color, width = lay[xn].linecolor or "black", lay[xn].linewidth or 1
    for a in [xn, yn] + overlays:
        lay[a].update(showline=False, mirror=False)
    ends = {"bottom": (0, 0, 1, 0), "top": (0, 1, 1, 1), "left": (0, 0, 0, 1), "right": (1, 0, 1, 1)}
    for side in _SIDES:
        if on[side] and side not in hidden:
            x0, y0, x1, y1 = ends[side]
            fig.add_shape(type="line", xref=f"{m.group(1)} domain", yref=f"{m.group(2)} domain", x0=x0, y0=y0,
                          x1=x1, y1=y1, line=dict(color=color, width=width, dash="solid"), layer="above", opacity=1,
                          name=f"hecaion-spine:{sub}:{side}")


def _hidden_label(it: Dict) -> str:
    k, name = it["k"], tr(_DEL_NAMES[it["k"]])
    ax = (it.get("ax") or "")
    ax = ax[0] + ax[5:] if ax else ""
    if k == "spine":
        return f"{name}: {tr(_SIDE_NAMES[it['side']])}" + (f" ({it['sub']})" if it["sub"] != "xy" else "")
    if k == "tick":
        return f"{name}: {ax} = {it.get('text') or format(it['val'], 'g')}" + (" (minor)" if it.get("minor") else "")
    if k == "label":
        return f"{name}: {ax} = {_plain(it['text'])}"
    if k in ("title", "grid", "ticks", "labels"):
        return f"{name}: {ax}"
    if k in ("legend", "ann", "trace", "texts", "err"):
        return f"{name}: {tr(it.get('name') or '')}"
    if k in ("pt", "ptext"):
        return f"{name}: #{it['i'] + 1}" + (f" ({tr(it['name'])})" if it.get("name") else "")
    if k == "cblabel":
        return f"{name}: {_plain(it['text'])}"
    if k == "shape":
        return f"{name}: #{it['idx'] + 1}"
    return name


def _undo_hidden(skey: str, i: Optional[int]):
    items = st.session_state.get("fig_hidden", {}).get(skey, [])
    if i is None:
        items.clear()
    elif 0 <= i < len(items):
        items.pop(i)


def figure_parts(fig) -> List[Dict]:
    """The elements of a figure that can be switched off, in groups for the "Ẩn / hiện" popover:
    [{"title", "parts": [(option key, label, [items to hide])]}]."""
    lay = fig.layout
    groups: List[Dict] = []

    def group(title, parts):
        if parts:
            groups.append({"title": title, "parts": parts})

    # curves and maps; the traces of one legend group (charge and discharge of a cycle) go together
    curves: Dict = {}
    for i, t in enumerate(fig.data):
        if t.visible is False or not _eid(t):
            continue
        nm = _plain(t.name)
        gk = (nm, str(t.legendgroup)) if t.legendgroup else i
        lab = tr(nm) if nm else L("Bản đồ màu", "Colour map") if t.type in _MAP_TYPES else f"{tr('Chuỗi')} {i + 1}"
        c = curves.setdefault(gk, {"label": lab, "items": []})
        c["items"].append({"k": "trace", "eid": _eid(t), "name": nm})
    group(L("Chuỗi số liệu", "Data series"), [(f"trace:{c['items'][0]['eid']}", c["label"], c["items"])
                                               for c in curves.values()])
    named = [t for t in fig.data if t.visible is not False and t.name and t.showlegend is not False
             and t.type not in _MAP_TYPES]
    leg = []
    if lay.showlegend or (lay.showlegend is None and len(named) >= 2):
        leg.append(("legendall", tr("Toàn bộ chú thích"), [{"k": "legendall"}]))
        if lay.legend.title.text:
            leg.append(("legendtitle", tr("Tiêu đề chú thích"), [{"k": "legendtitle"}]))
    group(L("Chú thích", "Legend"), leg)
    subs = []
    for t in fig.data:
        if "xaxis" not in t:
            continue
        x, y = t.xaxis or "x", t.yaxis or "y"
        y = lay["yaxis" + y[1:]].overlaying or y
        if x + y not in subs:
            subs.append(x + y)
    for sub in subs:
        on = _frame_edges(fig, sub)
        group(L("Khung", "Frame") + (f" ({sub})" if len(subs) > 1 else ""),
              [(f"spine:{sub}:{sd}", tr(_SIDE_NAMES[sd]), [{"k": "spine", "sub": sub, "side": sd}])
               for sd in _SIDES if on[sd]])
    axes = sorted((a for a in lay if _RX_AX.fullmatch(a) and lay[a].visible is not False),
                  key=lambda a: (a[0], int(a[5:] or 1)))
    for a in axes:
        la, ps = lay[a], []
        title = _plain(la.title.text) if la.title else ""
        if title:
            ps.append((f"title:{a}", L("Tên trục", "Title"), [{"k": "title", "ax": a}]))
        if la.showticklabels is not False:
            ps.append((f"labels:{a}", L("Số", "Numbers"), [{"k": "labels", "ax": a}]))
        if la.ticks != "":
            ps.append((f"ticks:{a}", L("Vạch chia", "Tick marks"), [{"k": "ticks", "ax": a}]))
        if la.showgrid:
            ps.append((f"grid:{a}", L("Lưới", "Grid"), [{"k": "grid", "ax": a}]))
        group(L("Trục", "Axis") + f" {_axis_ref(a)}" + (f" – {tr(title)}" if title else ""), ps)
    for t in fig.data:
        e = _eid(t)
        if t.type in _MAP_TYPES and t.visible is not False and t.showscale is not False and e:
            ps = [(f"cbar:{e}", tr("Thanh màu"), [{"k": "cbar", "eid": e}])]
            if t.colorbar.title and t.colorbar.title.text:
                ps.append((f"cbtitle:{e}", L("Tên", "Title"), [{"k": "cbtitle", "eid": e}]))
            ps.append((f"cblabels:{e}", L("Số", "Numbers"), [{"k": "cblabels", "eid": e}]))
            group(tr("Thanh màu"), ps)
    notes = [(f"texts:{_eid(t)}", f"{L('Nhãn', 'Labels')}: {tr(_plain(t.name)) or i + 1}",
              [{"k": "texts", "eid": _eid(t), "name": _plain(t.name)}]) for i, t in enumerate(fig.data)
             if t.visible is not False and t.type == "scatter" and t.text is not None and "text" in (t.mode or "")]
    notes += [(f"err:{_eid(t)}", f"{tr('Thanh sai số')}: {tr(_plain(t.name)) or i + 1}",
               [{"k": "err", "eid": _eid(t), "name": _plain(t.name)}]) for i, t in enumerate(fig.data)
              if t.visible is not False and t.type in ("scatter", "bar") and t.error_y.array is not None
              and t.error_y.visible is not False]
    notes += [(f"ann:{i}", tr(_plain(a.text)) or f"#{i + 1}", [{"k": "ann", "idx": i, "name": _plain(a.text)}])
              for i, a in enumerate(lay.annotations or ()) if a.visible is not False and a.text]
    notes += [(f"shape:{i}", f"{L('Đường, vùng', 'Line, area')} {i + 1}", [{"k": "shape", "idx": i, "name": ""}])
              for i, sh in enumerate(lay.shapes or ()) if sh.visible is not False]
    group(L("Ghi chú, đường kẻ", "Notes, lines"), notes)
    return groups


def _undo_pill(skey: str, wkey: str):
    v = st.session_state.get(wkey)
    if v is not None:
        _undo_hidden(skey, int(v))


def _parts_changed(skey: str, wkey: str, parts):
    shown = set(st.session_state.get(wkey) or [])
    for opt, _, items in parts:
        for it in items:
            (_show_item if opt in shown else _hide_item)(skey, it)


def _parts_controls(fig, skey: str, bar):
    """"Ẩn / hiện" popover: switch whole elements of the plot off and on again, each on its own."""
    ss = st.session_state
    groups = figure_parts(fig)
    items = ss.get("fig_hidden", {}).get(skey, [])
    hidden = {_item_id(x) for x in items}
    with bar.popover(L("Ẩn / hiện", "Hide / show"), icon=":material/visibility:", help=L(
            "Ẩn riêng từng thành phần: chuỗi số liệu, chú thích, cạnh khung, số, vạch chia, tên trục, thanh màu, ghi "
            "chú…", "Hide each element on its own: data series, legend, frame edges, numbers, tick marks, axis titles, "
                    "colour bar, notes…")):
        st.caption(L("Bấm vào một mục để ẩn, bấm lại để hiện. Muốn xoá từng con số, từng vạch chia hay từng điểm đo, "
                     "bật **Xoá chi tiết** rồi bấm thẳng lên đồ thị.",
                     "Click an item to hide it, click again to show it. To remove a single number, tick mark or data "
                     "point, turn on **Remove details** and click it in the plot."))
        if items:
            c = st.columns(2)
            c[0].button(L("Hoàn tác", "Undo"), icon=":material/undo:", key=f"pt_{skey}__undo", on_click=_undo_hidden,
                        args=(skey, len(items) - 1), width="stretch",
                        help=f"{L('Hiện lại', 'Bring back')}: {_hidden_label(items[-1])}")
            c[1].button("Khôi phục tất cả", icon=":material/restart_alt:", key=f"pt_{skey}__all",
                        on_click=_undo_hidden, args=(skey, None), width="stretch")
            # removed by clicking in the plot: not covered by the groups below
            in_groups = {_item_id(it) for g in groups for _, _, its in g["parts"] for it in its}
            single = [(i, it) for i, it in enumerate(items) if _item_id(it) not in in_groups]
            if single:
                opts = {str(i): _md_text(_hidden_label(it), 48) for i, it in single}
                wk = f"pt_{skey}__single{len(items)}"
                st.pills(L("Đã xoá (bấm để hiện lại)", "Removed (click to bring back)"), list(opts),
                         format_func=opts.get, key=wk, on_change=_undo_pill, args=(skey, wk))
        for g in groups:
            opts = {o: _md_text(lab, 48) for o, lab, _ in g["parts"]}
            wk = f"pt_{skey}__" + hashlib.md5("|".join(opts).encode()).hexdigest()[:10]
            ss[wk] = [o for o, _, items in g["parts"] if not all(_item_id(it) in hidden for it in items)]
            st.pills(g["title"], list(opts), selection_mode="multi", format_func=opts.get, key=wk,
                     on_change=_parts_changed, args=(skey, wk, g["parts"]))


def _delete_controls(fig, skey: str, bar):
    k = f"rm_{skey}__"
    bar.toggle("Xoá chi tiết", key=k + "on", help=L(
        "Bật rồi bấm vào một thành phần trên đồ thị để xoá riêng nó: một đường, một điểm đo, một con số, một vạch "
        "chia, tên trục, một cạnh khung, một mục chú thích, thanh màu, ghi chú. Shift + bấm vào một điểm: xoá cả "
        "chuỗi. Chỉ ẩn trên đồ thị, số liệu gốc và kết quả tính không đổi. Tắt khi xong.",
        "Turn on, then click an element of the plot to remove it: a curve, a data point, a number, a tick mark, an "
        "axis title, a frame edge, a legend entry, the colour bar, a note. Shift + click on a point removes the whole "
        "series. Only the plot changes, not the data or the results. Turn off when done."))
    apply_hidden(fig, st.session_state.get("fig_hidden", {}).get(skey, []))


# ---- size and export ----------------------------------------------------------------------
def _margins_guess(fig, size: Dict):
    """Space around the frame (px): measured on screen when known, else estimated from the layout."""
    lay = fig.layout
    mg = lay.margin
    ml, mr, mt, mb = [v if v is not None else d for v, d in ((mg.l, 80), (mg.r, 80), (mg.t, 100), (mg.b, 80))]
    names = [_plain(tr(t.name)) for t in fig.data if t.showlegend is not False and t.name]
    inside = lay.legend is not None and lay.legend.x is not None and 0 <= lay.legend.x <= 1
    if lay.showlegend is not False and len(names) >= 2 and not inside:
        fs = (lay.legend.font.size if lay.legend and lay.legend.font and lay.legend.font.size else
              lay.font.size or 12)
        mr = max(mr, 50 + 0.55 * fs * max(len(n) for n in names))
    mx = size["w"] - size["pw"] if size.get("w") and size.get("pw") else ml + mr
    my = size["h"] - size["ph"] if size.get("h") and size.get("ph") else mt + mb
    return int(mx), int(my)


def _set_frame(skey: str, k: str, mx: int, my: int, cur_w: Optional[int], cur_h: int):
    ss = st.session_state
    pw, ph = ss.get(k + "pw"), ss.get(k + "ph")
    if not pw and not ph:
        ss.get("fig_sizes", {}).pop(skey, None)
        return
    ss.setdefault("fig_sizes", {})[skey] = {"w": int(pw + mx) if pw else cur_w, "h": int(ph + my) if ph else cur_h,
                                            "pw": int(pw) if pw else None, "ph": int(ph) if ph else None,
                                            "n": _nonce()}


def _auto_size(skey: str, k: str):
    st.session_state.get("fig_sizes", {}).pop(skey, None)
    st.session_state[k + "pw"] = st.session_state[k + "ph"] = None


def _export_sig(fig, fmt: str) -> str:
    # sorted: the same figure can come out with its keys in another order on the next run
    same = json.dumps(json.loads(fig.to_json()), sort_keys=True)
    return hashlib.md5(f"{same}|{fmt}|{is_en()}".encode()).hexdigest()


def _export_controls(fig, skey: str, name: str, bar):
    ss = st.session_state
    k = f"ex_{skey}__"
    with bar.popover("Xuất", icon=":material/download:", help="Lưu đồ thị dạng vector (SVG, EPS, PDF) để chỉnh "
                     "trong Adobe Illustrator, hoặc số liệu (CSV) để vẽ lại trong Origin"):
        size = ss.get("fig_sizes", {}).get(skey) or {}
        cur_h = int(size.get("h") or fig.layout.height or S()["height"])
        cur_w = size.get("w") if size else fig.layout.width
        mx, my = _margins_guess(fig, size)
        ss[k + "pw"], ss[k + "ph"] = size.get("pw"), size.get("ph")
        st.markdown("**" + tr("Khung trục (px)") + "**")
        c1, c2 = st.columns(2)
        for col, lab, wk, top in ((c1, L("Rộng", "Width"), "pw", 6000), (c2, L("Cao", "Height"), "ph", 4000)):
            col.number_input(lab, 40, top, step=10, key=k + wk, placeholder=tr("tự động"), on_change=_set_frame,
                             args=(skey, k, mx, my, cur_w, cur_h))
        pw, ph = size.get("pw"), size.get("ph")
        font_pt = (fig.layout.font.size or S()["font_size"]) * 0.75
        if pw and ph:
            st.caption(f"Khung trục: {pw * _CM:.1f} × {ph * _CM:.1f} cm, chữ {font_pt:g} pt. File xuất có đúng "
                       "khung trục này.")
        else:
            st.caption(f"Ô trống = theo đồ thị trên màn hình. Chữ {font_pt:g} pt. Kéo cạnh phải, cạnh dưới hoặc góc "
                       "của khung trục để đổi kích thước (nhấp đúp vào cạnh để trả về tự động).")
        st.button("Kích thước tự động", icon=":material/fit_screen:", key=k + "auto", on_click=_auto_size,
                  args=(skey, k), disabled=not size, width="stretch")
        _seed(k + "fmt", "svg")
        fmt = st.segmented_control("Định dạng file", list(_EXPORT_MIME), format_func=str.upper, key=k + "fmt")
        fmt = fmt or "svg"
        base = re.sub(r"[^\w\-.]+", "_", str(name)).strip("_.") or "figure"
        fname = f"{base}.{fmt}"
        files = ss.setdefault("export_files", {})
        reqs = ss.setdefault("export_req", {})
        if st.button("Tạo file", icon=":material/draft:", key=k + "make", width="stretch"):
            files.pop(skey, None)
            if fmt == "csv":
                from echem.figure_export import figure_csv
                files[skey] = {"sig": _export_sig(fig, fmt), "data": figure_csv(tr_fig(go.Figure(fig))),
                               "name": fname, "fmt": fmt}
            else:  # ask the page for the plot as drawn (frame, ranges, ticks), then draw the file
                reqs[skey] = {"fmt": fmt, "n": _nonce(), "name": fname, "done": False}
        req = reqs.get(skey)
        if req and not req.get("done"):
            st.caption(":material/hourglass_top: " + tr("Đang lấy đồ thị trên màn hình…"))
        elif req and req.get("done") and not req.get("used"):
            from echem.figure_export import render
            out = tr_fig(go.Figure(fig))  # the file follows the language of the page
            snap = req.get("snap")
            frame = snap["frame"] if snap else ((pw, ph) if pw and ph else None)
            fw, fh = snap["fig"] if snap and snap.get("fig") else (cur_w or round(cur_h * 4 / 3), cur_h)
            try:
                with st.spinner("Đang tạo file…"):
                    hid = [it for it in ss.get("fig_hidden", {}).get(skey, []) if it["k"] == "tick"]
                    data = render(out, req["fmt"], int(fw), int(fh), frame_px=frame, snap=snap, hidden_ticks=hid)
                files[skey] = {"sig": _export_sig(fig, req["fmt"]), "data": data, "name": req["name"],
                               "fmt": req["fmt"]}
            except Exception as e:  # pragma: no cover
                st.error(f"Không tạo được file: {e}")
            req["used"] = True  # only now: a page that runs again while the file is drawn starts over
        f = files.get(skey)
        if f and f["fmt"] == fmt and f["sig"] == _export_sig(fig, fmt):
            st.download_button(f"Tải {f['name']}", f["data"], file_name=f["name"], mime=_EXPORT_MIME[fmt],
                               type="primary", icon=":material/download:", on_click="ignore", key=k + "dl",
                               width="stretch")
        st.caption("SVG, EPS, PDF là hình vector: chữ, đường và điểm vẫn chỉnh được trong Adobe Illustrator "
                   "(Origin chỉ chèn chúng như một hình ảnh). PNG là ảnh 300 dpi. CSV chứa số liệu của từng đường "
                   "để vẽ lại trong Origin.")


def show_fig(fig, name: str = "figure", key: Optional[str] = None, axes: bool = True):
    """Plotly figure with the plot style of the top bar and, above it, the Chuỗi (series: names, colours), Màu (colour
    scale and range of a map), Trục (axes), Ẩn / hiện and Xoá chi tiết (remove elements) and Xuất (export) tools; the
    axes frame can be resized by dragging its edges."""
    fkey = key or name
    skey = _skey(fkey)
    size = st.session_state.get("fig_sizes", {}).get(skey)
    width = (size.get("w") if size else fig.layout.width) or None
    if size:
        fig.update_layout(height=size["h"], width=width)
    # a single plot is not drawn wider than a typical figure, however wide the page is
    panels = {tuple(fig.layout[a].domain or (0, 1)) for a in fig.layout if a.startswith("xaxis")}
    wide = max(int(1.6 * (fig.layout.height or S()["height"])), 640) if not width and len(panels) <= 1 else None
    if width and not size:  # a width chosen by the page: the buttons stay above the plot
        wide = max(int(width), 780)
    outer = st.container(width=wide) if wide else st.container()
    bar = outer.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small")
    tag_traces(fig)
    style_sizes(fig, S())
    controls = [lambda: log_ticks(fig), lambda: _series_controls(fig, fkey, bar), lambda: apply_names(fig, fkey),
                lambda: _map_controls(fig, fkey, bar)]
    if axes:
        controls.append(lambda: _axis_controls(fig, fkey, bar))
    controls.append(lambda: drop_zero_sizes(fig))
    controls.append(lambda: place_legend(fig, S(), width or wide and min(wide, 700), tr))
    controls += [lambda: _parts_controls(fig, skey, bar), lambda: _delete_controls(fig, skey, bar),
                 lambda: _export_controls(fig, skey, name, bar)]
    for ctl in controls:
        try:
            ctl()
        except Exception as e:  # pragma: no cover - never lose the plot because of a settings panel
            st.caption(f":material/warning: {e}")
    with outer.container(key=f"figbox_{skey}"):
        st.plotly_chart(fig, theme=None, config=plotly_config(S(), name), key=key,
                        use_container_width=not width)


def download_df(df: pd.DataFrame, filename: str, label: str = "CSV", key: Optional[str] = None,
                help: str = "Tải bảng kết quả (CSV)"):
    # headers/text cells follow the UI language (the proxy translates the button label itself)
    st.download_button(label, tr_df(df).to_csv(index=False).encode("utf-8-sig"), file_name=filename,
                       mime="text/csv", key=key or f"dl_{filename}", icon=":material/download:", help=help)


_UNLOAD_JS = """
<script>
// Ask before closing/reloading the tab while the session still holds data (nothing is stored on the server).
const w = window.parent;
w.__hecaionHasData = __HAS__;
if (!w.__hecaionUnloadGuard) {
  w.__hecaionUnloadGuard = new w.Function("e",
    "if (window.__hecaionHasData) { e.preventDefault(); e.returnValue = ''; }");
  w.addEventListener("beforeunload", w.__hecaionUnloadGuard);
}
</script>
"""


def _unload_guard(n_datasets: int):
    import streamlit.components.v1 as components
    with st.container():
        components.html(_UNLOAD_JS.replace("__HAS__", "true" if n_datasets else "false"), height=0)


@st.cache_data(show_spinner=False)
def sample_files_zip() -> bytes:
    """The instrument-like example files in sample_data/, zipped (handy online, where the folder is not visible)."""
    buf = io.BytesIO()
    folder = os.path.join(ROOT, "sample_data")
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(folder):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            for fn in sorted(files):
                if not fn.startswith("."):
                    p = os.path.join(base, fn)
                    z.write(p, arcname=os.path.join("sample_data", os.path.relpath(p, folder)))
    return buf.getvalue()


def need_data(kind: str) -> bool:
    """Show a hint + demo button if there is no dataset of this kind. Returns True if data exists."""
    if datasets(kind):
        return True
    st.info(f"Chưa có dữ liệu loại **{KINDS[kind]}** trong workspace. Hãy vào trang **Nhập & quản lý dữ "
            f"liệu** để tải file đo, hoặc nạp bộ dữ liệu mẫu để thử.")
    if st.button("Nạp dữ liệu mẫu", icon=":material/science:", key=f"demo_{kind}"):
        load_demo()
        st.rerun()
    return False


def _t_start(ds: Dataset) -> Optional[float]:
    try:
        t = float(ds.meta.get("t_start"))
    except (TypeError, ValueError):
        return None
    return t if np.isfinite(t) else None


def in_measurement_order(items: List[Dataset]) -> List[Dataset]:
    """Datasets in the order they were measured: by the start time read from the files when every one has it,
    otherwise in the order they were added to the workspace."""
    ts = [_t_start(d) for d in items]
    if items and all(t is not None for t in ts):
        return [d for _, d in sorted(zip(ts, items), key=lambda p: p[0])]
    pos = {k: i for i, k in enumerate(all_datasets())}
    return sorted(items, key=lambda d: pos.get(d.name, len(pos)))


def is_sweep(items: List[Dataset]) -> bool:
    """True for a series measured up and then back down in its label, e.g. EIS at each voltage step of a charge
    2.8 → 4.7 V and of the discharge back to 2.8 V: a label value repeats or, with known start times, turns back."""
    ordered = [d for d in in_measurement_order(items) if d.label_value is not None]
    vals = [d.label_value for d in ordered]
    if len(vals) < 3:
        return False
    if len(set(vals)) < len(vals):
        return True
    return all(_t_start(d) is not None for d in ordered) and bool(edrt.sweep_turns(vals)[1])


def sort_by_label(keys: List[str]) -> List[str]:
    """Group by label name (most common group first), then by label value; unlabelled last. A group measured up and
    back down (is_sweep) keeps the measurement order instead, so a charge then discharge stays one sequence
    (2.8 → 4.7 → 2.8 V) rather than pairing the charge and discharge spectra of equal voltage."""
    d = all_datasets()
    groups = Counter(d[x].meta.get("label", "") for x in keys if d[x].label_value is not None)
    rank = {g: i for i, (g, _) in enumerate(groups.most_common())}
    seq = {}
    for g in rank:
        members = [d[x] for x in keys if d[x].label_value is not None and d[x].meta.get("label", "") == g]
        if is_sweep(members):
            seq.update({m.name: float(i) for i, m in enumerate(in_measurement_order(members))})

    def k(x):
        v = d[x].label_value
        if v is None:
            return (len(rank) + 1, 0.0, x)
        return (rank.get(d[x].meta.get("label", ""), len(rank)), seq.get(x, v), x)

    return sorted(keys, key=k)


def _for_role(opts: List[str], role: Optional[str]) -> List[str]:
    """Datasets that the example workspace marks as the first choice for a page (meta['default_for'])."""
    d = all_datasets()
    return [o for o in opts if role and role in (d[o].meta.get("default_for") or ())]


def main_group(keys: List[str]) -> List[str]:
    """Datasets belonging to the most common label group (used as default for series/contour plots)."""
    d = all_datasets()
    labelled = [x for x in keys if d[x].label_value is not None]
    if len(labelled) < 2:
        return keys
    g = Counter(d[x].meta.get("label", "") for x in labelled).most_common(1)[0][0]
    return [x for x in labelled if d[x].meta.get("label", "") == g]


# tool page on which a file was uploaded (meta["tool"]) ↔ the roles of its pickers: a file uploaded on the Tafel page is
# not shown by default on the LSV page, although both read the same type of data
ROLE_TOOL = {"eis": "eis", "drt": "eis", "lsv": "lsv", "tafel": "tafel", "tplus": "tplus", "tplus_before": "tplus",
             "tplus_after": "tplus", "gcd": "gcd", "gitt": "gitt", "state": "state", "soh": "state",
             "hppc": "state"}


def default_selection(opts: List[str], role: Optional[str] = None, prefer=(), avoid=(),
                      group: bool = False) -> List[str]:
    """Datasets a picker starts with. The user's own files: all of them, so that they are compared on one figure (files
    uploaded on another tool page, or whose name marks them for another analysis, only when there is nothing else).
    Example data only: the datasets marked for `role`, else those whose name holds a `prefer` word, else all
    (group=True: the main label group)."""
    d = all_datasets()
    own = [o for o in opts if not is_demo(d[o])]
    if own:
        tool = ROLE_TOOL.get(role or "")
        here = [o for o in own if tool and d[o].meta.get("tool") == tool]
        free = [o for o in own if not d[o].meta.get("tool") or not tool]
        hits = [o for o in free if any(w in o.lower() for w in prefer)]
        if not hits and not here:
            hits = [o for o in free if not any(w in o.lower() for w in avoid)] or free
        keep = set(here) | set(hits)
        return [o for o in own if o in keep] or own
    marked = _for_role(opts, role)
    if marked:
        return marked
    for w in prefer:
        hit = [o for o in opts if w in o.lower()]
        if hit:
            return hit
    return main_group(opts) if group else list(opts)


def follow_selection(key: str, opts: List[str], default: List[str]) -> List[str]:
    """Selection of a multiselect (state key `key`) that follows the workspace: it is `default` until the user changes
    it; from then on the user's choice stays, datasets added later join it and removed ones leave it."""
    ss = st.session_state
    memo = ss.setdefault("picks", {})
    p = memo.get(key)
    cur = ss.get(key)
    if cur is None:  # the widget was not on screen in the last run (another page was open)
        cur = (p["sel"] or None) if p else None
    if p is None or cur is None or set(cur) == set(p["auto"]):
        sel = list(default)
    else:
        sel = [n for n in cur if n in opts] + [n for n in default if n not in p["seen"] and n not in cur]
        if cur and not sel:
            sel = list(default)
    memo[key] = {"seen": list(opts), "auto": list(default), "sel": sel}
    if ss.get(key) != sel:
        ss[key] = sel
    return sel


def follow_choice(key: str, opts: List, default):
    """Same for a selectbox: its option is `default` until the user picks another one that is still offered."""
    ss = st.session_state
    memo = ss.setdefault("picks", {})
    p = memo.get(key)
    cur = ss[key] if key in ss else (p["sel"] if p else None)
    if p is None or cur not in opts or cur == p["auto"]:
        cur = default
    memo[key] = {"auto": default, "sel": cur}
    if key not in ss or ss[key] != cur:
        ss[key] = cur
    return cur


def pick_many(kind: str, label: str = "Chọn các bộ dữ liệu", key: str = "", role: Optional[str] = None, prefer=(),
              avoid=(), group: bool = False) -> List[Dataset]:
    """Multiselect of datasets of one kind; all of them are drawn on the same figure. See default_selection."""
    opts = sort_by_label(list(datasets(kind).keys()))
    if not opts:
        return []
    wkey = f"pickN_{kind}_{key}"
    follow_selection(wkey, opts, default_selection(opts, role, prefer, avoid, group))
    names = st.multiselect(label, opts, key=wkey)
    return [all_datasets()[n] for n in names]


def pick_detail(sel: List[Dataset], label: str, key: str, where=None) -> Dataset:
    """One of the datasets on the figure, for the details that can only be shown for one (no widget when there is only
    one)."""
    if len(sel) == 1:
        return sel[0]
    names = [d.name for d in sel]
    follow_choice(key, names, names[0])
    return all_datasets()[(where or st).selectbox(label, names, key=key)]


def legend_name(ds: Dataset, mode: str = "name") -> str:
    if mode == "label" and ds.label_value is not None:
        lab = ds.meta.get("label") or ""
        return f"{lab} = {ds.label_value:g}" if lab else f"{ds.label_value:g}"
    return ds.name


def log_number_input(label: str, value: float, key: str, help: Optional[str] = None) -> float:
    return st.number_input(label, value=float(value), format="%.2e", key=key, help=help,
                           min_value=0.0, step=float(value) / 2 if value else 1e-3)


def downsample(n: int, max_points: int = 20000) -> np.ndarray:
    if n <= max_points:
        return np.arange(n)
    return np.linspace(0, n - 1, max_points).astype(int)
