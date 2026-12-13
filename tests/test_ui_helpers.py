"""Checks for the axis-settings helper and the theory texts.

Run:  .venv/bin/python tests/test_ui_helpers.py
"""
import logging
import os
import re
import sys
import warnings

os.environ["ECHEM_LANG"] = "vi"  # the texts below are checked in Vietnamese unless a check sets the language

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)  # streamlit "bare mode" warnings
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
from plotly.subplots import make_subplots  # noqa: E402

import ui.common as common  # noqa: E402
from echem import plotting  # noqa: E402
import ui.i18n as i18n  # noqa: E402
from ui import theory  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(name)


# ---- tidy bounds ----
check("nice bounds (linear)", common.nice_bounds(0.13, 9.7) == (0.0, 10.0), str(common.nice_bounds(0.13, 9.7)))
check("nice bounds (negative)", common.nice_bounds(-0.42, 1.31) == (-0.5, 1.5), str(common.nice_bounds(-0.42, 1.31)))
check("nice bounds (log)", common.nice_bounds(0.012, 3.2e4, log=True) == (0.01, 1e5))

# ---- axis discovery ----
fig = go.Figure(go.Scatter(x=[1, 10, 100], y=[-2.0, 0.5, 3.0]))
fig.update_layout(xaxis_title="<i>f</i> (Hz)", xaxis_type="log", yaxis_title="<i>I</i> (mA)")
info = common.axis_info(fig)
check("axes found", list(info) == ["xaxis", "yaxis"], str(list(info)))
check("axis title without HTML", info["xaxis"]["label"] == "f (Hz)", info["xaxis"]["label"])
check("axis type and limits", info["xaxis"]["type"] == "log" and info["yaxis"]["vmin"] == -2.0
      and info["yaxis"]["nonpos"])

sub = make_subplots(rows=2, cols=1, shared_xaxes=True)
sub.add_trace(go.Scatter(x=[1, 2], y=[3, 4]), row=1, col=1)
sub.add_trace(go.Scatter(x=[1, 2], y=[30, 40]), row=2, col=1)
si = common.axis_info(sub)
check("shared x axis listed once", sorted(si) == ["xaxis2", "yaxis", "yaxis2"], str(sorted(si)))

sec = make_subplots(specs=[[{"secondary_y": True}]])
sec.add_trace(go.Scatter(x=[1, 2], y=[3, 4]), secondary_y=False)
sec.add_trace(go.Scatter(x=[1, 2], y=[99, 100]), secondary_y=True)
check("secondary y axis", sorted(common.axis_info(sec)) == ["xaxis", "yaxis", "yaxis2"])

cat = go.Figure(go.Bar(x=["a", "b"], y=[1, 2]))
check("text axis skipped", list(common.axis_info(cat)) == ["yaxis"], str(list(common.axis_info(cat))))

# ---- applying settings ----
f2 = go.Figure(go.Scatter(x=[1, 10, 100], y=[1, 2, 3]))
inf2 = common.axis_info(f2)
common.apply_axis_settings(f2, inf2, {
    "xaxis": {"scale": "log", "auto": False, "lo": 0.1, "hi": 1000, "logstep": "1", "minor": 1, "fmt": "pow"},
    "yaxis": {"scale": "linear", "auto": False, "lo": 0, "hi": 100, "step": 25, "minor": 5, "fmt": "dec", "dec": 1},
})
xa, ya = f2.layout.xaxis, f2.layout.yaxis
check("log axis: type and range in decades", xa.type == "log" and np.allclose(xa.range, [-1, 3])
      and xa.autorange is False)
check("log axis: one tick per decade, minor 2..9, 10ⁿ labels", xa.dtick == 1 and xa.minor.dtick == "D1"
      and xa.exponentformat == "power")
check("linear axis: range, step and minor ticks", list(ya.range) == [0, 100] and ya.tickmode == "linear"
      and ya.dtick == 25 and ya.minor.dtick == 5)
check("decimal tick format", ya.tickformat == ".1f")

f3 = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]))
f3.update_xaxes(autorange="reversed")
common.apply_axis_settings(f3, common.axis_info(f3), {"xaxis": {"auto": False, "lo": 0, "hi": 5}})
check("reversed axis stays reversed", list(f3.layout.xaxis.range) == [5, 0])

