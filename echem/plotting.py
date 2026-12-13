"""Publication-style Plotly helpers shared by all pages.

The default look follows the figures of Nature journals: Arial, thin black frame with short outward ticks and no grid,
a few muted colours, the legend inside the frame without a box (ui/common.show_fig calls place_legend), and a single
hue fading out for the cycles of one cell.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

import numpy as np
import plotly.graph_objects as go
from plotly.colors import qualitative, sample_colorscale

DEFAULT_STYLE: Dict = {
    "font_family": "Arial",
    "font_size": 16,
    "line_width": 2.0,
    "marker_size": 6,
    "colorscale": "Nature",
    "palette": "Nature",  # 'Gradient' (from colorscale) or a qualitative palette name
    "contour_scale": "Blue–white–red",
    "show_grid": False,
    "height": 520,
    "export_format": "png",
    "export_scale": 4,
    "ticks": "outside",
    "frame": "box",  # "box": four edges, "L": left and bottom only
    "legend": "auto",  # inside the frame where it hides nothing, else on the right; see LEGEND_PLACES
}

# colours of the figures in Nature and Nature Energy
BLUE, RED, GREEN, PURPLE, ORANGE, TEAL = "#306FB7", "#DB4F45", "#367843", "#6A70CA", "#E8913A", "#377E7F"
PINK, GREY = "#C2669B", "#535353"
NATURE = [BLUE, RED, GREEN, ORANGE, GREY, PURPLE, PINK, TEAL]
NATURE_FADE = ["#A82A24", "#DB4F45", "#EE817D", "#F4BAB9"]  # cycles of one cell, first to last

QUALITATIVE = {
    "Nature": NATURE,
    "Plotly": qualitative.Plotly,
    "D3": qualitative.D3,
    "Set1": qualitative.Set1,
    "Dark2": qualitative.Dark2,
    "Bold": qualitative.Bold,
    "Safe": qualitative.Safe,
}

# colour scales of Hecaion on top of the Plotly ones
SCALES = {
    "Nature": ["#2B5EA8", "#6A70CA", "#B0609F", "#DB4F45", "#F0A04B"],
    "Blue–white–red": ["#24549C", "#7BAAD6", "#F7F7F7", "#EE8F82", "#C3322B"],
}

SEQUENTIAL = list(SCALES) + ["Viridis", "Plasma", "Inferno", "Magma", "Cividis", "Turbo", "Jet", "Rainbow", "Blues",
                             "Reds", "Greys", "Spectral", "RdBu", "Portland", "Electric", "Hot"]

LEGEND_PLACES = ["auto", "right", "tr", "tl", "br", "bl"]


def color_scale(name):
    """Plotly colour scale of a name in SEQUENTIAL (anything else is returned as it is)."""
    cols = SCALES.get(name) if isinstance(name, str) else None
    return [[k / (len(cols) - 1), c] for k, c in enumerate(cols)] if cols else name


def _sample(colors, points) -> List[str]:
    """Colours at the given places (0 … 1) of a list of hex colours or a named Plotly scale."""
    if isinstance(colors, str):
        return sample_colorscale(colors, points)
    rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colors], float)
    x = np.linspace(0, 1, len(colors))
    return ["#{:02x}{:02x}{:02x}".format(*(int(round(np.interp(p, x, rgb[:, k]))) for k in range(3))) for p in points]


def series_colors(n: int, style: Optional[Dict] = None, ordered: bool = False) -> List[str]:
    """Colours of n curves. ordered: they are steps of one series (the cycles of one cell), not different samples."""
    s = {**DEFAULT_STYLE, **(style or {})}
    if n <= 0:
        return []
    if s["palette"] == "Nature":
        if ordered and n > 1:
            return _sample(NATURE_FADE, np.linspace(0, 1, n))
        if n > len(NATURE):
            return _sample(SCALES["Nature"], np.linspace(0, 1, n))
    if s["palette"] != "Gradient" and s["palette"] in QUALITATIVE:
        pal = QUALITATIVE[s["palette"]]
        return [pal[i % len(pal)] for i in range(n)]
    scale = SCALES.get(s["colorscale"], s["colorscale"])
    if n == 1:
        return _sample(scale, [0.0 if s["colorscale"] in SCALES else 0.15])
    return _sample(scale, list(np.linspace(0.0, 1.0 if s["colorscale"] in SCALES else 0.92, n)))


def marker_px(style: Dict, plus: float = 0) -> float:
    """Marker size of the plot style, some px larger or smaller; size 0 (no markers) stays 0."""
    return max(style["marker_size"] + plus, 1) if style["marker_size"] > 0 else 0


def line_px(style: Dict, plus: float = 0) -> float:
    """Line width of the plot style, some px thicker; width 0 (no lines) stays 0."""
    return style["line_width"] + plus if style["line_width"] > 0 else 0


def style_fig(fig: go.Figure, xtitle: Optional[str] = None, ytitle: Optional[str] = None,
              style: Optional[Dict] = None, height: Optional[int] = None, legend_title: Optional[str] = None,
              equal_aspect: bool = False) -> go.Figure:
    s = {**DEFAULT_STYLE, **(style or {})}
    fig.update_layout(
        template="simple_white",
        font=dict(family=s["font_family"], size=s["font_size"], color="black"),
        height=height or s["height"],
        margin=dict(l=70, r=30, t=50, b=60),
        colorway=series_colors(8, s),
        legend=dict(bgcolor="rgba(255,255,255,0)", borderwidth=0, font=dict(size=s["font_size"] - 2), tracegroupgap=0,
                    title=dict(text=legend_title) if legend_title else None),
        hovermode="closest",
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    axis = dict(showline=True, mirror=s["frame"] != "L", ticks=s["ticks"], linewidth=1, linecolor="black",
                showgrid=s["show_grid"], gridcolor="#e6e6e6", zeroline=False, ticklen=5, tickwidth=1,
                tickcolor="black", minor=dict(ticks=""), exponentformat="power")
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if xtitle is not None:
        fig.update_layout(xaxis_title=xtitle)
    if ytitle is not None:
        fig.update_layout(yaxis_title=ytitle)
    if equal_aspect:
        # 1:1 scale; the frame keeps the size the user gives it and one axis range is stretched instead
        # (away from the origin: to the right / to the top)
        fig.update_yaxes(scaleanchor="x", scaleratio=1, constrain="range", constraintoward="bottom")
        fig.update_xaxes(constrain="range", constraintoward="left")
    return fig


def plotly_config(style: Optional[Dict] = None, filename: str = "figure") -> Dict:
    s = {**DEFAULT_STYLE, **(style or {})}
    return {
        "displaylogo": False,
        "toImageButtonOptions": {"format": s["export_format"], "filename": filename, "scale": s["export_scale"]},
        "modeBarButtonsToAdd": ["drawline", "drawopenpath", "eraseshape"],
    }


def contour_figure(x: np.ndarray, y: np.ndarray, z: np.ndarray, xtitle: str, ytitle: str, ztitle: str,
                   style: Optional[Dict] = None, mode: str = "contour", ncontours: int = 30,
                   log_x: bool = False, zmin: Optional[float] = None, zmax: Optional[float] = None,
                   colorscale: Optional[str] = None, reverse: bool = False, smoothing: bool = True,
                   symmetric: bool = False) -> go.Figure:
    """Contour / heatmap of z[len(y), len(x)]."""
    s = {**DEFAULT_STYLE, **(style or {})}
    cs = color_scale(colorscale or s["contour_scale"])
    z = np.asarray(z, float)
    if symmetric:
        m = np.nanmax(np.abs(z)) if np.isfinite(z).any() else 1.0
        zmin, zmax = -m, m
    xs = np.log10(x) if log_x else x
    common = dict(x=xs, y=y, z=z, colorscale=cs, reversescale=reverse, zmin=zmin, zmax=zmax,
                  colorbar=dict(title=dict(text=ztitle, side="right"), thickness=14, outlinewidth=1,
                                outlinecolor="black", ticks="outside", ticklen=4, tickwidth=1,
                                exponentformat="power"))
    if mode == "heatmap":
        tr = go.Heatmap(**common, zsmooth="best" if smoothing else False)
    else:
        tr = go.Contour(**common, ncontours=ncontours, contours=dict(coloring="fill", showlines=False),
                        line=dict(width=0), connectgaps=False)
        if zmin is not None and zmax is not None:
            tr.update(autocontour=False, contours=dict(start=zmin, end=zmax, size=(zmax - zmin) / ncontours,
                                                       coloring="fill", showlines=False))
    fig = go.Figure(tr)
    style_fig(fig, xtitle=("log₁₀ " + xtitle) if log_x else xtitle, ytitle=ytitle, style=style)
    fig.update_xaxes(showline=True, mirror=True, ticks="outside")
    fig.update_yaxes(showline=True, mirror=True, ticks="outside")
    return fig


def waterfall_figure(x: np.ndarray, ys: Sequence[np.ndarray], labels: Sequence[str], offset: float,
                     xtitle: str, ytitle: str, style: Optional[Dict] = None, log_x: bool = False) -> go.Figure:
    fig = go.Figure()
    cols = series_colors(len(ys), style)
    s = {**DEFAULT_STYLE, **(style or {})}
    for k, (y, lab) in enumerate(zip(ys, labels)):
        fig.add_trace(go.Scatter(x=x, y=np.asarray(y) + k * offset, mode="lines", name=str(lab),
                                 line=dict(color=cols[k], width=s["line_width"])))
    style_fig(fig, xtitle, ytitle, style)
    if log_x:
        fig.update_xaxes(type="log")
    return fig


# --------------------------------------------------------------------------------------
# Legend inside the frame
# --------------------------------------------------------------------------------------
_TAG = re.compile(r"<[^>]+>")


def _axname(ref, letter: str) -> str:
    return letter + "axis" + (ref or letter)[1:]


def _values(v, log: bool):
    """Numbers of a trace in axis units (log10 for a log axis); None for categories or no data."""
    if v is None:
        return None
    try:
        v = np.asarray(v, dtype=float).ravel()
    except (TypeError, ValueError):
        return None
    if log:
        out = np.full(len(v), np.nan)
        np.log10(v, out=out, where=v > 0)
        return out
    return v


def _domain(lay, ref, letter: str):
    """Place of an axis in the figure (fractions); an overlaid axis takes that of the axis below it."""
    ax = _axname(ref, letter)
    if lay[ax].overlaying:
        ax = _axname(lay[ax].overlaying, letter)
    d = lay[ax].domain
    return tuple(d) if d else (0.0, 1.0)


def _legend_rows(fig, label) -> List[str]:
    rows, seen = [], set()
    for t in fig.data:
        if t.showlegend is False or t.visible in (False, "legendonly") or not t.name or t.type not in (
                "scatter", "scattergl", "bar"):
            continue
        if t.legendgroup and (t.legendgroup, t.name) in seen:
            continue
        seen.add((t.legendgroup, t.name))
        rows.append(_TAG.sub("", str(label(t.name))))
    return rows


def _drawn(fig, w: float, h: float):
    """What the plot covers, in a frame of w × h px. Returns (mask of 4-px cells, [subplot boxes in px]) or None for
    plots whose layout cannot be worked out here (bars, maps, categories). Row 0 of the mask is the bottom."""
    lay = fig.layout
    cell = 4.0
    mask = np.zeros((int(h / cell) + 1, int(w / cell) + 1), dtype=bool)
    traces = []
    for t in fig.data:
        if t.visible in (False, "legendonly"):
            continue
        if t.type not in ("scatter", "scattergl"):
            return None
        xa, ya = _axname(t.xaxis, "x"), _axname(t.yaxis, "y")
        x, y = _values(t.x, lay[xa].type == "log"), _values(t.y, lay[ya].type == "log")
        if x is None or y is None or len(x) != len(y):
            return None
        if len(x) > 4000:
            k = np.linspace(0, len(x) - 1, 4000).astype(int)
            x, y = x[k], y[k]
        ok = np.isfinite(x) & np.isfinite(y)
        traces.append((t, xa, ya, np.where(ok, x, np.nan), np.where(ok, y, np.nan)))
    if not traces:
        return None

    def group(ax):  # axes that share their range
        m = lay[ax].matches
        return _axname(m, m[0]) if m else ax

    def dom(ax):
        return _domain(lay, ax[0] + ax[5:], ax[0])

    span = {}
    for _, xa, ya, x, y in traces:
        for ax, v in ((xa, x), (ya, y)):
            v = v[np.isfinite(v)]
            if len(v):
                lo, hi = span.get(group(ax), (np.inf, -np.inf))
                span[group(ax)] = (min(lo, v.min()), max(hi, v.max()))
    marks = {group(xa) for t, xa, _, _, _ in traces if "markers" in (t.mode or "lines")}
    for ax, (lo, hi) in list(span.items()):
        la = lay[ax]
        if la.range is not None and None not in la.range:
            span[ax] = tuple(float(v) for v in la.range)
            continue
        if la.rangemode == "tozero":
            lo, hi = min(lo, 0.0), max(hi, 0.0)
        pad = (hi - lo) * 0.055 or abs(hi) * 0.1 or 1.0
        if ax[0] == "x" and ax not in marks:
            pad = 0.0
        span[ax] = (lo - pad, hi + pad) if la.autorange != "reversed" else (hi + pad, lo - pad)
    for ax in list(span):  # 1:1 plots: one range is stretched, to the right or to the top
        anchor = lay[ax].scaleanchor
        if ax[0] != "y" or not anchor or group(_axname(anchor, "x")) not in span:
            continue
        xn = group(_axname(anchor, "x"))
        (x0, x1), (y0, y1) = span[xn], span[ax]
        ux = (x1 - x0) / ((dom(xn)[1] - dom(xn)[0]) * w)
        uy = (y1 - y0) / ((dom(ax)[1] - dom(ax)[0]) * h)
        u = max(ux, uy)
        span[xn] = (x0, x0 + u * (dom(xn)[1] - dom(xn)[0]) * w)
        span[ax] = (y0, y0 + u * (dom(ax)[1] - dom(ax)[0]) * h)

    def px(ax, v):
        lo, hi = span.get(group(ax), (0.0, 1.0))
        d0, d1 = dom(ax)
        return (d0 + (np.asarray(v, float) - lo) / ((hi - lo) or 1.0) * (d1 - d0)) * (w if ax[0] == "x" else h)

    def put(X, Y):
        ok = np.isfinite(X) & np.isfinite(Y)
        i, j = (Y[ok] / cell).astype(int), (X[ok] / cell).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < mask.shape[0]) & (j < mask.shape[1])
        mask[i[ok], j[ok]] = True

    for t, xa, ya, x, y in traces:
        X, Y = px(xa, x), px(ya, y)
        put(X, Y)
        mode = t.mode or ("lines" if len(x) > 20 else "lines+markers")
        if "lines" in mode and len(x) > 1:
            gap = np.nanmax(np.r_[0.0, np.hypot(np.diff(np.clip(X, -w, 2 * w)), np.diff(np.clip(Y, -h, 2 * h)))])
            for f in np.linspace(0, 1, int(min(gap / cell, 300)) + 1)[:-1]:
                put(X[:-1] + f * np.diff(X), Y[:-1] + f * np.diff(Y))
        if t.fill and t.fill != "none":
            for c in range(mask.shape[1]):
                yy = Y[(X >= c * cell) & (X < (c + 1) * cell)]
                if t.fill == "tozeroy":
                    yy = np.r_[yy, px(ya, 0.0)] if len(yy) else yy
                yy = yy[np.isfinite(yy)]
                if len(yy):
                    mask[max(int(yy.min() / cell), 0):max(int(yy.max() / cell) + 1, 0), c] = True

    def at(ref, letter, v):
        if ref == "paper":
            return float(v) * (w if letter == "x" else h)
        ax = _axname((ref or letter).replace(" domain", ""), letter)
        if ref and "domain" in ref:
            d0, d1 = dom(ax)
            return (d0 + float(v) * (d1 - d0)) * (w if letter == "x" else h)
        return float(px(ax, np.log10(v) if lay[ax].type == "log" else v))

    for sh in lay.shapes or ():
        if sh.type == "line" and sh.visible is not False:
            try:
                p = np.linspace(0, 1, 300)
                x0, x1 = at(sh.xref, "x", sh.x0), at(sh.xref, "x", sh.x1)
                y0, y1 = at(sh.yref, "y", sh.y0), at(sh.yref, "y", sh.y1)
                put(x0 + p * (x1 - x0), y0 + p * (y1 - y0))
            except (TypeError, ValueError):
                continue
    fs = lay.font.size or 12
    for an in lay.annotations or ():
        if not an.text or an.visible is False:
            continue
        try:
            X, Y = (float(an.x) * w if an.xref == "paper" else float(px(_axname((an.xref or "x").split()[0], "x"), an.x)),
                    float(an.y) * h if an.yref == "paper" else float(px(_axname((an.yref or "y").split()[0], "y"), an.y)))
        except (TypeError, ValueError):
            continue
        if an.showarrow is not False:
            X, Y = X + (an.ax or 0), Y - (an.ay if an.ay is not None else -30)
        lines = re.split(r"<br\s*/?>", str(an.text))
        half = 0.28 * fs * max(len(_TAG.sub("", x)) for x in lines)
        tall = 0.65 * fs * len(lines)
        X += {"left": half, "right": -half}.get(an.xanchor or "", 0)
        Y += {"top": -tall, "bottom": tall}.get(an.yanchor or "", 0)
        a, b = int(max(Y - tall, 0) / cell), int(max(Y + tall, 0) / cell) + 1
        c, d = int(max(X - half, 0) / cell), int(max(X + half, 0) / cell) + 1
        mask[a:b, c:d] = True
    boxes = []
    for _, xa, ya, _, _ in traces:
        (x0, x1), (y0, y1) = dom(xa), dom(ya)
        box = (x0 * w, x1 * w, y0 * h, y1 * h)
        if box not in boxes:
            boxes.append(box)
    return mask, boxes, cell


def place_legend(fig: go.Figure, style: Optional[Dict] = None, width: Optional[float] = None, label=str) -> go.Figure:
    """Put the legend inside the frame, as Nature figures do. "auto": the emptiest corner where it covers nothing, if
    there is one; otherwise it stays where the page put it (on the right, outside). label: translates the names."""
    s = {**DEFAULT_STYLE, **(style or {})}
    lay = fig.layout
    mode = s["legend"]
    rows = _legend_rows(fig, label)
    if mode == "right" or lay.showlegend is False or not rows or (len(fig.data) < 2 and not lay.showlegend):
        return fig
    title = _TAG.sub("", str(label(lay.legend.title.text))) if lay.legend.title and lay.legend.title.text else ""
    fs = (lay.legend.font.size if lay.legend.font and lay.legend.font.size else s["font_size"] - 2)
    lw = 48 + 0.54 * fs * max(len(r) for r in rows + [title])
    lh = 8 + (1.3 * fs + 3) * (len(rows) + bool(title))
    mg = lay.margin
    w = max((width or 620) - (mg.l or 70) - (mg.r or 30), 200)
    h = max((lay.height or s["height"]) - (mg.t or 50) - (mg.b or 60), 120)
    best = None
    if mode == "auto":
        got = _drawn(fig, w, h)
        if got is None:
            return fig
        mask, boxes, cell = got
        total = np.zeros((mask.shape[0] + 1, mask.shape[1] + 1), dtype=int)
        total[1:, 1:] = mask.cumsum(0).cumsum(1)
        pad = 6
        for k, (x0, x1, y0, y1) in enumerate(boxes):
            if lw > 0.62 * (x1 - x0) or lh > 0.62 * (y1 - y0):
                continue
            x, y = np.meshgrid(np.arange(x0 + 8, x1 - 8 - lw + 0.1, 6), np.arange(y0 + 8, y1 - 8 - lh + 0.1, 6))
            if not x.size:
                continue
            a = np.maximum((y - pad) / cell, 0).astype(int)
            b = np.minimum((y + lh + pad) / cell + 1, mask.shape[0]).astype(int)
            c = np.maximum((x - pad) / cell, 0).astype(int)
            d = np.minimum((x + lw + pad) / cell + 1, mask.shape[1]).astype(int)
            hidden = total[b, d] - total[a, d] - total[b, c] + total[a, c]
            left, right, low, high = x - x0 - 8, x1 - 8 - lw - x, y - y0 - 8, y1 - 8 - lh - y  # room on each side
            score = (np.minimum(left, right) / (x1 - x0) + np.minimum(low, high) / (y1 - y0) + 0.02 * k
                     + 0.01 * ((high > low) * 2 + (right > left)) + np.where(hidden > 0, np.inf, 0.0))
            i = np.unravel_index(np.argmin(score), score.shape)
            if np.isfinite(score[i]) and (best is None or score[i] < best[0] - 1e-9):
                best = (float(score[i]), float(x[i]), float(y[i]), right[i] < left[i], high[i] < low[i])
        if best is None:
            return fig
        _, x, y, right, top = best
    else:
        subs = [(_domain(lay, t.xaxis, "x"), _domain(lay, t.yaxis, "y")) for t in fig.data if "xaxis" in t]
        (x0, x1), (y0, y1) = subs[0] if subs else ((0.0, 1.0), (0.0, 1.0))
        right, top = mode[1] == "r", mode[0] == "t"
        x, y = (x1 * w - 8 - lw if right else x0 * w + 8), (y1 * h - 8 - lh if top else y0 * h + 8)
    fig.update_layout(legend=dict(x=float((x + lw if right else x) / w), y=float((y + lh if top else y) / h),
                                  xanchor="right" if right else "left", yanchor="top" if top else "bottom"))
    return fig

