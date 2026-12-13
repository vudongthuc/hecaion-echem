import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st, tr
from plotly.subplots import make_subplots

from echem import dqdv as edq
from echem import gcd as egcd
from echem import gitt as egitt
from echem.plotting import BLUE, RED, marker_px, series_colors, style_fig
from ui import common, layout
from ui.page_gcd import segment_cached, time_overlay

NUMFMT = st.column_config.NumberColumn(format="%.4g")


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def _pulses(df, thr):
    return egitt.detect_pulses(df, thr)


def render():
    if not layout.tool_intro("gitt"):
        return
    layout.step(2, L("Thông số", "Settings"), L("Chiều dài khuếch tán, cách lấy ΔEt và ngưỡng phát hiện xung",
                                                "Diffusion length, how ΔEt is taken and the pulse threshold"))
    st.markdown(r"$D = \dfrac{4}{\pi\tau}\left(\dfrac{m_B V_M}{M_B S}\right)^2"
                r"\left(\dfrac{\Delta E_s}{\Delta E_t}\right)^2$"
                r"  (Weppner–Huggins, điều kiện $\tau \ll L^2/D$)")
    sel = common.pick_many("GITT", key="gitt", role="gitt")
    if not sel:
        return
    one = len(sel) == 1
    c = st.columns(3)
    geo = c[0].radio("Chiều dài khuếch tán", ["L", "mVM"], key="gitt_geo",
                     format_func=lambda x: {"L": "Nhập L trực tiếp", "mVM": "Tính từ m, V_M, M, S"}[x])
    method = c[1].radio("Cách lấy ΔEt", ["endpoints", "sqrt"], key="gitt_m",
                        format_func=lambda x: {"endpoints": "E2 − E1", "sqrt": "Fit E–√t"}[x])
    thr = c[2].number_input("Ngưỡng phát hiện xung (% |I|max)", value=2.0, min_value=0.1, key="gitt_thr") / 100
    MB = VM = S_ = None
    if geo == "mVM":
        p = st.columns(4)
        MB = p[0].number_input("M_B (g/mol)", value=157.76, key="gitt_MB")
        VM = p[1].number_input("V_M (cm³/mol)", value=43.8, key="gitt_VM")
        S_ = p[2].number_input("S (cm²) – diện tích tiếp xúc", value=1.13, format="%.4f", key="gitt_S")
    if one:
        ds = sel[0]
        p = st.columns(4)
        mass = p[0].number_input("Khối lượng hoạt chất (mg)", value=float(ds.meta.get("mass_mg") or 0.0),
                                 min_value=0.0, format="%.4f", key=f"gitt_mass_{ds.name}")
        if geo == "L":
            L_um = p[1].number_input("L (µm)", value=float(ds.meta.get("L_um") or 5.0), min_value=0.0,
                                     format="%.4f", key=f"gitt_L_{ds.name}",
                                     help="Bán kính hạt (hoặc độ dày màng/điện cực tuỳ mô hình).")
        else:
            L_um = egitt.effective_length(mass * 1e-3, MB, VM, S_) * 1e4
            p[1].metric("L hiệu dụng", f"{L_um:.4g} µm")
        size = {ds.name: (mass, L_um)}
    else:
        size = _size_table(sel, geo, MB, VM, S_)
    with st.expander("Tuỳ chọn nâng cao"):
        a = st.columns(3)
        sw = a[0].slider("Khoảng thời gian fit √t (phần của τ)", 0.0, 1.0, (0.1, 1.0), 0.05, key="gitt_sw")
        ir_pts = a[1].number_input("Điểm lấy E1 (thứ tự điểm trong xung)", 1, 10, 1, key="gitt_ir",
                                   help="E1 = điện thế ngay sau khi bật dòng (sau bước IR).")
        minpulse = a[2].number_input("Bỏ xung ngắn hơn (s)", value=0.0, min_value=0.0, key="gitt_minp")
    runs, notes = [], []
    for ds in sel:
        mass, L_um = size[ds.name]
        d = _pulses(ds.df, thr)
        res = egitt.analyze_gitt(d, L_um * 1e-4, mass if mass > 0 else None, method, sw, int(ir_pts), minpulse)
        if res.empty:
            st.warning(("" if one else f"**{ds.name}**: ") + tr("Không tìm thấy cặp xung–nghỉ nào. Kiểm tra ngưỡng "
                                                               "phát hiện xung và dấu dòng."))
            continue
        runs.append(Run(ds.name, d, res, mass))
        n_ch = int(res["Hướng"].str.startswith("Sạc").sum())
        notes.append(("" if one else f"**{ds.name}**: ") + tr(
            f"Phát hiện {len(res)} xung ({n_ch} sạc, {len(res) - n_ch} xả). τ trung bình = "
            f"{res['τ (s)'].mean():.0f} s."))
    if not runs:
        return
    st.caption("  \n".join(notes))
    layout.step(3, L("Kết quả", "Results"))
    t1, t2, t3, t4 = st.tabs(["Kết quả D", "Toàn bộ phép đo & một xung", "Quasi-OCV, IR, quá thế",
                              "So sánh với dQ/dV"])
    per_mass = all(r.mass > 0 for r in runs)
    qcol = "Q tích luỹ (mAh/g)" if per_mass else "Q tích luỹ (mAh)"
    qunit = "mAh g⁻¹" if per_mass else "mAh"
    with t1:
        _tab_d(runs, qcol, qunit)
    with t2:
        _tab_pulse(runs, method)
    with t3:
        _tab_ocv(runs, qcol, qunit)
    with t4:
        _tab_dqdv(runs)