f4 = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]))
common.apply_axis_settings(f4, common.axis_info(f4), {"xaxis": {"scale": "log", "auto": False, "lo": -1, "hi": 5}})
check("invalid log range ignored", f4.layout.xaxis.range is None and f4.layout.xaxis.type == "log")

f5 = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]))
common.apply_axis_settings(f5, common.axis_info(f5), {"xaxis": {"scale": "auto", "auto": True, "step": 0}})
check("default settings leave the figure alone", f5.layout.xaxis.to_plotly_json() == {})

# ---- series colours / widths ----
from echem import figure_export as fe  # noqa: E402
from echem.plotting import DEFAULT_STYLE, style_fig  # noqa: E402

check("ticks point outward by default", DEFAULT_STYLE["ticks"] == "outside")
# a server without Arial draws with the free equivalent, the SVG still names the font asked for
_free = dict(fe._FREE_FONT)
fe._FREE_FONT["No Such Font"] = "DejaVu Serif"
ff = go.Figure(go.Scatter(x=[1, 2], y=[1, 2]), layout=dict(font=dict(family="No Such Font"),
                                                           xaxis=dict(title="<i>E</i> (V)")))
svg_ff = fe.render(ff, "svg")
check("missing font: free equivalent drawn, asked font named in the SVG", fe._usable_font("No Such Font") == "DejaVu Serif"
      and b"No Such Font" in svg_ff and b"DejaVu Serif" not in svg_ff and fe.render(ff, "pdf")[:4] == b"%PDF")
fe._FREE_FONT.clear()
fe._FREE_FONT.update(_free)
check("unknown font without equivalent: left to Matplotlib", fe._usable_font("No Such Font") == "No Such Font")
sf = go.Figure()
sf.add_trace(go.Scatter(x=list(range(30)), y=list(range(30)), name="<i>A</i>", line=dict(color="rgb(10, 20, 30)")))
sf.add_trace(go.Scatter(x=[1, 2], y=[1, 2], name="B", mode="markers", marker=dict(size=9)))
sf.add_trace(go.Scatter(x=[1, 2], y=[1, 2], name="B", mode="markers", marker=dict(color=[1, 2])))
sf.add_trace(go.Scatter(x=[1, 2], y=[1, 2], mode="text", text=["p", "q"]))
sf.add_trace(go.Bar(x=[1, 2], y=[3, 4], name="C"))
sf.add_trace(go.Heatmap(z=[[1, 2], [3, 4]]))
style_fig(sf)
si = common.series_info(sf)
ids = [it["id"] for it in si]
check("series listed (text-only and heatmap skipped, duplicates numbered)", ids == ["A#1", "B#1", "B#2", "C#1"], str(ids))
a, b1, b2, c = si
check("original look read back", a["base"] == "lines" and a["line"] == "rgb(10, 20, 30)" and a["marker"] == a["line"]
      and a["lw"] == 2.0 and b1["ms"] == 9.0 and b2["marker"] is None and c["type"] == "bar", str(si))
check("colorway colour for traces without one", b1["line"].lower() == common._colorway(sf)[1].lower(), b1["line"])
common.apply_series_settings(sf, si, {"A#1": {"line": "#ff0000", "mode": "lines+markers"},
                                      "B#1": {"marker": "#00ff00", "ms": 12}, "C#1": {"marker": "#0000ff"},
                                      "__all__": {"lw": 3.5}})
check("line colour changed, marker colour kept", sf.data[0].line.color == "#ff0000"
      and sf.data[0].marker.color == "rgb(10, 20, 30)" and sf.data[0].mode == "lines+markers")
check("marker colour and size changed", sf.data[1].marker.color == "#00ff00" and sf.data[1].marker.size == 12)
check("width for all series", sf.data[0].line.width == 3.5 and sf.data[2].line.width == 3.5)
check("colour array and bars", sf.data[2].marker.color == (1, 2) and sf.data[4].marker.color == "#0000ff")
gf = go.Figure()
for cy, col in ((1, "#111111"), (2, "#222222")):
    gf.add_trace(go.Scatter(x=[1, 2], y=[1, 2], name=f"CK {cy}", legendgroup=str(cy), line=dict(color=col)))
    gf.add_trace(go.Scatter(x=[2, 1], y=[1, 2], name=f"CK {cy}", legendgroup=str(cy), showlegend=False,
                            line=dict(color=col, dash="dot")))
gi = common.series_info(gf)
check("one series per legend group", [it["id"] for it in gi] == ["CK 1#1", "CK 2#1"]
      and [m["index"] for m in gi[1]["members"]] == [2, 3], str([it["id"] for it in gi]))
