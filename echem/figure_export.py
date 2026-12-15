"""Vector export of the Plotly figures (SVG, EPS, PDF) and of their data (CSV).

Browsers can turn a Plotly figure into PNG or SVG, but not EPS. Here the figure is drawn again with Matplotlib,
which writes all three vector formats without any external program: text stays text (SVG) or embedded TrueType
(EPS / PDF), so the files can be edited in Adobe Illustrator, Inkscape or CorelDRAW and placed in Origin layouts.

Covered: scatter (lines, markers, text, fills, error bars), bars (grouped / stacked), heatmaps and contours with
colour bars, subplots and secondary y axes, linear / log / reversed axes, ranges, tick steps, minor ticks, number
formats, shapes (lines, rectangles), annotations, legends and the HTML markup used in the axis titles
(<i>, <b>, <sub>, <sup>, <br>).
"""
from __future__ import annotations

import html
import io
import re
import sys
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

PX = 0.75  # Plotly works in CSS pixels (96 / inch), Matplotlib in points (72 / inch)

_DASH = {"solid": "-", "dot": (0, (1, 2)), "dash": (0, (4, 2.5)), "longdash": (0, (8, 3)),
         "dashdot": (0, (4, 2, 1, 2)), "longdashdot": (0, (8, 2, 1, 2))}
_SYMBOL = {"circle": "o", "square": "s", "diamond": "D", "cross": "P", "x": "X", "triangle-up": "^",
           "triangle-down": "v", "triangle-left": "<", "triangle-right": ">", "pentagon": "p", "hexagon": "h",
           "star": "*", "hourglass": "d", "line-ns": "|", "line-ew": "_", "asterisk": "*"}
# Linux servers have no Microsoft fonts: free fonts with the same letter widths take their place (packages.txt)
_FREE_FONT = {"Arial": "Liberation Sans", "Helvetica": "Liberation Sans", "Times New Roman": "Liberation Serif",
              "Courier New": "Liberation Mono", "Calibri": "Carlito"}


# --------------------------------------------------------------------------------------
# Colours and text
# --------------------------------------------------------------------------------------
def to_rgba(c, default=(0, 0, 0, 1.0)) -> Tuple[float, float, float, float]:
    """Plotly colour string ('#abc', 'rgb(..)', 'rgba(..)', CSS name) → Matplotlib RGBA tuple."""
    if c is None:
        return default
    if isinstance(c, (tuple, list)) and len(c) in (3, 4):
        return tuple(c) if len(c) == 4 else (*c, 1.0)
    s = str(c).strip().lower()
    m = re.fullmatch(r"rgba?\(([^)]*)\)", s)
    if m:
        p = [float(v) for v in m.group(1).replace("%", "").split(",")]
        return (p[0] / 255, p[1] / 255, p[2] / 255, p[3] if len(p) > 3 else 1.0)
    if s in ("none", "transparent"):
        return (0.0, 0.0, 0.0, 0.0)
    from PIL import ImageColor
    try:
        p = ImageColor.getrgb(s)
    except ValueError:
        return default
    return (p[0] / 255, p[1] / 255, p[2] / 255, p[3] / 255 if len(p) > 3 else 1.0)


def to_hex(c, default: str = "#000000") -> str:
    r, g, b, _ = to_rgba(c, default=to_rgba(default))
    return "#{:02x}{:02x}{:02x}".format(*(int(round(v * 255)) for v in (r, g, b)))


_MATH_SPECIAL = str.maketrans({"\\": r"\backslash ", "{": r"\{", "}": r"\}", "_": r"\_", "^": r"\^{}",
                               "%": r"\%", "#": r"\#", "&": r"\&", "$": r"\$", "~": r"\sim ", " ": r"\ "})


_SUP = str.maketrans("0123456789+-−=()niy", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱʸ")
_SUB = str.maketrans("0123456789+-−=()aeoxhklmnpst", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜ")


_SUP_BACK = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9",
             "⁺": "+", "⁻": "-", "⁼": "=", "⁽": "(", "⁾": ")", "ⁿ": "n", "ⁱ": "i", "ʸ": "y"}
_SUB_BACK = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9",
             "₊": "+", "₋": "-", "₌": "=", "₍": "(", "₎": ")", "ₐ": "a", "ₑ": "e", "ₒ": "o", "ₓ": "x", "ₕ": "h",
             "ₖ": "k", "ₗ": "l", "ₘ": "m", "ₙ": "n", "ₚ": "p", "ₛ": "s", "ₜ": "t"}
_SCRIPT_RUN = re.compile("([" + "".join(_SUP_BACK) + "]+|[" + "".join(_SUB_BACK) + "]+)")


def _scripts_to_math(txt: str) -> List[Tuple[str, str]]:
    """Unicode super/subscripts → mathtext parts (inside a mathtext string the font fallback does not apply)."""
    out: List[Tuple[str, str]] = []
    for piece in _SCRIPT_RUN.split(txt):
        if not piece:
            continue
        if piece[0] in _SUP_BACK:
            out.append(("m", r"^{\mathregular{" + "".join(_SUP_BACK[c] for c in piece) + "}}"))
        elif piece[0] in _SUB_BACK:
            out.append(("m", r"_{\mathregular{" + "".join(_SUB_BACK[c] for c in piece) + "}}"))
        else:
            out.append(("t", piece))
    return out


def _unicode_script(txt: str, table) -> Optional[str]:
    out = txt.translate(table)
    return out if all(c != o or c in " " for c, o in zip(txt, out)) and txt.strip() else None


