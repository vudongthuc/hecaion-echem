import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st

from echem import cv as ecv
from echem.plotting import BLUE, ORANGE, RED, marker_px, series_colors, style_fig
from ui import common, layout

NUMFMT = st.column_config.NumberColumn(format="%.4g")


def cv_frame(ds, auto: bool) -> pd.DataFrame:
    df = ds.df.copy()
    if auto or "cycle" not in df or df["cycle"].isna().all():
        df["cycle"] = ecv.assign_cycles(df["potential"].to_numpy())
    else:
        df["cycle"] = df["cycle"].astype(float).ffill().bfill().astype(int)
        if df["cycle"].min() == 0:
            df["cycle"] += 1
    return df


def compare_cycles(frames) -> list:
    """Cycles shown at first. One file: its first three; several files: one cycle that all of them have (the second if
    possible, the first one being the activation), so that the samples can be compared."""
    sets = [set(f["cycle"]) for f in frames]
    if len(sets) == 1:
        return sorted(sets[0])[:3]
    common_ = sorted(set.intersection(*sets))
    if not common_:
        return [max(min(x) for x in sets)]
    return [2] if 2 in common_ else common_[-1:]


def used_cycles(f, cycles) -> list:
    """The chosen cycles that a file has; a file with none of them shows its last one, so that it is never missing."""
    have = set(f["cycle"])
    return [cy for cy in cycles if cy in have] or ([max(have)] if cycles else [])


def current_unit_widget(key: str, mass: bool = True):
    opts = ["mA", "µA", "A", "mA/cm²"] + (["A/g", "mA/g"] if mass else [])
    return st.selectbox("Đơn vị dòng", opts, key=key)


def current_factor(unit: str, ds):
    a = ds.meta.get("area_cm2") or 1.0
    m = (ds.meta.get("mass_mg") or 1.0) * 1e-3
    return {"mA": 1e3, "µA": 1e6, "A": 1.0, "mA/cm²": 1e3 / a, "A/g": 1 / m, "mA/g": 1e3 / m}[unit]


def render():
    if not layout.tool_intro("cv"):
        return
    layout.step(2, L("Phân tích", "Analysis"), L("Mỗi thẻ là một phân tích; chọn bộ dữ liệu ngay trong thẻ.",
                                                 "Each tab is one analysis; pick the datasets inside the tab."))
    t1, t2, t3 = st.tabs(["Đường CV", "Phân tích đỉnh theo chu kỳ", "Nhiều tốc độ quét (D, b-value, Dunn)"])
    with t1:
        _tab_curves()
    with t2:
        _tab_peaks()
    with t3:
        _tab_rates()


def _tab_curves():
    s = common.S()
    sel = common.pick_many("CV", key="cvc")
    if not sel:
        return
    c = st.columns(4)
    auto = c[0].toggle("Tự tách chu kỳ theo điểm đảo chiều", value=False, key="cvc_auto",
                       help="Dùng khi file không có cột chu kỳ hoặc cột chu kỳ của máy đo không như mong muốn.")
    frames = [cv_frame(d, auto) for d in sel]
    allc = sorted(set().union(*[set(f["cycle"].unique()) for f in frames]))
    cycles = c[1].multiselect("Chu kỳ", allc, default=compare_cycles(frames),
                              key=f"cvc_cyc_{len(sel) > 1}_{compare_cycles(frames)}")
    unit = c[2].selectbox("Đơn vị dòng", ["mA", "µA", "A", "mA/cm²", "A/g", "mA/g"], key="cvc_unit")
    leg = c[3].radio("Chú thích", ["name", "label"], horizontal=True, key="cvc_leg",
                     format_func=lambda x: {"name": "Tên", "label": "Nhãn"}[x])
    traces = [(d, f, cy) for d, f in zip(sel, frames) for cy in used_cycles(f, cycles)]
    cols = series_colors(len(traces), s, ordered=len(sel) == 1)
    fig = go.Figure()
    for k, (d, f, cy) in enumerate(traces):
        g = f[f["cycle"] == cy]
        nm = common.legend_name(d, leg) + (f" – CK {cy}" if len(cycles) > 1 or len(sel) == 1 or cy not in cycles else "")
        fig.add_trace(go.Scatter(x=g["potential"], y=g["current"] * current_factor(unit, d), mode="lines", name=nm,
                                 line=dict(color=cols[k], width=s["line_width"])))
    style_fig(fig, common.potential_title(), common.current_title(unit), s)
    fig.add_hline(y=0, line=dict(color="grey", width=0.8, dash="dot"))
    common.show_fig(fig, "cv", key="cvc_fig")