common.apply_series_settings(gf, gi, {"CK 2#1": {"line": "#abcdef"}})
check("colour applied to every trace of the group", [t.line.color for t in gf.data]
      == ["#111111", "#111111", "#abcdef", "#abcdef"])
check("hex colours for the colour picker", fe.to_hex("rgb(255, 128, 0)") == "#ff8000" and fe.to_hex("red") == "#ff0000"
      and fe.to_hex("rgba(0,0,255,0.3)") == "#0000ff")

# ---- vector export ----
check("labels: italics, sub/superscripts", fe.mpl_text("<i>Z</i><sub>re</sub> (Ω cm<sup>2</sup>)")
      == r"$\mathit{Z}_{\mathregular{re}}$ (Ω cm$^{\mathregular{2}}$)", fe.mpl_text("<i>Z</i><sub>re</sub> (Ω cm<sup>2</sup>)"))
check("labels: plain Unicode superscripts kept", fe.mpl_text("Q (mAh g<sup>-1</sup>)") == "Q (mAh g⁻¹)",
      fe.mpl_text("Q (mAh g<sup>-1</sup>)"))
ex = go.Figure()
ex.add_trace(go.Scatter(x=[1, 2, 3], y=[1, 4, 9], name="Mẫu 1", mode="lines+markers"))
ex.add_trace(go.Scatter(x=[1, 2, 3], y=[2, 3, 5], name="Mẫu 2", line=dict(dash="dash")))
style_fig(ex, "<i>E</i> (V vs. Li/Li⁺)", "<i>I</i> (mA)")
svg = fe.render(ex, "svg", 640, 480).decode("utf-8")
check("SVG: text kept as text, size in pt", "<text" in svg and "Mẫu 1" in svg and 'width="480pt"' in svg, svg[:300])
eps = fe.render(ex, "eps", 640, 480)
check("EPS: PostScript with a bounding box", eps.startswith(b"%!PS-Adobe") and b"%%BoundingBox" in eps)
check("PDF", fe.render(ex, "pdf", 640, 480).startswith(b"%PDF"))
csv = fe.figure_csv(ex).decode("utf-8-sig").splitlines()
check("CSV: x/y columns per curve", len(csv) == 4 and csv[0].count(",") == 3 and "Mẫu 2" in csv[0], str(csv[:2]))


def svg_frame_px(svg: str):
    """Size (CSS px) of the first axes background in a Matplotlib SVG."""
    p = re.search(r'<g id="patch_2">\s*<path d="M ([\d.]+) ([\d.]+)\s*L ([\d.]+) [\d.]+\s*L [\d.]+ ([\d.]+)', svg)
    x0, y0, x1, y1 = map(float, p.groups())
    return (x1 - x0) / 0.75, (y0 - y1) / 0.75


fr = svg_frame_px(fe.render(ex, "svg", 640, 480, frame_px=(400, 260)).decode("utf-8"))
check("export: axes frame has the size asked for", abs(fr[0] - 400) < 0.6 and abs(fr[1] - 260) < 0.6, str(fr))
snap = {"frame": [300, 200], "axes": {
    "xaxis": {"range": [0.5, 3.5], "vals": [1, 2, 3], "text": ["1", "", "3"], "minor": []},
    "yaxis": {"range": [0, 10], "vals": [0, 5, 10], "text": ["0", "5", "10"], "minor": [2.5, 7.5]}}}
svg = fe.render(ex, "svg", 640, 480, frame_px=snap["frame"], snap=snap,
                hidden_ticks=[{"ax": "yaxis", "val": 5, "minor": False}]).decode("utf-8")
texts = set(re.findall(r"<text[^>]*>([^<]*)</text>", svg))
check("export: ticks and numbers as on screen (removed number left out)",
      {"1", "3", "0", "5", "10"} <= texts and "2" not in texts, str(sorted(texts)))
check("export: PNG", fe.render(ex, "png", 640, 480, frame_px=(300, 200)).startswith(b"\x89PNG"))

# ---- removing single elements ----
ci = common._clean_item
check("removed items validated", ci({"k": "spine", "sub": "xy", "side": "top"}) == {"k": "spine", "sub": "xy",
                                                                                  "side": "top"}
      and ci({"k": "spine", "sub": "x<y", "side": "top"}) is None and ci({"k": "tick", "ax": "xaxis"}) is None
      and ci({"k": "label", "ax": "zaxis", "text": "1"}) is None and ci({"k": "nope"}) is None
      and ci({"k": "tick", "ax": "yaxis2", "val": "0.5", "minor": 1})["val"] == 0.5)