CH, DIS = "Sạc (I>0)", "Xả (I<0)"


class Run:
    """One GITT measurement: labelled data d, table of pulses res, mass (mg)."""

    def __init__(self, name, d, res, mass):
        self.name, self.d, self.res, self.mass = name, d, res, mass

    def part(self, direction):
        return self.res[self.res["Hướng"] == direction]


def _size_table(sel, geo, MB, VM, S_):
    """Mass and diffusion length of every dataset, editable. Returns {name: (mass mg, L µm)}."""
    col, cm, cl = L("Bộ dữ liệu", "Dataset"), L("Khối lượng hoạt chất (mg)", "Active mass (mg)"), "L (µm)"
    base = pd.DataFrame({col: [d.name for d in sel], cm: [float(d.meta.get("mass_mg") or 0.0) for d in sel],
                         cl: [float(d.meta.get("L_um") or 5.0) for d in sel]})
    if geo == "mVM":
        base = base.drop(columns=cl)
    sig = hash(tuple(map(tuple, base.to_numpy().tolist())))
    ed = st.data_editor(base, hide_index=True, disabled=[col], key=f"gitt_sizes_{sig}", column_config={
        c: st.column_config.NumberColumn(format="%.4f", min_value=0.0) for c in (cm, cl)})
    out = {}
    for k, d in enumerate(sel):
        m = float(ed[cm].iloc[k]) if pd.notna(ed[cm].iloc[k]) else 0.0
        if geo == "mVM":
            length = egitt.effective_length(m * 1e-3, MB, VM, S_) * 1e4
        else:
            length = float(ed[cl].iloc[k]) if pd.notna(ed[cl].iloc[k]) else 0.0
        out[d.name] = (m, length)
    return out


def _looks(runs, s):
    """Colour of a run and direction: charge red / discharge blue for one sample, one colour per sample for several."""
    cols = series_colors(len(runs), s)

    def look(k, direction):
        if len(runs) == 1:
            return RED if direction == CH else BLUE
        return cols[k]
    return look


def _label(runs, run, text):
    return text if len(runs) == 1 else f"{run.name} – {tr(text)}"


def _both(runs, fn):
    """One table of all runs, with a dataset column when there are several."""
    out = []
    for r in runs:
        t = fn(r).copy()
        if len(runs) > 1:
            t.insert(0, "Bộ dữ liệu", r.name)
        out.append(t)
    return pd.concat(out, ignore_index=True)