def mpl_text(s) -> str:
    """Plotly label (with a little HTML) → Matplotlib text with mathtext for italics, sub- and superscripts."""
    if s is None:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", str(s), flags=re.I)
    parts: List[Tuple[str, str]] = []  # (kind, text) with kind "t" (plain) or "m" (mathtext)
    style: List[str] = []
    for tok in re.split(r"(<[^>]+>)", s):
        if not tok:
            continue
        m = re.fullmatch(r"<\s*(/?)\s*([a-z]+)[^>]*>", tok, flags=re.I)
        if m:
            tag = m.group(2).lower()
            if m.group(1):
                if tag in style:
                    style.remove(tag)
            elif tag in ("i", "em", "b", "strong", "sub", "sup"):
                style.append({"em": "i", "strong": "b"}.get(tag, tag))
            continue
        txt = html.unescape(tok)
        if style and style[-1] in ("sub", "sup") and "i" not in style and "b" not in style:
            u = _unicode_script(txt, _SUP if style[-1] == "sup" else _SUB)
            if u is not None:  # plain Unicode super/subscripts: one editable text run, natural spacing
                parts.append(("t", u))
                continue
        if not style:
            parts.append(("t", txt.replace("$", r"\$")))
            continue
        for line_no, line in enumerate(txt.split("\n")):
            if line_no:
                parts.append(("t", "\n"))
            if not line:
                continue
            body = line.translate(_MATH_SPECIAL)
            font = r"\mathit" if "i" in style else r"\mathbf" if "b" in style else r"\mathregular"
            body = font + "{" + body + "}"
            if "sub" in style:
                body = "_{" + body + "}"
            elif "sup" in style:
                body = "^{" + body + "}"
            parts.append(("m", body))
    if any(kind == "m" for kind, _ in parts):
        parts = [q for kind, txt in parts for q in (_scripts_to_math(txt) if kind == "t" else [(kind, txt)])]
    out, math = [], []
    for kind, txt in parts + [("t", "")]:
        if kind == "m":
            math.append(txt)
            continue
        if math:
            out.append("$" + "".join(math) + "$")
            math = []
        out.append(txt)
    return "".join(out)


def _cmap(colorscale, reverse: bool = False):
    from matplotlib.colors import LinearSegmentedColormap
    from plotly.colors import get_colorscale
    cs = colorscale
    if isinstance(cs, str):
        cs = get_colorscale(cs)
    if not cs:
        cs = get_colorscale("Viridis")
    pts = [(float(p), to_rgba(c)) for p, c in cs]
    cm = LinearSegmentedColormap.from_list("plotly", pts)
    return cm.reversed() if reverse else cm


def _arr(v) -> Optional[np.ndarray]:
    if v is None:
        return None
    try:
        a = np.asarray(v, dtype=float)
    except (TypeError, ValueError):
        return np.asarray(v, dtype=object)
    return a


def _is_num(a) -> bool:
    return a is not None and a.dtype != object


# --------------------------------------------------------------------------------------
# Figure layout → Matplotlib axes
# --------------------------------------------------------------------------------------
def _axname(ref: str, letter: str) -> str:
    ref = ref or letter
    return letter + "axis" + ref[1:]


def _ref(name: str) -> str:
    return name[0] + name[5:]


def _build_axes(mfig, fig, font_pt: float):
    """Create one Matplotlib axes per Plotly subplot (+ twins for overlaying axes)."""
    lay = fig.layout
    pairs = []
    for t in fig.data:
        if "xaxis" not in t:
            continue
        p = (_axname(t.xaxis, "x"), _axname(t.yaxis, "y"))
        if p not in pairs:
            pairs.append(p)
    if not pairs:
        pairs = [("xaxis", "yaxis")]
    base_pairs, twins = [], []
    for xa, ya in pairs:
        ov = lay[ya].overlaying
        if ov:
            twins.append((xa, ya, _axname(ov, "y")))
            if (xa, _axname(ov, "y")) not in base_pairs:
                base_pairs.append((xa, _axname(ov, "y")))
        elif (xa, ya) not in base_pairs:
            base_pairs.append((xa, ya))

    def dom(name):
        d = lay[name].domain
        return tuple(d) if d else (0.0, 1.0)

    xdoms = sorted({dom(x) for x, _ in base_pairs})
    ydoms = sorted({dom(y) for _, y in base_pairs}, reverse=True)  # top row first
    gs = mfig.add_gridspec(len(ydoms), len(xdoms), width_ratios=[d[1] - d[0] for d in xdoms],
                           height_ratios=[d[1] - d[0] for d in ydoms])
    axes: Dict[Tuple[str, str], object] = {}
    for xa, ya in base_pairs:
        axes[(xa, ya)] = mfig.add_subplot(gs[ydoms.index(dom(ya)), xdoms.index(dom(xa))])
    for xa, ya, base in twins:
        axes[(xa, ya)] = axes[(xa, base)].twinx()
    # shared axes (make_subplots(shared_xaxes=True) uses `matches`)
    by_x: Dict[str, object] = {}
    by_y: Dict[str, object] = {}
    for (xa, ya), ax in axes.items():
        by_x.setdefault(xa, ax)
        by_y.setdefault(ya, ax)
    for (xa, ya), ax in axes.items():
        m = lay[xa].matches
        if m and _axname(m, "x") in by_x and by_x[_axname(m, "x")] is not ax:
            ax.sharex(by_x[_axname(m, "x")])
        m = lay[ya].matches
        if m and _axname(m, "y") in by_y and by_y[_axname(m, "y")] is not ax:
            ax.sharey(by_y[_axname(m, "y")])
    return axes, by_x, by_y