hf = go.Figure()
hf.add_trace(go.Scatter(x=[1, 2, 3], y=[1, 4, 9], name="A"))
hf.add_trace(go.Scatter(x=[1, 2, 3], y=[2, 3, 5], name="B"))
style_fig(hf, "<i>x</i>", "<i>y</i>")
hf.update_xaxes(mirror=True)
hf.update_yaxes(mirror=True)
hf.add_annotation(x=2, y=4, text="đỉnh")
hidden = [ci(x) for x in ({"k": "spine", "sub": "xy", "side": "top"}, {"k": "label", "ax": "xaxis", "text": "2"},
                          {"k": "legend", "idx": 1}, {"k": "title", "ax": "yaxis"}, {"k": "ann", "idx": 0},
                          {"k": "tick", "ax": "xaxis", "val": 2, "minor": False}, {"k": "label", "ax": "xaxis9",
                                                                                   "text": "1"})]
common.apply_hidden(hf, hidden)
lay = hf.layout
check("frame edge removed, the other three drawn as lines", lay.xaxis.showline is False and lay.yaxis.showline is False
      and sorted(s.name for s in lay.shapes) == ["hecaion-spine:xy:bottom", "hecaion-spine:xy:left",
                                                 "hecaion-spine:xy:right"], str([s.name for s in lay.shapes]))
check("one number, legend entry, axis title and note removed",
      dict(lay.xaxis.labelalias) == {"2": ""} and hf.data[1].showlegend is False and lay.yaxis.title.text == ""
      and lay.annotations[0].visible is False and hf.data[0].showlegend is not False)
check("tick marks stay in the figure (hidden on the page and in the file)", lay.xaxis.tickmode is None)
fr = svg_frame_px(fe.render(hf, "svg", 640, 480, frame_px=(320, 240)).decode("utf-8"))
check("export with frame lines and hidden elements", abs(fr[0] - 320) < 0.6 and abs(fr[1] - 240) < 0.6, str(fr))
snapc = common._clean_snap({"frame": [300, "200"], "fig": [500, 380], "axes": {
    "xaxis": {"range": [0, 1], "vals": [0, 0.5], "text": ["0", "0.5"], "minor": []},
    "bad": {"range": [0, 1]}, "yaxis": {"range": [0], "vals": [], "text": []}}})
check("snapshot validated", snapc and snapc["frame"] == [300.0, 200.0] and list(snapc["axes"]) == ["xaxis"]
      and snapc["fig"] == [500.0, 380.0], str(snapc))
check("bad snapshot refused", common._clean_snap({"frame": [1, 2]}) is None and common._clean_snap("x") is None)

# every element on its own: curves, points, labels, colour bar, numbers, grid
check("removed curve, point, colour-bar items validated",
      ci({"k": "trace", "eid": "A#1"}) == {"k": "trace", "eid": "A#1", "name": ""}
      and ci({"k": "trace"}) is None and ci({"k": "pt", "eid": "A#1", "i": "2"})["i"] == 2
      and ci({"k": "pt", "eid": "A#1", "i": -1}) is None and ci({"k": "cblabel", "eid": "z#1"}) is None
      and ci({"k": "cblabel", "eid": "z#1", "text": "40"})["text"] == "40" and ci({"k": "grid", "ax": "x"}) is None
      and ci({"k": "legend", "eid": "A#1", "name": "A"})["eid"] == "A#1")


def parts_fig():
    f = go.Figure()
    f.add_trace(go.Scatter(x=[1, 2, 3, 4], y=[1, 4, 9, 16], name="A"))
    f.add_trace(go.Scatter(x=[1, 2, 3], y=[2, 3, 5], name="A", error_y=dict(array=[1, 1, 1])))
    f.add_trace(go.Scatter(x=[2, 3], y=[4, 9], text=["P1", "P2"], mode="markers+text", name="Đỉnh"))
    style_fig(f, "<i>x</i>", "<i>y</i>")
    return common.tag_traces(f)