def _tab_d(runs, qcol, qunit):
    s = common.S()
    c = st.columns(3)
    xax = c[0].radio("Trục x", ["E3", "Q"], horizontal=True, key="gitt_x",
                     format_func=lambda x: {"E3": "Điện thế cân bằng E3", "Q": "Dung lượng"}[x])
    dirs = c[1].multiselect("Hướng", [CH, DIS], default=[CH, DIS], key="gitt_dirs")
    look = _looks(runs, s)
    fig = go.Figure()
    for k, r in enumerate(runs):
        for dr, sym in ((CH, "circle"), (DIS, "square" if len(runs) == 1 else "square-open")):
            g = r.part(dr)
            if dr not in dirs or g.empty:
                continue
            col = look(k, dr)
            fig.add_trace(go.Scatter(x=g["E3 (V)"] if xax == "E3" else g[qcol], y=g["D (cm²/s)"],
                                     mode="lines+markers", name=_label(runs, r, dr),
                                     line=dict(color=col, width=s["line_width"],
                                               dash="dash" if len(runs) > 1 and dr == DIS else "solid"),
                                     marker=dict(color=col, symbol=sym, size=marker_px(s, 1))))
    style_fig(fig, common.potential_title() if xax == "E3" else common.capacity_title(qunit), "<i>D</i> (cm² s⁻¹)", s)
    fig.update_yaxes(type="log", exponentformat="power")
    common.show_fig(fig, "gitt_D", key="gitt_D")
    for r in runs:
        bad = r.res["L²/(Dτ)"] < 5
        if bad.any():
            st.warning(("" if len(runs) == 1 else f"**{r.name}**: ") + tr(
                f"{int(bad.sum())} xung có L²/(Dτ) < 5 → điều kiện τ ≪ L²/D có thể không thoả, D kém tin cậy."))
    tab = _both(runs, lambda r: r.res)
    st.dataframe(tab, hide_index=True, width="stretch",
                 column_config={c: NUMFMT for c in tab.columns if c not in ("Xung", "Hướng", "Bộ dữ liệu")})
    common.download_df(tab, "gitt.csv", key="gitt_dl")


def _relax_end(r, p):
    """Time at which the rest after a pulse ends."""
    nxt = r.d[r.d["time"] > p["t bắt đầu (s)"] + p["τ (s)"]]
    return nxt.loc[nxt["state"] != 0, "time"].min() if (nxt["state"] != 0).any() else r.d["time"].max()