def _tab_peaks():
    s = common.S()
    sel = common.pick_many("CV", key="cvp")
    if not sel:
        return
    many = len(sel) > 1
    c = st.columns([1, 1, 2])
    auto = c[0].toggle("Tự tách chu kỳ", value=False, key="cvp_auto")
    unit = c[1].selectbox("Đơn vị dòng", ["mA", "µA", "A", "mA/cm²", "A/g"], key="cvp_unit")
    frames = [cv_frame(d, auto) for d in sel]
    allc = sorted(set().union(*[set(f["cycle"]) for f in frames]))
    first = compare_cycles(frames) if many else allc
    show = c[2].multiselect("Chu kỳ hiển thị", allc, default=first, key=f"cvp_show_{many}_{allc}_{first}")
    emin = min(float(f["potential"].min()) for f in frames)
    emax = max(float(f["potential"].max()) for f in frames)
    w = st.columns(2)
    rk = f"{emin:.6g}_{emax:.6g}"
    win_a = w[0].slider("Cửa sổ tìm đỉnh anot (V)", emin, emax, (emin, emax), 0.005, key=f"cvp_wa_{rk}")
    win_c = w[1].slider("Cửa sổ tìm đỉnh catot (V)", emin, emax, (emin, emax), 0.005, key=f"cvp_wc_{rk}")
    traces = [(i, cy) for i, f in enumerate(frames) for cy in used_cycles(f, show)]
    cols = series_colors(len(traces), s, ordered=len(sel) == 1)
    fig = go.Figure()
    tabs = []
    for d, f in zip(sel, frames):
        t = ecv.cycle_table(f, win_a, win_c)
        fac = current_factor(unit, d)
        for col in ("ipa (A)", "ipc (A)"):
            t[col.replace("(A)", f"({unit})")] = t.pop(col) * fac
        t.insert(0, "Bộ dữ liệu", d.name)
        tabs.append(t)
    ya, yc = f"ipa ({unit})", f"ipc ({unit})"
    for k, (i, cy) in enumerate(traces):
        d, f, t = sel[i], frames[i], tabs[i]
        g = f[f["cycle"] == cy]
        nm = f"{d.name} – CK {cy}" if many else f"CK {cy}"
        fig.add_trace(go.Scatter(x=g["potential"], y=g["current"] * current_factor(unit, d), mode="lines", name=nm,
                                 line=dict(color=cols[k], width=s["line_width"])))
        r = t[t["Chu kỳ"] == cy]
        if len(r):
            r = r.iloc[0]
            fig.add_trace(go.Scatter(x=[r["Epa (V)"], r["Epc (V)"]], y=[r[ya], r[yc]],
                                     mode="markers", showlegend=False,
                                     marker=dict(color=cols[k], size=marker_px(s, 5), symbol="x",
                                                 line=dict(width=1, color="black"))))
    for x0, x1, col in ((*win_a, "rgba(219,79,69,0.06)"), (*win_c, "rgba(48,111,183,0.06)")):
        if (x0, x1) != (emin, emax):
            fig.add_vrect(x0=x0, x1=x1, fillcolor=col, line_width=0)
    style_fig(fig, common.potential_title(), common.current_title(unit), s)
    g1, g2 = st.columns([3, 2])
    with g1:
        common.show_fig(fig, "cv_peaks", key="cvp_fig")
    with g2:
        disp = pd.concat(tabs, ignore_index=True)
        if not many:
            disp = disp.drop(columns="Bộ dữ liệu")
        st.dataframe(disp, hide_index=True, width="stretch",
                     column_config={c: NUMFMT for c in disp.columns if c not in ("Chu kỳ", "Bộ dữ liệu")})
        common.download_df(disp, "cv_peaks.csv", key="cvp_dl")
        st.caption("ΔEp nhỏ (~59/n mV) và |ipa/ipc| ≈ 1 → phản ứng thuận nghịch. ΔEp tăng theo chu kỳ → "
                   "phân cực/điện trở tăng.")