pf = parts_fig()
check("traces tagged by name and occurrence", [common._eid(t) for t in pf.data] == ["A#1", "A#2", "Đỉnh#1"])
common.apply_hidden(pf, [ci(x) for x in (
    {"k": "pt", "eid": "A#1", "i": 1}, {"k": "trace", "eid": "A#2"}, {"k": "ptext", "eid": "Đỉnh#1", "i": 0},
    {"k": "trace", "eid": "gone#1"}, {"k": "labels", "ax": "yaxis"}, {"k": "ticks", "ax": "xaxis"},
    {"k": "legendall"})])
check("one point removed: gap joined, the others keep their place", np.isnan(pf.data[0].y[1])
      and list(np.delete(pf.data[0].y, 1)) == [1, 9, 16] and pf.data[0].connectgaps is True)
check("one curve, one point label, axis numbers, tick marks, legend removed",
      pf.data[1].visible is False and list(pf.data[2].text) == ["", "P2"] and pf.layout.yaxis.showticklabels is False
      and pf.layout.xaxis.ticks == "" and pf.layout.showlegend is False and pf.layout.xaxis.showticklabels is not False)
check("CSV leaves the removed curve out", fe.figure_csv(pf).decode("utf-8-sig").splitlines()[0].count("A") == 2,
      fe.figure_csv(pf).decode("utf-8-sig").splitlines()[0])
gapf = common.tag_traces(go.Figure(go.Scatter(x=[1, 2, 3, 4], y=[1, None, 3, 4], name="g")))
common.apply_hidden(gapf, [ci({"k": "pt", "eid": "g#1", "i": 3})])
check("a curve with gaps keeps them", gapf.data[0].connectgaps is None)
tx = go.Figure(go.Scatter(x=[1, 2], y=[0, 1]))
tx.update_yaxes(tickmode="array", tickvals=[0, 1, 2], ticktext=["2.8", "3.6", "2.8"])
common._hide_label(tx.layout.yaxis, {"text": "2.8", "val": 2.0})
check("number given as text: only the one at that place", list(tx.layout.yaxis.ticktext) == ["2.8", "3.6", ""])
groups = common.figure_parts(parts_fig())
parts = {o: its for g in groups for o, _, its in g["parts"]}
check("'hide / show' lists curves, legend, frame, axes, labels, error bars",
      {"trace:A#1", "trace:A#2", "trace:Đỉnh#1", "legendall", "spine:xy:top", "labels:xaxis", "ticks:yaxis",
       "title:yaxis", "texts:Đỉnh#1", "err:A#2"} <= set(parts), str(sorted(parts)))
check("every listed element passes validation", all(ci(it) is not None for its in parts.values() for it in its))
for o, its in parts.items():
    f = common.apply_hidden(parts_fig(), its)
    left = {x for g in common.figure_parts(f) for x, _, _ in g["parts"]}
    check(f"'{o}' alone is removed", o not in left and f.to_dict() != parts_fig().to_dict())

# ---- line width and marker size 0 ----
def size_fig():
    return go.Figure([go.Scatter(x=[1, 2], y=[1, 2], mode="lines+markers", name="A", line=dict(width=2),
                                 marker=dict(size=6, line=dict(width=1))),
                      go.Scatter(x=[1, 2], y=[2, 3], mode="markers+text", text=["P1", "P2"], name="B",
                                 marker=dict(size=8)),
                      go.Scatter(x=list(range(30)), y=list(range(30)), name="C")])


sf0 = size_fig()
common.apply_series_settings(sf0, common.series_info(sf0), {"__all__": {"ms": 0}})
common.drop_zero_sizes(sf0)
check("marker size 0: no markers, lines and labels stay", [t.mode for t in sf0.data] == ["lines", "text", None],
      str([t.mode for t in sf0.data]))
sf0 = size_fig()
common.apply_series_settings(sf0, common.series_info(sf0), {"__all__": {"lw": 0.0}})
common.drop_zero_sizes(sf0)
check("line width 0: no lines, markers stay", [t.mode for t in sf0.data] == ["markers", "markers+text", "none"],
      str([t.mode for t in sf0.data]))
for fmt, magic in (("svg", b"<?xml"), ("eps", b"%!PS"), ("pdf", b"%PDF")):
    check(f"line width 0 exports to {fmt}", fe.render(sf0, fmt, 640, 480).startswith(magic))