def _style_axis(ax, which: str, la, font_pt: float, twin: bool = False, snap: Optional[Dict] = None):
    """Axis look from the Plotly layout; `snap` (the axis as drawn on the page: range, tick values and labels in
    data units) makes the file show exactly the ticks and numbers of the screen."""
    from matplotlib import ticker
    axis = ax.xaxis if which == "x" else ax.yaxis
    log = la.type == "log"
    if log:
        (ax.set_xscale if which == "x" else ax.set_yscale)("log")
    lim_set = ax.set_xlim if which == "x" else ax.set_ylim
    if snap:
        lim_set(*snap["range"])
    elif la.range is not None and la.autorange is not True:
        lo, hi = la.range
        if lo is not None and hi is not None:
            lim_set(10 ** lo, 10 ** hi) if log else lim_set(lo, hi)
    elif la.autorange == "reversed":
        (ax.invert_xaxis if which == "x" else ax.invert_yaxis)()
    if la.rangemode == "tozero" and la.range is None and not snap:
        lo, hi = (ax.get_xlim() if which == "x" else ax.get_ylim())
        lim_set(min(lo, 0), max(hi, 0))
    # ticks
    # unset = the "simple_white" template default (outside); "" = no ticks
    direction = {"outside": "out", "inside": "in", None: "out"}.get(la.ticks, None)
    tl = (la.ticklen if la.ticklen is not None else 5) * PX
    tw = (la.tickwidth if la.tickwidth is not None else 1) * PX
    axis.set_tick_params(which="major", direction=direction or "out", length=tl if direction else 0, width=tw,
                         labelsize=font_pt)
    dt = la.dtick
    if snap:
        pass  # set below, after the defaults
    elif la.tickmode == "linear" and dt is not None:
        if log:
            if isinstance(dt, str) and dt.startswith("D"):
                axis.set_major_locator(ticker.LogLocator(10, subs=(1.0, 2.0, 5.0) if dt == "D2" else
                                                         tuple(range(1, 10))))
            else:
                axis.set_major_locator(ticker.LogLocator(base=10 ** float(dt)))
        else:
            axis.set_major_locator(ticker.MultipleLocator(float(dt), offset=float(la.tick0 or 0)))
    elif la.tickmode == "array" and la.tickvals is not None:
        axis.set_major_locator(ticker.FixedLocator(list(la.tickvals)))
        if la.ticktext is not None:
            axis.set_major_formatter(ticker.FixedFormatter([mpl_text(t) for t in la.ticktext]))
    mn = la.minor
    has_minor = mn is not None and (mn.ticks or "") != ""
    if has_minor:
        mdt = mn.dtick
        if snap:
            axis.set_minor_locator(ticker.FixedLocator(snap["minor"]))
        elif log:
            axis.set_minor_locator(ticker.LogLocator(10, subs=tuple(range(2, 10))))
        elif mdt is not None:
            axis.set_minor_locator(ticker.MultipleLocator(float(mdt), offset=float(mn.tick0 or 0)))
        else:
            axis.set_minor_locator(ticker.AutoMinorLocator(int(mn.nticks or 5)))
        mdir = {"outside": "out", "inside": "in"}.get(mn.ticks, "out")
        axis.set_tick_params(which="minor", direction=mdir, length=(mn.ticklen or 3) * PX, width=tw)
    else:
        axis.set_minor_locator(ticker.NullLocator())
    # tick labels
    fmt = la.tickformat or ""
    m = re.fullmatch(r",?\.(\d+)([fe%])", fmt)
    if m:
        d, kind = int(m.group(1)), m.group(2)
        if kind == "%":
            axis.set_major_formatter(ticker.PercentFormatter(1.0, decimals=d))
        else:
            axis.set_major_formatter(ticker.FormatStrFormatter(f"%.{d}{kind}"))
    elif log:
        if la.exponentformat in (None, "power", "e", "E"):
            axis.set_major_formatter(ticker.LogFormatterSciNotation())
        else:
            axis.set_major_formatter(ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    else:
        f = ticker.ScalarFormatter(useMathText=True)
        f.set_powerlimits((-3, 4))
        axis.set_major_formatter(f)
    if snap:
        axis.set_major_locator(ticker.FixedLocator(snap["vals"]))
        axis.set_major_formatter(ticker.FixedFormatter([mpl_text(t) for t in snap["text"]]))
    if la.showticklabels is False:
        axis.set_tick_params(labelbottom=False, labelleft=False, labelright=False, labeltop=False)
    # grid and lines
    if la.showgrid:
        ax.grid(True, axis=which, color=to_rgba(la.gridcolor or "#e6e6e6"), linewidth=0.6)
    sides = ("bottom", "top") if which == "x" else (("right",) if twin else ("left", "right"))
    lw = (la.linewidth if la.linewidth is not None else 1) * PX
    show = la.showline is not False
    for i, sd in enumerate(sides):
        sp = ax.spines[sd]
        sp.set_linewidth(lw)
        sp.set_color(to_rgba(la.linecolor or "black"))
        if i == 1 and not la.mirror:
            sp.set_visible(False if not twin else sp.get_visible())
        if not show:
            sp.set_visible(False)
    if la.side == "right" and which == "y":
        ax.yaxis.set_label_position("right")
        ax.yaxis.tick_right()
    title = la.title.text if la.title else None
    if title:
        tsize = (la.title.font.size * PX) if la.title.font and la.title.font.size else font_pt
        (ax.set_xlabel if which == "x" else ax.set_ylabel)(mpl_text(title), fontsize=tsize)
    if la.scaleanchor and not snap:  # with a snapshot the ranges already give the 1:1 scale of the screen
        ax.set_aspect("equal", adjustable="datalim")


# --------------------------------------------------------------------------------------
# Traces
# --------------------------------------------------------------------------------------
def _scatter(ax, t, idx: int, colorway: List[str], prev_line: Optional[Tuple]):
    x, y = _arr(t.x), _arr(t.y)
    if y is None:
        return None
    if x is None:
        x = np.arange(len(y), dtype=float)
    if not _is_num(x):  # categories
        x = np.arange(len(x), dtype=float)
    y = np.asarray(y, dtype=float) if _is_num(y) else np.arange(len(y), dtype=float)
    size, col, text = _arr(t.marker.size), t.marker.color, t.text
    if t.connectgaps and not np.isfinite(y).all():  # the line runs on over missing points
        keep = np.isfinite(y)
        size, col, text = (np.asarray(v)[keep] if v is not None and not isinstance(v, str) and np.ndim(v) else v
                           for v in (size, col, text))
        x, y = x[keep], y[keep]
    mode = t.mode or ("lines+markers" if len(y) < 20 else "lines")
    base = colorway[idx % len(colorway)]
    lcol = to_rgba(t.line.color or base)
    alpha = t.opacity if t.opacity is not None else 1.0
    label = mpl_text(t.name) if (t.showlegend is not False and t.name) else "_nolegend_"
    handle = None
    if t.fill in ("toself", "tozeroy", "tonexty", "tozerox"):
        fc = to_rgba(t.fillcolor) if t.fillcolor else (*lcol[:3], 0.5)
        if t.fill == "toself":
            handle = ax.fill(x, y, color=fc, linewidth=0, label=label if "lines" not in mode else "_nolegend_")[0]
        elif t.fill == "tozeroy":
            ax.fill_between(x, y, 0, color=fc, linewidth=0)
        elif t.fill == "tonexty" and prev_line is not None:
            px_, py_ = prev_line
            if len(px_) == len(x):
                ax.fill_between(x, py_, y, color=fc, linewidth=0)
    draw_line = "lines" in mode and (t.line.width is None or t.line.width > 0)
    draw_mk = "markers" in mode
    mk = t.marker
    sym = str(mk.symbol or "circle")
    opened = sym.endswith("-open") or sym.endswith("-open-dot")
    msym = _SYMBOL.get(sym.replace("-open-dot", "").replace("-open", "").replace("-dot", ""), "o")
    scalar_mk = (col is None or isinstance(col, str)) and (size is None or size.ndim == 0)
    if draw_line or (draw_mk and scalar_mk):
        kw = dict(color=lcol, alpha=alpha, label=label, zorder=2.5, linestyle="none")
        if draw_line:
            kw.update(linestyle=_DASH.get(t.line.dash or "solid", "-"),
                      linewidth=(t.line.width if t.line.width is not None else 2) * PX,
                      drawstyle={"hv": "steps-post", "vh": "steps-pre", "hvh": "steps-mid"}.get(t.line.shape or "",
                                                                                                "default"))
        if draw_mk and scalar_mk:
            mc = to_rgba(col or (t.line.color if draw_line else None) or base)
            mew = (mk.line.width if mk.line and mk.line.width is not None else (1.5 if opened else 0)) * PX
            mec = to_rgba(mk.line.color) if mk.line and mk.line.color else mc
            kw.update(marker=msym, markersize=(float(size) if size is not None else 6.0) * PX,
                      markerfacecolor="none" if opened else mc, markeredgecolor=mc if opened else mec,
                      markeredgewidth=mew)
        handle = ax.plot(x, y, **kw)[0]
        label = "_nolegend_"
    if draw_mk and not scalar_mk:
        s = ((size if size is not None and size.ndim else np.full(len(y), float(size) if size is not None
                                                                     else 6.0)) * PX) ** 2
        kw = {}
        c = _arr(col)
        if c is not None and _is_num(c):
            kw = dict(c=c, cmap=_cmap(mk.colorscale, bool(mk.reversescale)), vmin=mk.cmin, vmax=mk.cmax)
        elif c is not None:
            kw = dict(c=[to_rgba(v) for v in c])
        else:
            kw = dict(color=lcol)
        h = ax.scatter(x, y, s=s, marker=msym, alpha=alpha, label=label, zorder=3, linewidths=0, **kw)
        handle = handle or h
    ey = t.error_y
    if ey is not None and ey.visible is not False and ey.array is not None:
        err = np.asarray(ey.array, dtype=float)
        ax.errorbar(x, y, yerr=err, fmt="none", ecolor=lcol, elinewidth=1 * PX, capsize=3, zorder=2)
    if "text" in mode and text is not None:
        texts = [text] * len(x) if isinstance(text, str) else list(text)
        pos = (t.textposition or "middle center") if isinstance(t.textposition, (str, type(None))) else "top center"
        va = "bottom" if "top" in pos else "top" if "bottom" in pos else "center"
        ha = "left" if "right" in pos else "right" if "left" in pos else "center"
        off = (4 if ha == "left" else -4 if ha == "right" else 0, 4 if va == "bottom" else -4 if va == "top" else 0)
        fs = (t.textfont.size * PX) if t.textfont and t.textfont.size else None
        for xi, yi, tx in zip(x, y, texts):
            if np.isfinite(xi) and np.isfinite(yi) and tx not in (None, ""):
                ax.annotate(mpl_text(tx), (xi, yi), xytext=off, textcoords="offset points", ha=ha, va=va,
                            fontsize=fs)
    return handle, (x, y)


def _bars(ax, bars: List, colorway: List[str], barmode: str):
    cats: List = []
    for t, _ in bars:
        x = _arr(t.x)
        if x is not None and not _is_num(x):
            for v in x:
                if v not in cats:
                    cats.append(v)
    n = len(bars)
    width_all = 0.8
    bottoms: Dict = {}
    for k, (t, i) in enumerate(bars):
        x, y = _arr(t.x), _arr(t.y)
        horiz = t.orientation == "h"
        if horiz:
            x, y = y, x
        if x is None:
            x = np.arange(len(y), dtype=float)
        if not _is_num(x):
            pos = np.array([cats.index(v) for v in x], dtype=float)
            step = 1.0
        else:
            pos = np.asarray(x, dtype=float)
            d = np.diff(np.unique(pos))
            step = float(d.min()) if len(d) else 1.0
        y = np.asarray(y, dtype=float)
        w = width_all * step / (1 if barmode in ("stack", "relative", "overlay") else n)
        off = 0 if barmode in ("stack", "relative", "overlay") else (k - (n - 1) / 2) * w
        base = np.array([bottoms.get(p, 0.0) for p in pos]) if barmode in ("stack", "relative") else 0
        col = t.marker.color
        cols = [to_rgba(c) for c in col] if (col is not None and not isinstance(col, str)) else \
            to_rgba(col or colorway[i % len(colorway)])
        label = mpl_text(t.name) if t.name and t.showlegend is not False else "_nolegend_"
        if horiz:
            ax.barh(pos + off, y, height=w, left=base, color=cols, label=label, zorder=2)
        else:
            ax.bar(pos + off, y, width=w, bottom=base, color=cols, label=label, zorder=2)
        if barmode in ("stack", "relative"):
            for p, v in zip(pos, y):
                bottoms[p] = bottoms.get(p, 0.0) + (v if np.isfinite(v) else 0)
    if cats:
        if any(t.orientation == "h" for t, _ in bars):
            ax.set_yticks(range(len(cats)), [mpl_text(c) for c in cats])
        else:
            ax.set_xticks(range(len(cats)), [mpl_text(c) for c in cats])


def _grid_trace(mfig, ax, t, font_pt: float, beside: Optional[List] = None):
    x, y, z = _arr(t.x), _arr(t.y), np.asarray(t.z, dtype=float)
    if x is None:
        x = np.arange(z.shape[1], dtype=float)
    if y is None:
        y = np.arange(z.shape[0], dtype=float)
    cm = _cmap(t.colorscale, bool(t.reversescale))
    zmin = t.zmin if t.zmin is not None else np.nanmin(z)
    zmax = t.zmax if t.zmax is not None else np.nanmax(z)
    if t.type == "contour":
        c = t.contours
        if c is not None and c.start is not None and c.end is not None and c.size:
            levels = np.arange(c.start, c.end + c.size * 0.5, c.size)
        else:
            levels = np.linspace(zmin, zmax, int(t.ncontours or 15) + 1)
        zc = np.clip(np.ma.masked_invalid(z), levels[0], levels[-1])  # no "extend" arrows on the colour bar
        art = ax.contourf(x, y, zc, levels=levels, cmap=cm, vmin=zmin, vmax=zmax)
    else:
        art = ax.pcolormesh(x, y, np.ma.masked_invalid(z), cmap=cm, vmin=zmin, vmax=zmax, shading="nearest",
                            rasterized=False)
    if t.showscale is not False:
        # several maps side by side share one colour bar: it goes beside all of them
        cb = mfig.colorbar(art, ax=beside or ax, pad=0.02, extend="neither")
        title = t.colorbar.title.text if t.colorbar and t.colorbar.title else None
        if title:
            cb.set_label(mpl_text(title), fontsize=font_pt)
        from matplotlib import ticker
        cb.locator = ticker.MaxNLocator(6)
        cb.formatter = ticker.ScalarFormatter(useMathText=True)
        cb.update_ticks()
        cb.ax.tick_params(labelsize=font_pt, direction="out")
        alias = dict(t.colorbar.labelalias or {})
        if t.colorbar.showticklabels is False:
            cb.ax.tick_params(labelright=False)
        elif alias:  # single numbers removed
            cb.formatter = ticker.FuncFormatter(lambda v, _: alias.get(f"{v:g}", f"{v:g}"))
            cb.update_ticks()
        cb.outline.set_linewidth(1 * PX)


# --------------------------------------------------------------------------------------
# Shapes, annotations, legend
# --------------------------------------------------------------------------------------
def _transform(ax, xref: Optional[str], yref: Optional[str]):
    from matplotlib.transforms import blended_transform_factory
    xr, yr = xref or "x", yref or "y"
    tx = ax.transData if not ("domain" in xr or xr == "paper") else ax.transAxes
    ty = ax.transData if not ("domain" in yr or yr == "paper") else ax.transAxes
    return blended_transform_factory(tx, ty)


def _pick_axes(axes, by_x, by_y, xref, yref):
    xr = (xref or "x").replace(" domain", "")
    yr = (yref or "y").replace(" domain", "")
    xa = _axname(xr, "x") if xr != "paper" else None
    ya = _axname(yr, "y") if yr != "paper" else None
    if xa and ya and (xa, ya) in axes:
        return axes[(xa, ya)]
    if ya and ya in by_y:
        return by_y[ya]
    if xa and xa in by_x:
        return by_x[xa]
    return next(iter(axes.values()))


def _paper_spot(fig, axes, xref, yref, x: float, y: float):
    """Plotly's "paper" spans all subplots: (axes, x, y) with the paper coordinates turned into fractions of the
    subplot they fall in, or None if there is nothing to turn."""
    px, py = xref == "paper", yref == "paper"
    if len(axes) < 2 or not (px or py):
        return None

    def dom(name):
        d = fig.layout[name].domain
        return tuple(d) if d else (0.0, 1.0)

    def miss(v, d):
        return max(d[0] - v, v - d[1], 0.0)

    best = None
    for (xa, ya), ax in axes.items():
        if fig.layout[ya].overlaying or (not px and xa != _axname(xref.replace(" domain", ""), "x")) or (
                not py and ya != _axname(yref.replace(" domain", ""), "y")):
            continue
        off = (miss(x, dom(xa)) if px else 0.0) + (miss(y, dom(ya)) if py else 0.0)
        if best is None or off < best[0] - 1e-9:
            best = (off, ax, dom(xa), dom(ya))
    if best is None:
        return None
    _, ax, dx, dy = best
    return (ax, (x - dx[0]) / (dx[1] - dx[0]) if px else x, (y - dy[0]) / (dy[1] - dy[0]) if py else y)


def _shapes(fig, axes, by_x, by_y):
    from matplotlib.patches import Rectangle
    for sh in fig.layout.shapes or ():
        if sh.visible is False:
            continue
        ax = _pick_axes(axes, by_x, by_y, sh.xref, sh.yref)
        # lines placed relative to the frame (e.g. the frame edges Hecaion draws) must not be cut at its border
        rel = any("domain" in (r or "") or r == "paper" for r in (sh.xref, sh.yref))
        tr = _transform(ax, sh.xref, sh.yref)
        ls = _DASH.get((sh.line.dash if sh.line else None) or "solid", "-")
        lw = ((sh.line.width if sh.line and sh.line.width is not None else 2) * PX)
        lc = to_rgba(sh.line.color if sh.line and sh.line.color else "#444")
        op = sh.opacity if sh.opacity is not None else 1.0
        z = 0.5 if sh.layer == "below" else 4
        if sh.type == "line":
            ax.plot([sh.x0, sh.x1], [sh.y0, sh.y1], transform=tr, color=lc, linewidth=lw, linestyle=ls,
                    alpha=op, zorder=z, label="_nolegend_", scalex=False, scaley=False, clip_on=not rel,
                    solid_capstyle="projecting" if rel else "butt")
        elif sh.type == "rect":
            fc = to_rgba(sh.fillcolor) if sh.fillcolor else (0, 0, 0, 0)
            ax.add_patch(Rectangle((sh.x0, sh.y0), sh.x1 - sh.x0, sh.y1 - sh.y0, transform=tr, facecolor=fc,
                                   edgecolor=lc if lw > 0 else "none", linewidth=lw, alpha=op, zorder=z))


def _annotations(fig, axes, by_x, by_y, font_pt: float):
    for an in fig.layout.annotations or ():
        if not an.text or an.visible is False:
            continue
        ax = _pick_axes(axes, by_x, by_y, an.xref, an.yref)
        tr = _transform(ax, an.xref, an.yref)
        xr, yr = an.xref or "x", an.yref or "y"
        x = an.x if an.x is not None else 0.5
        y = an.y if an.y is not None else 0.5
        spot = _paper_spot(fig, axes, xr, yr, x, y)
        if spot:
            ax, x, y = spot
            tr = _transform(ax, xr, yr)
        if "domain" not in xr and xr != "paper" and fig.layout[_axname(xr, "x")].type == "log":
            x = 10 ** x  # Plotly gives annotation positions on log axes in log10 units
        if "domain" not in yr and yr != "paper" and fig.layout[_axname(yr, "y")].type == "log":
            y = 10 ** y
        fs = (an.font.size * PX) if an.font and an.font.size else font_pt * 0.9
        color = to_rgba(an.font.color) if an.font and an.font.color else "black"
        ha = {"left": "left", "right": "right"}.get(an.xanchor or "", "center")
        va = {"top": "top", "bottom": "bottom"}.get(an.yanchor or "", "center")
        if an.showarrow is not False:
            dx = (an.ax if an.ax is not None else -10) * PX
            dy = -(an.ay if an.ay is not None else -30) * PX
            ax.annotate(mpl_text(an.text), (x, y), xycoords=tr, xytext=(dx, dy), textcoords="offset points",
                        fontsize=fs, color=color, ha="center", va="center",
                        arrowprops=dict(arrowstyle="-|>", color=color, lw=1 * PX, shrinkA=2, shrinkB=2))
        else:
            dx, dy = (an.xshift or 0) * PX, (an.yshift or 0) * PX
            ax.annotate(mpl_text(an.text), (x, y), xycoords=tr, xytext=(dx, dy), textcoords="offset points",
                        fontsize=fs, color=color, ha=ha, va=va)


def _legend(mfig, fig, axes, font_pt: float):
    handles, labels = [], []
    for ax in axes.values():
        h, lab = ax.get_legend_handles_labels()
        for hh, ll in zip(h, lab):
            if ll not in labels:
                handles.append(hh)
                labels.append(ll)
    lay = fig.layout
    shown = [t for t in fig.data if t.showlegend is not False and t.name and t.visible is not False]
    if lay.showlegend is False or not handles or (lay.showlegend is None and len(shown) < 2):
        return
    lg = lay.legend
    fs = (lg.font.size * PX) if lg and lg.font and lg.font.size else font_pt
    title = mpl_text(lg.title.text) if lg and lg.title and lg.title.text else None
    horiz = lg is not None and lg.orientation == "h"
    kw = dict(fontsize=fs, title=title, title_fontsize=fs, frameon=False, handlelength=1.8,
              ncol=len(handles) if horiz else 1)
    inside = lg is not None and lg.x is not None and lg.y is not None and 0 <= lg.x <= 1 and 0 <= lg.y <= 1
    if inside:
        ya = {"top": "upper", "bottom": "lower", "middle": "center"}.get(lg.yanchor or "auto",
                                                                        "upper" if lg.y > 0.5 else "lower")
        xa = {"left": "left", "right": "right", "center": "center"}.get(lg.xanchor or "auto",
                                                                       "left" if lg.x < 0.5 else "right")
        loc = "center" if ya == "center" and xa == "center" else f"{ya} {xa}".replace("center center", "center")
        ax, x, y = _paper_spot(fig, axes, "paper", "paper", lg.x, lg.y) or (next(iter(axes.values())), lg.x, lg.y)
        if len(axes) > 1:  # above the curves of the second y axis
            ax = next((a for (xa, ya), a in reversed(axes.items()) if a.get_position().bounds == ax.get_position().bounds), ax)
        ax.legend(handles, labels, loc=loc, bbox_to_anchor=(x, y), borderaxespad=0, alignment="left", **kw)
    else:
        mfig.legend(handles, labels, loc="outside lower center" if horiz else "outside right upper", **kw)


def _blend(c, bg):
    r, g, b, a = c
    return (r * a + bg[0] * (1 - a), g * a + bg[1] * (1 - a), b * a + bg[2] * (1 - a), 1.0)


def _flatten_alpha(mfig, bg):
    """PostScript has no transparency: replace semi-transparent colours by the same colour over the background."""
    from matplotlib.collections import Collection
    from matplotlib.colors import to_rgba as rgba
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    for art in mfig.findobj():
        a = art.get_alpha() if hasattr(art, "get_alpha") else None
        if isinstance(art, Line2D):
            for get, put in (("get_color", "set_color"), ("get_markerfacecolor", "set_markerfacecolor"),
                             ("get_markeredgecolor", "set_markeredgecolor")):
                c = getattr(art, get)()
                if isinstance(c, str) and c == "none":
                    continue
                c = rgba(c, a)
                if c[3] < 1:
                    getattr(art, put)(_blend(c, bg))
            art.set_alpha(None)
        elif isinstance(art, Patch):
            for get, put in (("get_facecolor", "set_facecolor"), ("get_edgecolor", "set_edgecolor")):
                c = getattr(art, get)()
                if c[3] < 1 and c[3] > 0:
                    getattr(art, put)(_blend(c, bg))
            art.set_alpha(None)
        elif isinstance(art, Collection):
            fc = art.get_facecolor()
            if len(fc) and (fc[:, 3] < 1).any():
                art.set_facecolor([_blend(tuple(c), bg) if 0 < c[3] < 1 else tuple(c) for c in fc])
                art.set_alpha(None)


def _usable_font(family: str) -> str:
    """The font asked for if this computer has it, else its free equivalent if that one is installed."""
    from matplotlib import font_manager
    for name in (family, _FREE_FONT.get(family)):
        if name:
            try:
                font_manager.findfont(name, fallback_to_default=False)
                return name
            except ValueError:
                pass
    return family


# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------
def _need_matplotlib():
    """The browser version of the app (folder web/) starts without Matplotlib: it is in a pack of its own, unpacked
    when the first file is made. Everywhere else Matplotlib is simply installed."""
    if sys.platform != "emscripten":
        return
    import importlib
    import importlib.util
    if importlib.util.find_spec("matplotlib"):
        return
    import tarfile

    import js
    req = js.XMLHttpRequest.new()
    version = js.URLSearchParams.new(js.location.search).get("export") or ""
    req.open("GET", js.URL.new(f"../pack/export.bin?v={version}", js.location.href).href, False)
    req.responseType = "arraybuffer"
    req.send()
    if req.status != 200:
        raise RuntimeError(f"export.bin: {req.status}")
    with tarfile.open(fileobj=io.BytesIO(req.response.to_bytes()), mode="r:*") as tar:
        tar.extractall("/")
    importlib.invalidate_caches()


def render(fig, fmt: str = "svg", width_px: int = 800, height_px: int = 600,
           frame_px: Optional[Tuple[float, float]] = None, snap: Optional[Dict] = None,
           hidden_ticks: Optional[List[Dict]] = None) -> bytes:
    """Draw a Plotly figure with Matplotlib and return the file bytes (fmt: svg, eps, pdf or png).

    frame_px: size of the axes frame (all subplots together) in CSS px; the figure grows or shrinks around it so
    that the frame in the file has this size whatever the labels need. snap: the plot as drawn on the page
    (ui/components/figsize: axis ranges, tick values, tick labels). hidden_ticks: tick marks the user removed
    ({"ax": "xaxis", "val": 0.5, "minor": False}); their numbers stay."""
    _need_matplotlib()
    import matplotlib
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    lay = fig.layout
    asked = (lay.font.family if lay.font and lay.font.family else "Arial").split(",")[0].strip().strip("'\"")
    family = _usable_font(asked)
    font_pt = ((lay.font.size if lay.font and lay.font.size else 12)) * PX
    colorway = list(lay.colorway or (lay.template.layout.colorway if lay.template and lay.template.layout and
                                     lay.template.layout.colorway else None) or
                    ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
                     "#bcbd22", "#17becf"])
    # a list of families = per-glyph fallback (Arial has no ⁴ ⁺ ₁₀ ...; DejaVu Sans has them)
    rc = {"font.family": [family, "Arial", "Helvetica", "DejaVu Sans"], "font.size": font_pt,
          "mathtext.fontset": "custom", "mathtext.rm": family, "mathtext.it": f"{family}:italic",
          "mathtext.bf": f"{family}:bold", "mathtext.sf": family, "mathtext.fallback": "stixsans",
          "svg.fonttype": "none", "ps.fonttype": 42, "pdf.fonttype": 42, "axes.unicode_minus": True,
          "axes.linewidth": 1 * PX, "legend.borderaxespad": 0.3, "figure.dpi": 96, "savefig.dpi": 300}
    with matplotlib.rc_context(rc):
        mfig = Figure(figsize=(width_px / 96, height_px / 96), layout="constrained")
        mfig.patch.set_facecolor(to_rgba(lay.paper_bgcolor or "white"))
        axes, by_x, by_y = _build_axes(mfig, fig, font_pt)
        bars: Dict[Tuple[str, str], List] = {}
        prev = None
        n_scales = sum(t.type in ("heatmap", "contour") and t.showscale is not False for t in fig.data)
        for i, t in enumerate(fig.data):
            if t.visible in (False, "legendonly") or "xaxis" not in t:
                continue
            key = (_axname(t.xaxis, "x"), _axname(t.yaxis, "y"))
            ax = axes.get(key) or next(iter(axes.values()))
            if t.type in ("scatter", "scattergl"):
                res = _scatter(ax, t, i, colorway, prev)
                if res:
                    prev = res[1]
            elif t.type == "bar":
                bars.setdefault(key, []).append((t, i))
            elif t.type in ("heatmap", "contour"):
                maps = list(axes.values())
                _grid_trace(mfig, ax, t, font_pt, beside=maps if len(maps) > 1 and n_scales == 1 else None)
        for key, lst in bars.items():
            _bars(axes[key], lst, colorway, lay.barmode or "group")
        _shapes(fig, axes, by_x, by_y)
        _annotations(fig, axes, by_x, by_y, font_pt)
        snap_axes = (snap or {}).get("axes") or {}
        for (xa, ya), ax in axes.items():
            twin = bool(lay[ya].overlaying)
            if not twin:
                _style_axis(ax, "x", lay[xa], font_pt, snap=snap_axes.get(xa))
            _style_axis(ax, "y", lay[ya], font_pt, twin=twin, snap=snap_axes.get(ya))
            ax.set_facecolor(to_rgba(lay.plot_bgcolor or "white"))
            if twin:
                ax.spines["left"].set_visible(False)
        # x axes of upper rows that share the bottom axis keep their ticks but drop the tick labels
        for (xa, ya), ax in axes.items():
            if lay[xa].matches and not (lay[xa].title and lay[xa].title.text):
                ax.tick_params(axis="x", labelbottom=False)
        if lay.title and lay.title.text:
            mfig.suptitle(mpl_text(lay.title.text), fontsize=font_pt * 1.1)
        _legend(mfig, fig, axes, font_pt)
        if hidden_ticks:
            _hide_ticks(axes, hidden_ticks)
        if frame_px:
            FigureCanvasAgg(mfig)
            _fit_frame(mfig, axes, frame_px)
            # keep that layout: another backend measures text a little differently and would shift the frame again
            mfig.set_layout_engine("none")
        if fmt in ("eps", "ps"):
            _flatten_alpha(mfig, to_rgba(lay.plot_bgcolor or "white"))
        buf = io.BytesIO()
        mfig.savefig(buf, format=fmt, facecolor=mfig.get_facecolor(),
                     metadata={"Creator": "Hecaion"} if fmt in ("svg", "pdf", "eps") else None)
    out = buf.getvalue()
    if fmt == "svg" and family != asked:  # an SVG only names its fonts: name the one asked for, most computers have it
        out = out.replace(family.encode(), asked.encode())
    return out