def _tab_rates():
    s = common.S()
    sel = common.pick_many("CV", "Các đường CV ở các tốc độ quét khác nhau", key="cvr", group=True)
    if len(sel) < 2:
        st.info("Cần ít nhất 2 đường CV ở các tốc độ quét khác nhau.")
        return
    st.caption("Kiểm tra tốc độ quét (mV/s) của từng file:")
    vt = pd.DataFrame({"Bộ dữ liệu": [d.name for d in sel],
                       "v (mV/s)": [d.meta.get("scan_rate_mVs", d.label_value) for d in sel]})
    vt = st.data_editor(vt, hide_index=True, disabled=["Bộ dữ liệu"], key="cvr_v_" + "|".join(d.name for d in sel))
    if vt["v (mV/s)"].isna().any() or (vt["v (mV/s)"] <= 0).any():
        st.warning("Hãy nhập tốc độ quét > 0 cho mọi đường.")
        return
    for d, v in zip(sel, vt["v (mV/s)"]):
        d.meta["scan_rate_mVs"] = float(v)
    if vt["v (mV/s)"].nunique() < 2:
        st.info("Cần ít nhất 2 đường CV ở các tốc độ quét khác nhau.")
        return
    order = np.argsort(vt["v (mV/s)"].to_numpy())
    sel = [sel[i] for i in order]
    v = np.array([d.meta["scan_rate_mVs"] for d in sel]) * 1e-3

    c = st.columns(4)
    auto = c[0].toggle("Tự tách chu kỳ", value=False, key="cvr_auto")
    cyc = c[1].number_input("Chu kỳ dùng để phân tích", 1, 100, 2, key="cvr_cyc",
                            help="Nên bỏ chu kỳ 1 (hình thành SEI/hoạt hoá).")
    frames = []
    for d in sel:
        f = cv_frame(d, auto)
        cy = cyc if cyc in set(f["cycle"]) else int(f["cycle"].max())
        frames.append(f[f["cycle"] == cy])
    emin = max(float(f["potential"].min()) for f in frames)
    emax = min(float(f["potential"].max()) for f in frames)
    w = st.columns(2)
    win_a = w[0].slider("Cửa sổ đỉnh anot (V)", emin, emax, (emin, emax), 0.005, key=f"cvr_wa_{emin:.6g}_{emax:.6g}")
    win_c = w[1].slider("Cửa sổ đỉnh catot (V)", emin, emax, (emin, emax), 0.005, key=f"cvr_wc_{emin:.6g}_{emax:.6g}")
    pk = []
    for f in frames:
        dirn, _ = ecv.sweep_direction(f["potential"].to_numpy())
        pk.append(ecv.peaks_for_cycle(f["potential"].to_numpy(), f["current"].to_numpy(), dirn, win_a, win_c))
    pk = pd.DataFrame(pk)
    pk.insert(0, "v (mV/s)", v * 1e3)

    cols = series_colors(len(sel), s)
    g1, g2 = st.columns(2)
    with g1:
        fig = go.Figure()
        for k, (d, f) in enumerate(zip(sel, frames)):
            fig.add_trace(go.Scatter(x=f["potential"], y=f["current"] * 1e3, mode="lines",
                                     name=f"{v[k] * 1e3:g} mV/s", line=dict(color=cols[k], width=s["line_width"])))
        fig.add_trace(go.Scatter(x=pk["Epa (V)"], y=pk["ipa (A)"] * 1e3, mode="markers", name="Đỉnh",
                                 marker=dict(color="black", symbol="x", size=marker_px(s, 3))))
        fig.add_trace(go.Scatter(x=pk["Epc (V)"], y=pk["ipc (A)"] * 1e3, mode="markers", showlegend=False,
                                 marker=dict(color="black", symbol="x", size=marker_px(s, 3))))
        style_fig(fig, common.potential_title(), common.current_title(), s)
        common.show_fig(fig, "cv_scanrates", key="cvr_fig")
    with g2:
        st.markdown("**Randles–Sevcik:** "
                    r"$i_p = 0.4463\,nFAC\sqrt{nFvD/RT}$  (≈ $2.69\times10^5\,n^{3/2}AC\,D^{1/2}v^{1/2}$ ở 25 °C)")
        p = st.columns(4)
        n = p[0].number_input("n (số e⁻)", 1.0, 4.0, 1.0, 1.0, key="cvr_n")
        A = p[1].number_input("A (cm²)", value=float(sel[0].meta.get("area_cm2") or 1.0), min_value=1e-6,
                              format="%.4f", key="cvr_A")
        C = p[2].number_input("C (mol/cm³)", value=0.0228, min_value=1e-9, format="%.5f", key="cvr_C",
                              help="Nồng độ ion Li trong vật liệu (vd. LiFePO₄ ≈ 0.0228 mol/cm³).")
        T = p[3].number_input("T (K)", value=298.15, key="cvr_T")
        origin = st.toggle("Ép đường thẳng qua gốc", key="cvr_origin")
        rs_a = ecv.randles_sevcik(v, pk["ipa (A)"], n, A, C, T, origin)
        rs_c = ecv.randles_sevcik(v, pk["ipc (A)"], n, A, C, T, origin)
        fig = go.Figure()
        xs = np.sqrt(v)
        xx = np.linspace(0, xs.max() * 1.05, 50)
        for name, rs, y, col in (("Anot", rs_a, pk["ipa (A)"].abs(), RED),
                                 ("Catot", rs_c, pk["ipc (A)"].abs(), BLUE)):
            fig.add_trace(go.Scatter(x=xs, y=y * 1e3, mode="markers", name=name,
                                     marker=dict(color=col, size=marker_px(s, 3))))
            fig.add_trace(go.Scatter(x=xx, y=(rs["slope (A·(V/s)^-0.5)"] * xx + rs["intercept (A)"]) * 1e3,
                                     mode="lines", showlegend=False, line=dict(color=col, dash="dash")))
        style_fig(fig, "<i>v</i><sup>1/2</sup> ((V s⁻¹)<sup>1/2</sup>)", "|<i>i</i><sub>p</sub>| (mA)", s,
                  height=360)
        common.show_fig(fig, "randles_sevcik", key="cvr_rs")
        res = pd.DataFrame([{"Nhánh": "Anot", **rs_a}, {"Nhánh": "Catot", **rs_c}])
        st.dataframe(res, hide_index=True, width="stretch",
                     column_config={c: NUMFMT for c in res.columns if c != "Nhánh"})

    st.markdown("---")
    h1, h2 = st.columns(2)
    with h1:
        st.markdown("**b-value:** $i_p = a\\,v^b$  (b ≈ 0.5: khuếch tán; b ≈ 1: điện dung/bề mặt)")
        ba = ecv.b_value(v, pk["ipa (A)"])
        bc = ecv.b_value(v, pk["ipc (A)"])
        fig = go.Figure()
        lv = np.log10(v)
        for name, b, y, col in (("Anot", ba, pk["ipa (A)"].abs(), RED),
                                ("Catot", bc, pk["ipc (A)"].abs(), BLUE)):
            fig.add_trace(go.Scatter(x=lv, y=np.log10(y), mode="markers", name=f"{name}: b = {b['b']:.3f}",
                                     marker=dict(color=col, size=marker_px(s, 3))))
            fig.add_trace(go.Scatter(x=lv, y=b["b"] * lv + b["log a"], mode="lines", showlegend=False,
                                     line=dict(color=col, dash="dash")))
        style_fig(fig, "log (<i>v</i> / V s⁻¹)", "log (|<i>i</i><sub>p</sub>| / A)", s, height=380)
        common.show_fig(fig, "b_value", key="cvr_b")
        common.download_df(pk, "cv_peaks_vs_scanrate.csv", key="cvr_dl")
    with h2:
        st.markdown("**Phương pháp Dunn:** $i(V) = k_1 v + k_2 v^{1/2}$ → phần điện dung $k_1 v$")
        res = ecv.dunn_analysis([{"v": vv, "E": f["potential"].to_numpy(), "I": f["current"].to_numpy()}
                                 for vv, f in zip(v, frames)])
        if "error" in res:
            st.error(res["error"])
            return
        j = st.select_slider("Tốc độ quét hiển thị", options=list(range(len(v))), value=len(v) - 1,
                             format_func=lambda i: f"{v[i] * 1e3:g} mV/s", key="cvr_dunn_v")
        fig = go.Figure()
        f = frames[j]
        fig.add_trace(go.Scatter(x=f["potential"], y=f["current"] * 1e3, mode="lines", name="Tổng",
                                 line=dict(color="black", width=s["line_width"])))
        Eloop = np.r_[res["anodic"]["E"], res["cathodic"]["E"][::-1], res["anodic"]["E"][:1]]
        Iloop = np.r_[res["anodic"]["k1"] * v[j], (res["cathodic"]["k1"] * v[j])[::-1],
                      res["anodic"]["k1"][:1] * v[j]] * 1e3
        fig.add_trace(go.Scatter(x=Eloop, y=Iloop, mode="lines", fill="toself", name="Điện dung (k₁v)",
                                 line=dict(color=BLUE, width=1), fillcolor="rgba(48,111,183,0.3)"))
        style_fig(fig, common.potential_title(), common.current_title(), s, height=380)
        common.show_fig(fig, "dunn_cv", key="cvr_dunn_fig")
        fb = go.Figure()
        fb.add_trace(go.Bar(x=[f"{x * 1e3:g}" for x in v], y=res["capacitive_pct"], name="Điện dung",
                            marker_color=BLUE, text=[f"{p:.0f}%" for p in res["capacitive_pct"]],
                            textposition="inside"))
        fb.add_trace(go.Bar(x=[f"{x * 1e3:g}" for x in v], y=100 - res["capacitive_pct"], name="Khuếch tán",
                            marker_color=ORANGE))
        fb.update_layout(barmode="stack")
        style_fig(fb, "<i>v</i> (mV s⁻¹)", "Đóng góp (%)", s, height=330)
        common.show_fig(fb, "dunn_bars", key="cvr_dunn_bar")
        dt = pd.DataFrame({"v (mV/s)": v * 1e3, "Điện dung (%)": res["capacitive_pct"],
                           "Khuếch tán (%)": 100 - res["capacitive_pct"]})
        common.download_df(dt, "dunn.csv", key="cvr_dunn_dl")