sf0 = common.drop_zero_sizes(size_fig())
check("other sizes: modes unchanged", [t.mode for t in sf0.data] == ["lines+markers", "markers+text", None])
z0 = go.Figure(go.Scatter(x=[1, 2], y=[1, 2], mode="markers", marker=dict(size=0)))
check("size 0 of the plot style is shown as 0", common.series_info(z0)[0]["ms"] == 0.0)
ds0 = common.style_sizes(go.Figure([go.Scatter(x=[1, 2], y=[1, 2], mode="lines+markers"),
                                    go.Scatter(x=[1, 2], y=[1, 2], mode="lines", line=dict(width=1.5))]),
                         {"line_width": 2.0, "marker_size": 0})
check("curves without a size of their own follow the plot style", ds0.data[0].marker.size == 0
      and ds0.data[0].line.width == 2.0 and ds0.data[1].line.width == 1.5
      and common.drop_zero_sizes(ds0).data[0].mode == "lines")
check("derived sizes follow 0", plotting.marker_px({"marker_size": 0}, 4) == 0
      and plotting.marker_px({"marker_size": 6}, -2) == 4 and plotting.marker_px({"marker_size": 1}, -2) == 1
      and plotting.line_px({"line_width": 0}, 1) == 0 and plotting.line_px({"line_width": 2.0}, 1) == 3.0)

# ---- colours and intensity range of the maps ----
cm2 = common.map_colorscale({"mode": "2", "c2": ("#ffffff", "#ff0000")})
cm3 = common.map_colorscale({"mode": "3", "c3": ("#0000ff", "#ffffff", "#ff0000"), "mid": 30})
check("2 and 3 colours", cm2 == [[0.0, "#ffffff"], [1.0, "#ff0000"]]
      and cm3 == [[0.0, "#0000ff"], [0.3, "#ffffff"], [1.0, "#ff0000"]] and common.map_colorscale({}) is None)
check("suggested colours are valid", all(len(c) == 2 for c in common._presets2().values())
      and all(len(c) == 3 for c in common._presets3().values()))


def map_fig():
    f = go.Figure(go.Contour(x=[0, 1, 2], y=[0, 1], z=[[0, 50, 100], [10, 60, 240]], ncontours=20, zmin=0,
                             colorscale="Jet", colorbar=dict(title="γ (Ω)")))
    style_fig(f, "<i>x</i>", "<i>y</i>")
    return common.tag_traces(f)


mf = common.apply_map_settings(map_fig(), {"mode": "3", "rev": True}, (5, 65))
m = mf.data[0]
check("map: colours, reversed, intensity range with matching contour levels", m.zmin == 5 and m.zmax == 65
      and m.reversescale is True and [c for _, c in m.colorscale] == list(common._DEFAULT3)
      and (m.contours.start, m.contours.end, m.contours.size) == (5, 65, 3.0), str(m.contours))
m0 = common.apply_map_settings(map_fig(), {"mode": "style"}, (65, 5)).data[0]
check("map: defaults and an impossible range change nothing", m0.to_plotly_json() == map_fig().data[0].to_plotly_json())
hm = go.Figure(go.Heatmap(z=[[1, 2], [3, 9]]))
check("heat map: same settings", common.apply_map_settings(hm, {"mode": "2"}, (0, 4)).data[0].zmax == 4)
for fmt, magic in (("svg", b"<?xml"), ("eps", b"%!PS"), ("pdf", b"%PDF"), ("png", b"\x89PNG")):
    out = fe.render(mf, fmt, 640, 480)
    check(f"map with a 3-colour scale and a range exports to {fmt}", out.startswith(magic) and len(out) > 2000)
svg = fe.render(mf, "svg", 640, 480).decode("utf-8")
cb = [float(x) for x in re.findall(r">\s*([\d.]+)\s*</t(?:ext|span)>", svg)]
check("exported colour bar covers the chosen range", cb and 50 <= max(cb) <= 65, str(cb))
mp = {o for g in common.figure_parts(map_fig()) for o, _, _ in g["parts"]}
eid = common._eid(map_fig().data[0])
check("'hide / show' lists the map, its colour bar, title and numbers",
      {f"trace:{eid}", f"cbar:{eid}", f"cbtitle:{eid}", f"cblabels:{eid}"} <= mp, str(sorted(mp)))
mh = common.apply_hidden(map_fig(), [ci({"k": "cbtitle", "eid": eid}), ci({"k": "cblabel", "eid": eid,
                                                                             "text": "100"})])
check("colour-bar title and one number removed", not mh.data[0].colorbar.title.text
      and dict(mh.data[0].colorbar.labelalias) == {"100": ""})