def _tab_pulse(runs, method):
    s = common.S()
    one = len(runs) == 1
    if one:
        d = runs[0].d
        idx = common.downsample(len(d), 20000)
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Scatter(x=d["time"].values[idx] / 3600, y=d["voltage"].values[idx], mode="lines", name="E",
                                 line=dict(color="black", width=1.2)), secondary_y=False)
        fig.add_trace(go.Scatter(x=d["time"].values[idx] / 3600, y=d["current"].values[idx] * 1e3, mode="lines",
                                 name="I", line=dict(color=RED, width=1)), secondary_y=True)
        style_fig(fig, common.time_title(), common.potential_title(), s)
        fig.update_yaxes(title_text=common.current_title(), secondary_y=True, mirror=False)
        fig.update_yaxes(mirror=False, secondary_y=False)
    else:
        fig = time_overlay([(r.name, r.d) for r in runs], s, common.potential_title())
    common.show_fig(fig, "gitt_overview", key="gitt_ov")
    n = max(len(r.res) for r in runs)
    k = st.slider("Chọn xung để phóng to", 1, n, min(5, n), key=f"gitt_k_{n}") if n > 1 else 1
    fz, fs = go.Figure(), go.Figure()
    for r, col in zip(runs, ["black"] if one else series_colors(len(runs), s)):
        if k > len(r.res):
            continue
        p = r.res.iloc[k - 1]
        t0, tau = p["t bắt đầu (s)"], p["τ (s)"]
        end = _relax_end(r, p)
        # window: a little before the pulse until the end of the following relaxation
        g = r.d[(r.d["time"] >= t0 - 0.3 * tau) & (r.d["time"] <= end)]
        fz.add_trace(go.Scatter(x=(g["time"] - t0), y=g["voltage"], mode="lines+markers",
                                name="E" if one else r.name, legendgroup=r.name,
                                line=dict(color=col, width=s["line_width"]),
                                marker=dict(size=marker_px(s, -3), color=col)))
        marks = (("E0", -0.0, p["E0 (V)"]), ("E1", 0, p["E1 (V)"]), ("E2", tau, p["E2 (V)"]),
                 ("E3", float(end - t0), p["E3 (V)"]))
        if one:
            for lab, x_, y_ in marks:
                fz.add_trace(go.Scatter(x=[x_], y=[y_], mode="markers+text", text=[lab],
                                        textposition="middle right", showlegend=False,
                                        marker=dict(size=marker_px(s, 4), color=RED)))
            fz.add_annotation(x=float(end - t0) * 0.6, y=(p["E0 (V)"] + p["E3 (V)"]) / 2,
                              text=f"ΔEs = {p['ΔEs (mV)']:.2f} mV<br>ΔEt = {p['ΔEt (mV)']:.2f} mV<br>"
                                   f"D = {p['D (cm²/s)']:.2e} cm²/s", showarrow=False, align="left",
                              bgcolor="rgba(255,255,255,0.8)")
        else:
            fz.add_trace(go.Scatter(x=[m[1] for m in marks], y=[m[2] for m in marks], mode="markers",
                                    name=f"E0–E3 – {r.name}", legendgroup=r.name, showlegend=False,
                                    marker=dict(size=marker_px(s, 4), color=col, line=dict(color="black", width=1))))
        gp = r.d[(r.d["time"] >= t0) & (r.d["time"] <= t0 + tau)]
        fs.add_trace(go.Scatter(x=np.sqrt(gp["time"] - t0), y=gp["voltage"], mode="markers",
                                name="E vs √t" if one else r.name,
                                **({} if one else dict(marker=dict(color=col)))))
    style_fig(fz, "<i>t</i> − <i>t</i><sub>0</sub> (s)", common.potential_title(), s)
    common.show_fig(fz, f"gitt_pulse{k}", key="gitt_zoom")
    if not one:
        tab = _both(runs, lambda r: r.res.iloc[[k - 1]] if k <= len(r.res) else r.res.iloc[:0])
        tab = tab[["Bộ dữ liệu", "Hướng", "τ (s)", "ΔEs (mV)", "ΔEt (mV)", "D (cm²/s)"]]
        st.dataframe(tab, hide_index=True, width="stretch", column_config={
            c: NUMFMT for c in tab.columns if c not in ("Hướng", "Bộ dữ liệu")})
    if method == "sqrt":
        style_fig(fs, "√(<i>t</i> − <i>t</i><sub>0</sub>) (s<sup>1/2</sup>)", common.potential_title(), s,
                  height=300 if one else 400)
        common.show_fig(fs, "gitt_sqrt", key="gitt_sqrt")