def _frame_size(mfig, axes) -> Tuple[float, float]:
    """Width and height (CSS px) of the box around all axes frames."""
    mfig.draw_without_rendering()
    boxes = [ax.get_position() for ax in axes.values()]
    w_in, h_in = mfig.get_size_inches()
    x0, x1 = min(b.x0 for b in boxes), max(b.x1 for b in boxes)
    y0, y1 = min(b.y0 for b in boxes), max(b.y1 for b in boxes)
    return (x1 - x0) * w_in * 96, (y1 - y0) * h_in * 96


def _fit_frame(mfig, axes, frame_px: Tuple[float, float], tries: int = 5):
    """Resize the figure until the axes frame has the size asked for (constrained layout puts labels around it)."""
    tw, th = float(frame_px[0]), float(frame_px[1])
    for _ in range(tries):
        fw, fh = _frame_size(mfig, axes)
        if abs(fw - tw) < 0.5 and abs(fh - th) < 0.5:
            break
        w_in, h_in = mfig.get_size_inches()
        mfig.set_size_inches(max(w_in + (tw - fw) / 96, 0.5), max(h_in + (th - fh) / 96, 0.5))


def _hide_ticks(axes, items: List[Dict]):
    """Drop single tick marks (their numbers stay)."""
    from matplotlib import ticker

    def close(a, b):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))

    done = set()
    for (xa, ya), ax in axes.items():
        for name, axis in ((xa, ax.xaxis), (ya, ax.yaxis)):
            if (name, id(ax)) in done:
                continue
            done.add((name, id(ax)))
            hid = [it for it in items if it.get("ax") == name]
            if not hid:
                continue
            minor = [it["val"] for it in hid if it.get("minor")]
            if minor:
                locs = [v for v in axis.get_minorticklocs() if not any(close(v, h) for h in minor)]
                axis.set_minor_locator(ticker.FixedLocator(locs))
            major = [it["val"] for it in hid if not it.get("minor")]
            if major:
                locs = list(axis.get_majorticklocs())
                for loc, tick in zip(locs, axis.get_major_ticks(len(locs))):
                    if any(close(loc, h) for h in major):
                        tick.tick1line.set_visible(False)
                        tick.tick2line.set_visible(False)