check("colour bar removed", common.apply_hidden(map_fig(), [ci({"k": "cbar", "eid": eid})]).data[0].showscale is False)

# ---- sample names in the plots, independent of the file names ----
ren = {"cell-01.csv": "Cell A", "cell-01.csv (2)": "Cell B", "ab": "X"}
check("renamed: exact name, inside a longer name, longest first",
      common._renamed("cell-01.csv", ren) == "Cell A" and common._renamed("cell-01.csv – CK 1", ren) == "Cell A – CK 1"
      and common._renamed("cell-01.csv (2)", ren) == "Cell B")
check("renamed: no match inside a word, no change without a match",
      common._renamed("xcell-01.csvy", ren) is None and common._renamed("abc", ren) is None
      and common._renamed("cell-01.csv", {}) is None)

import pandas as pd  # noqa: E402

from echem.io import Dataset  # noqa: E402

ds = Dataset(name="cell-01.csv", kind="EIS", df=pd.DataFrame({"freq": [1.0]}))
check("display name: the file name until one is given", common.display_name(ds) == "cell-01.csv")
keep = (common.all_datasets, common.st)


class FakeSt:
    session_state = {}


try:
    common.all_datasets = lambda: {"cell-01.csv": ds}
    common.st = FakeSt
    ss = FakeSt.session_state
    ss["w"] = "NCM<sub>811</sub>"
    common._series_rename("f1", "cell-01.csv#1", "cell-01.csv", "cell-01.csv", "w")
    nf = go.Figure([go.Scatter(x=[1, 2], y=[1, 2], name="cell-01.csv")])
    common.apply_names(common.tag_traces(nf), "other plot")
    check("new name in every plot, file name kept", nf.data[0].name == "NCM<sub>811</sub>"
          and ds.name == "cell-01.csv" and nf.layout.showlegend is True and nf.data[0].meta["own"] is True)
    check("the renamed curve keeps its id", common._eid(nf.data[0]) == "cell-01.csv#1")
    ss["w"] = ""
    common._series_rename("f1", "cell-01.csv#1", "cell-01.csv", "cell-01.csv", "w")
    check("empty box: back to the file name", "display" not in ds.meta)
    ss["w"], ss["sr_f1__every"] = "Mẫu 1", False
    common._series_rename("f1", "cell-01.csv#1", "cell-01.csv", "cell-01.csv", "w")
    n1, n2 = (go.Figure([go.Scatter(x=[1, 2], y=[1, 2], name="cell-01.csv")]) for _ in range(2))
    common.apply_names(common.tag_traces(n1), "f1")
    common.apply_names(common.tag_traces(n2), "f2")
    check("new name in this plot only", n1.data[0].name == "Mẫu 1" and n2.data[0].name == "cell-01.csv"
          and "display" not in ds.meta)
finally:
    common.all_datasets, common.st = keep

# ---- tool registry (navigation, overview, tool pages) ----
import xml.etree.ElementTree as ET  # noqa: E402

from echem.io import KINDS  # noqa: E402
from ui import tools  # noqa: E402

for lang in ("vi", "en"):
    i18n.lang = lambda lang=lang: lang
    tl, cats = tools.tools(), tools.categories()
    ids = [t["id"] for t in tl]
    check(f"tools ({lang}): unique ids, each a page and a theory topic", len(ids) == len(set(ids)) == 8
          and set(ids) <= set(common.PAGE_PATHS) and set(ids) <= set(theory.TOPICS), str(ids))
    check(f"tools ({lang}): every tool in a known group, every group used",
          {t["cat"] for t in tl} == {c["id"] for c in cats} and len({c["code"] for c in cats}) == len(cats))
    check(f"tools ({lang}): texts filled", all(t["title"] and t["heading"] and len(t["desc"]) > 40
                                               and len(t["lead"]) > 80 for t in tl)
          and all(c["title"] and c["nav"] and c["desc"] for c in cats))
    check(f"tools ({lang}): data kinds known, related tools exist",
          all(set(t["kinds"]) <= set(KINDS) and set(t["links"]) <= set(ids) for t in tl))
    if lang == "en":
        vi_left = [t["id"] for t in tl if i18n.VI_CHARS.search(t["title"] + t["desc"] + t["lead"])]
        check("tools (en): no Vietnamese", not vi_left, str(vi_left))