def _tab_ocv(runs, qcol, qunit):
    s = common.S()
    look = _looks(runs, s)
    one = len(runs) == 1
    fig, fr = go.Figure(), go.Figure()
    for k, r in enumerate(runs):
        q = r.res[qcol].to_numpy(float)
        flip = -1 if np.nanmax(q) < -np.nanmin(q) and q[0] < 0 else 1  # a discharge comes first: counted upwards
        for dr, sym in ((CH, "circle"), (DIS, "circle" if one else "circle-open")):
            g = r.part(dr)
            if g.empty:
                continue
            col = look(k, dr)
            fig.add_trace(go.Scatter(x=g[qcol] * flip, y=g["E3 (V)"], mode="lines+markers",
                                     name=_label(runs, r, f"Quasi-OCV {dr}"), marker=dict(symbol=sym, color=col),
                                     line=dict(color=col, width=s["line_width"])))
            fig.add_trace(go.Scatter(x=g[qcol] * flip, y=g["E2 (V)"], mode="lines", name=_label(runs, r, f"CCV {dr}"),
                                     line=dict(color=col, width=1, dash="dot")))
            for nm, c, dash in (("R_IR", "R_IR (Ω)", None), ("R_pol", "R_pol (Ω)", "dash")):
                fr.add_trace(go.Scatter(x=g["E3 (V)"], y=g[c], mode="lines+markers", name=_label(runs, r, f"{nm} {dr}"),
                                        marker=dict(symbol=sym, color=col), line=dict(color=col, dash=dash)))
    style_fig(fig, common.capacity_title(qunit), common.potential_title(), s)
    style_fig(fr, common.potential_title(), "<i>R</i> (Ω)", s)
    g1, g2 = st.columns(2) if one else (st.container(), st.container())  # several samples: room for the legend
    with g1:
        common.show_fig(fig, "gitt_qocv", key="gitt_qocv")
    with g2:
        common.show_fig(fr, "gitt_R", key="gitt_R")


def _tab_dqdv(runs):
    s = common.S()
    gcds = common.datasets("GCD")
    if not gcds:
        st.info("Thêm một bộ dữ liệu GCD để so sánh vị trí đỉnh dQ/dV với cực tiểu của D (chuyển pha).")
        return
    c = st.columns(4)
    gname = c[0].selectbox("Bộ dữ liệu GCD", list(gcds), key="gitt_gcd")
    gds = gcds[gname]
    dd = segment_cached(gds.df, True, False, "cycle" in gds.df, 0.005)
    cyc_opts = sorted(dd.loc[dd["state"] != 0, "cycle_auto"].unique())
    cy = c[1].selectbox("Chu kỳ", cyc_opts, index=min(1, len(cyc_opts) - 1), key=f"gitt_gcd_cy_{gname}")
    br = c[2].radio("Nhánh", [1, -1], format_func=lambda x: "Sạc" if x == 1 else "Xả", key="gitt_gcd_br")
    m = 1000.0 if gds.meta.get("capacity_only") and gds.meta.get("capacity_specific") else gds.meta.get("mass_mg")
    q, v = egcd.get_curve(dd, cy, br, m, None, "mass" if m else "none")
    if q is None:
        st.info(L("Chu kỳ này không có nhánh đã chọn.", "This cycle does not have the chosen branch."))
        return
    dq = edq.dqdv(q, v, br, dv=0.005, smooth=9)
    one = len(runs) == 1
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for r, col in zip(runs, [RED] if one else series_colors(len(runs), s)):
        g = r.part(CH if br == 1 else DIS)
        fig.add_trace(go.Scatter(x=g["E3 (V)"], y=g["D (cm²/s)"], mode="lines+markers",
                                 name="D (GITT)" if one else f"D – {r.name}", marker=dict(color=col),
                                 line=dict(color=col, width=s["line_width"])), secondary_y=False)
    fig.add_trace(go.Scatter(x=dq["V"], y=np.abs(dq["dqdv"]), mode="lines", name=f"|dQ/dV| CK {cy}",
                             line=dict(color=BLUE if one else "black", width=s["line_width"],
                                       dash="solid" if one else "dot")), secondary_y=True)
    style_fig(fig, common.potential_title(), "<i>D</i> (cm² s⁻¹)", s)
    fig.update_yaxes(type="log", secondary_y=False, mirror=False, exponentformat="power")
    fig.update_yaxes(title_text="|d<i>Q</i>/d<i>V</i>|", secondary_y=True, mirror=False)
    common.show_fig(fig, "gitt_vs_dqdv", key="gitt_vs_dq")
    st.caption("Cực tiểu của D thường trùng với đỉnh dQ/dV (vùng hai pha / chuyển pha), nơi giả thiết "
               "dung dịch rắn của GITT kém chính xác nhất.")