def figure_csv(fig) -> bytes:
    """The data drawn in a figure, as CSV (one x/y column pair per curve; a matrix for heatmaps/contours)."""
    lay = fig.layout

    def title(ax_name):
        la = lay[ax_name]
        return re.sub(r"<[^>]+>", "", (la.title.text or "") if la.title else "").strip()

    grid = [t for t in fig.data if t.type in ("heatmap", "contour") and t.visible is not False]
    if grid:
        out = []
        for t in grid:  # one matrix per map, one below the other
            z = np.asarray(t.z, dtype=float)
            x = _arr(t.x) if t.x is not None else np.arange(z.shape[1])
            y = _arr(t.y) if t.y is not None else np.arange(z.shape[0])
            df = pd.DataFrame(z, index=pd.Index(y, name=f"{title('yaxis')} \\ {title('xaxis')}"), columns=list(x))
            out.append((f"{t.name}\n" if len(grid) > 1 and t.name else "") + df.to_csv())
        return "\n".join(out).encode("utf-8-sig")
    cols = []
    used: Dict[str, int] = {}
    for i, t in enumerate(fig.data):
        if t.type not in ("scatter", "scattergl", "bar") or t.y is None or t.visible is False:
            continue
        name = re.sub(r"<[^>]+>", "", t.name or f"#{i + 1}")
        used[name] = used.get(name, 0) + 1
        if used[name] > 1:
            name = f"{name} ({used[name]})"
        xa, ya = _axname(t.xaxis, "x"), _axname(t.yaxis, "y")
        x = t.x if t.x is not None else list(range(len(t.y)))
        cols.append(pd.Series(list(x), name=f"{name} | {title(xa) or 'x'}"))
        cols.append(pd.Series(list(t.y), name=f"{name} | {title(ya) or 'y'}"))
    if not cols:
        return b""
    return pd.concat(cols, axis=1).to_csv(index=False).encode("utf-8-sig")