from echem.circuit_draw import circuit_svg  # noqa: E402
from echem.eis import PRESET_CIRCUITS, Circuit  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
for expr in list(PRESET_CIRCUITS) + ["L0-R0-p(C1,R1-p(CPE2,R2-Ws2))-Wo1"]:
    try:
        root = ET.fromstring(circuit_svg(Circuit(expr)))
        words = " ".join("".join(x.itertext()) for x in root.iter() if x.tag.replace(SVG_NS, "") == "text")
        want = re.findall(r"[A-Z][A-Za-z]*\d", expr)
        miss = [w for w in want if w not in words.replace(" ", "")]
        ok = True if not miss else f"missing {miss}: {words}"
    except ET.ParseError as e:
        ok = str(e)
    check(f"circuit drawing of {expr}: valid, every element named", ok is True, str(ok))
for tid in tools.SKETCHES:
    try:
        ET.fromstring(tools.sketch(tid))
        ok = True
    except ET.ParseError as e:
        ok = str(e)
    check(f"line drawing '{tid}' is valid SVG", ok is True, str(ok))
check("hero drawing is valid SVG", ET.fromstring(tools.hero_graphic()).tag.endswith("svg"))
check("every tool has a line drawing", set(tools.SKETCHES) == {t["id"] for t in tools.tools()})
app_src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
check("every tool is a page in app.py", all(f'"{t["id"]}", url_path="{t["id"]}"' in app_src
                                              for t in tools.tools()))

# ---- figure style of Nature ----
check("default style: Nature colours, full box, legend inside", plotting.DEFAULT_STYLE["palette"] == "Nature"
      and plotting.DEFAULT_STYLE["frame"] == "box" and plotting.DEFAULT_STYLE["legend"] == "auto")
check("first colours: blue, red", plotting.series_colors(2)[:2] == [plotting.BLUE, plotting.RED])
check("cycles of one cell fade from dark to light red",
      [c.lower() for c in plotting.series_colors(4, None, ordered=True)] == [c.lower() for c in plotting.NATURE_FADE])


def legend_fig(y):
    f = go.Figure([go.Scatter(x=np.linspace(0, 1, 400), y=y, mode="markers", name=n) for n in ("A", "B")])
    return plotting.place_legend(plotting.style_fig(f, "x", "y", plotting.DEFAULT_STYLE)).layout.legend


lg = legend_fig(np.linspace(0, 1, 400))
check("legend inside, in an empty corner", lg.x is not None and (lg.x < 0.5) == (lg.y > 0.5) and 0 <= lg.x <= 1, str(lg))
lg = legend_fig(np.random.default_rng(0).random(400))
check("no empty place: legend stays outside, on the right", lg.x is None or lg.x >= 1, str(lg))
lf = go.Figure(go.Scatter(x=[1, 2, 3], y=[1e-13, 1e-11, 1e-10]))
lf.update_yaxes(type="log")
common.log_ticks(lf)
check("log axis: a number per decade, minor ticks between", lf.layout.yaxis.dtick == 1
      and lf.layout.yaxis.minor.dtick == "D1" and lf.layout.xaxis.dtick is None)

# ---- About page ----
check("About is the last page of the navigation, the tools are on the overview",
      'P["home"], P["data"], P["about"]]' in app_src and "page_tools" not in app_src)
about = open(os.path.join(ROOT, "ui", "page_about.py"), encoding="utf-8").read()
check("About: no e-mail address, no phone number", not re.search(r"[\w.]+@[\w.]+\.\w+|\+\d{2}[\d\s-]{7,}", about))

# ---- theory texts ----
used = {t["id"] for t in tools.tools()} | {"data"}
check("every theory button has a theory topic", used <= set(theory.TOPICS) and len(used) >= 8, str(used))
for lang in ("vi", "en"):
    i18n.lang = lambda lang=lang: lang
    for topic in theory.TOPICS:
        secs = theory.sections(topic)
        ok = bool(secs) and all(t and len(b) > 200 for t, b in secs)
        dollars = all(b.count("$$") % 2 == 0 for _, b in secs)
        check(f"theory '{topic}' ({lang}): tabs filled, $$ balanced", ok and dollars)
        if lang == "en":
            vi_left = [t for t, b in secs if i18n.VI_CHARS.search(t + b)]
            check(f"theory '{topic}' (en): no Vietnamese", not vi_left, str(vi_left))

print(f"\n{'ALL PASSED' if not fails else f'{len(fails)} FAILED'}")
sys.exit(1 if fails else 0)
