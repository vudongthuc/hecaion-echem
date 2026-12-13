import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st, tr
from plotly.subplots import make_subplots

from echem import drt as edrt
from echem import eis as eeis
from echem.circuit_draw import circuit_svg
from echem.plotting import RED, contour_figure, marker_px, series_colors, style_fig
from ui import common, layout

LAMBDAS = [1e-6, 3e-6, 1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2, 1e-1, 3e-1, 1.0]
NUMFMT = st.column_config.NumberColumn(format="%.4g")


def _fz(ds):
    f = ds.df["freq"].to_numpy(float)
    z = ds.df["z_re"].to_numpy(float) + 1j * ds.df["z_im"].to_numpy(float)
    return f, z


@st.cache_data(show_spinner=False, max_entries=300, ttl=3600)
def _drt_cached(freq, zre, zim, lam, ppd, fwhm, order, used, incL, weighting, drop):
    return edrt.compute_drt(freq, zre, zim, lam=lam, ppd=ppd, fwhm_coeff=fwhm, deriv_order=order,
                            data_used=used, include_L=incL, weighting=weighting, drop_inductive=drop)


@st.cache_data(show_spinner=False, max_entries=50, ttl=3600)
def _drt_map_cached(items, lam, ppd, fwhm, order, weighting, incL, normalize, drop):
    data = [{"freq": np.array(f), "z_re": np.array(a), "z_im": np.array(b), "label": l} for f, a, b, l in items]
    return edrt.drt_map(data, lam, ppd=ppd, fwhm_coeff=fwhm, deriv_order=order, weighting=weighting,
                        include_L=incL, normalize=normalize, drop_inductive=drop)


def render():
    if not layout.tool_intro("eis"):
        return
    layout.step(2, L("Phân tích", "Analysis"), L("Mỗi thẻ là một phân tích; chọn bộ dữ liệu ngay trong thẻ.",
                                                 "Each tab is one analysis; pick the datasets inside the tab."))
    t0, t1, t2, t3, t4, t5 = st.tabs(["Nyquist", "Bode", "Fit mạch tương đương", "Kiểm tra Kramers–Kronig", "DRT",
                                      "Bản đồ DRT (contour)"])
    with t0:
        _tab_nyquist()
    with t1:
        _tab_bode()
    with t3:
        _tab_kk()
    with t4:
        _tab_drt()
    with t5:
        _tab_drt_map()
    with t2:  # last: the circuit fits are the slowest part of the page
        _tab_fit()


# --------------------------------------------------------------------------------------
def nyquist_fig(items, s, area=1.0, mark_decades=False, equal=True):
    """items: list of (name, freq, z, mode, color, dash)."""
    fig = go.Figure()
    for name, f, z, mode, color, dash in items:
        zz = z * area
        fig.add_trace(go.Scatter(x=zz.real, y=-zz.imag, mode=mode, name=name,
                                 line=dict(color=color, width=s["line_width"], dash=dash),
                                 marker=dict(size=s["marker_size"], color=color),
                                 customdata=f, hovertemplate="f = %{customdata:.3g} Hz<br>Z' = %{x:.4g}<br>"
                                                             "−Z'' = %{y:.4g}<extra>%{fullData.name}</extra>"))
        if mark_decades and "markers" in mode:
            lf = np.log10(f)
            for dec in range(int(np.floor(lf.min())), int(np.ceil(lf.max())) + 1):
                k = np.argmin(np.abs(lf - dec))
                if abs(lf[k] - dec) < 0.06:
                    fig.add_annotation(x=zz.real[k], y=-zz.imag[k], text=f"10<sup>{dec}</sup> Hz",
                                       showarrow=True, arrowhead=0, ax=18, ay=-18, font=dict(size=s["font_size"] - 4,
                                                                                            color=color))
    u = "Ω cm²" if area != 1.0 else "Ω"
    style_fig(fig, f"<i>Z</i>' ({u})", f"−<i>Z</i>'' ({u})", s, equal_aspect=equal)
    return fig


def bode_fig(items, s, area=1.0):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06)
    for name, f, z, mode, color, dash in items:
        zz = z * area
        kw = dict(mode=mode, line=dict(color=color, width=s["line_width"], dash=dash),
                  marker=dict(size=marker_px(s, -1), color=color))
        fig.add_trace(go.Scatter(x=f, y=np.abs(zz), name=name, legendgroup=name, **kw), row=1, col=1)
        fig.add_trace(go.Scatter(x=f, y=-np.angle(zz, deg=True), name=name, legendgroup=name, showlegend=False,
                                 **kw), row=2, col=1)
    style_fig(fig, None, None, s, height=int(s["height"] * 1.15))
    fig.update_xaxes(type="log")
    fig.update_yaxes(type="log", row=1, col=1, title_text="|<i>Z</i>| (" + ("Ω cm²" if area != 1 else "Ω") + ")")
    fig.update_yaxes(row=2, col=1, title_text="−Phase (°)")
    fig.update_xaxes(row=2, col=1, title_text="<i>f</i> (Hz)")
    return fig


def _eis_items(sel, s, legend_mode):
    cols = series_colors(len(sel), s)
    return [(common.legend_name(d, legend_mode), *_fz(d), "markers+lines", cols[i], None) for i, d in enumerate(sel)]


def _area_controls(c_norm, c_area, sel, prefix: str) -> float:
    norm = c_norm.toggle("Nhân diện tích (Ω·cm²)", key=f"{prefix}_norm")
    area = c_area.number_input("Diện tích (cm²)", value=float(sel[0].meta.get("area_cm2") or 1.0), min_value=1e-6,
                               key=f"{prefix}_area", disabled=not norm)
    return area if norm else 1.0


def _legend_radio(where, prefix: str) -> str:
    return where.radio("Chú thích theo", ["name", "label"], horizontal=True, key=f"{prefix}_leg",
                       format_func=lambda x: {"name": "Tên", "label": "Nhãn"}[x])


def _tab_nyquist():
    s = common.S()
    sel = common.pick_many("EIS", key="nyq", role="eis")
    if not sel:
        return
    c = st.columns(5)
    a = _area_controls(c[0], c[1], sel, "nyq")
    legend_mode = _legend_radio(c[2], "nyq")
    marks = c[3].toggle("Đánh dấu các thập phân tần số", key="nyq_marks")
    equal = c[4].toggle("Trục 1:1", value=True, key="nyq_eq")
    fig = nyquist_fig(_eis_items(sel, s, legend_mode), s, a, marks, equal)
    if equal:  # a near-square frame by default rather than the full page width
        fig.update_layout(width=int(fig.layout.height * 1.3))
    common.show_fig(fig, "nyquist", key="nyq_fig")
    with st.expander("Bảng giá trị đặc trưng"):
        rows = []
        for d in sel:
            f, z = _fz(d)
            rows.append({"Bộ dữ liệu": d.name, "Nhãn": d.label_value, "R_s – cắt trục thực tần số cao (Ω)":
                         eeis.hf_intercept(f, z), "Z' tại f min (Ω)": z.real[np.argmin(f)],
                         "f min (Hz)": f.min(), "f max (Hz)": f.max(), "Số điểm": len(f)})
        tab = pd.DataFrame(rows)
        st.dataframe(tab, hide_index=True, width="stretch")
        common.download_df(tab, "eis_tom_tat.csv", key="nyq_dl")


def _tab_bode():
    s = common.S()
    sel = common.pick_many("EIS", key="bode", role="eis")
    if not sel:
        return
    c = st.columns(5)
    a = _area_controls(c[0], c[1], sel, "bode")
    legend_mode = _legend_radio(c[2], "bode")
    common.show_fig(bode_fig(_eis_items(sel, s, legend_mode), s, a), "bode", key="bode_fig")


# --------------------------------------------------------------------------------------
def _circuit_picture(circ):
    layout.rich(f'<div class="ele-thumb ele-circ">{circuit_svg(circ)}</div>')


def _circuit_gallery():
    """All preset circuits as drawings; the button under a drawing selects it."""
    import streamlit as raw

    @raw.dialog(L("Chọn mạch mẫu theo hình", "Pick a preset circuit by its drawing"), width="large")
    def _show():
        st.caption(L("R: điện trở · C: tụ điện · CPE: phần tử pha không đổi · L: cảm kháng · W: khuếch tán Warburg "
                     "(W bán vô hạn, Wₒ hữu hạn hở, Wₛ hữu hạn kín).",
                     "R: resistor · C: capacitor · CPE: constant-phase element · L: inductor · W: Warburg diffusion "
                     "(W semi-infinite, Wₒ finite open, Wₛ finite short)."))
        cols = st.columns(2)
        for i, (expr, desc) in enumerate(eeis.PRESET_CIRCUITS.items()):
            with cols[i % 2].container(border=True, key=f"ele_circ_{i}"):
                _circuit_picture(expr)
                st.markdown(f"**{tr(desc)}**  \n`{expr}`")
                if st.button(L("Dùng mạch này", "Use this circuit"), key=f"fit_use_{i}", width="stretch",
                             type="primary" if st.session_state.get("fit_preset") == expr else "secondary"):
                    st.session_state["fit_preset_req"] = expr
                    st.rerun()

    _show()


FEW_POINTS = "Không đủ điểm trong khoảng tần số đã chọn."
AUTO_FIT_MAX = 12  # more spectra than this are fitted on a click, so that the page still opens at once


@st.cache_data(show_spinner=False, max_entries=500, ttl=3600)
def _fit_cached(freq, zre, zim, expr, weighting, flo, fhi, drop, p0=None, fixed=None):
    """Fit of one spectrum. p0 / fixed: starting values and fixed parameters (None: estimated from the spectrum).
    Returns the result of eeis.fit_circuit plus n_dropped, or {"error": message}."""
    circ = eeis.Circuit(expr)
    f = np.asarray(freq, float)
    z = np.asarray(zre, float) + 1j * np.asarray(zim, float)
    win = (f >= flo) & (f <= fhi)
    cap = eeis.capacitive_points(z) if drop else np.ones(len(f), dtype=bool)
    keep = win & cap
    try:
        if keep.sum() < 3:
            raise ValueError(FEW_POINTS)
        start = np.asarray(p0, float) if p0 is not None else eeis.initial_guess(circ, f[keep], z[keep])
        res = eeis.fit_circuit(circ, f[keep], z[keep], start, weighting=weighting,
                               fixed=None if fixed is None else np.asarray(fixed, bool))
    except Exception as e:
        return {"error": str(e)}
    res["n_dropped"] = int((win & ~cap).sum())
    return res


def _tab_fit():
    s = common.S()
    ss = st.session_state
    starts = ss.setdefault("eis_starts", {})  # {(dataset, circuit): (starting values, fixed)} typed by the user
    if "fit_preset_req" in ss:  # chosen in the gallery of drawings
        ss["fit_preset"] = ss.pop("fit_preset_req")
    sel = common.pick_many("EIS", "Các phổ cần fit", key="fit", role="eis")
    if not sel:
        return
    c1, c2 = st.columns([1, 2])
    with c1:
        presets = list(eeis.PRESET_CIRCUITS)
        pre = st.selectbox("Mạch mẫu", presets + ["(tự nhập)"], key="fit_preset",
                           format_func=lambda x: f"{x}  —  {eeis.PRESET_CIRCUITS[x]}" if x in eeis.PRESET_CIRCUITS
                           else x)
        expr = st.text_input("Biểu thức mạch", value=pre if pre in eeis.PRESET_CIRCUITS else "R0-p(R1,CPE1)-W1",
                             key=f"fit_expr_{pre}",
                             help="Nối tiếp: '-' ; song song: p(A,B). Phần tử: R, C, L, CPE, W, Wo, Ws + chỉ số.")
        try:
            circ = eeis.Circuit(expr)
        except ValueError as e:
            circ = None
            st.error(str(e))
        else:
            _circuit_picture(circ)
        if st.button(L("Chọn mạch theo hình", "Pick a circuit by its drawing"), icon=":material/schema:",
                     key="fit_gallery", width="stretch"):
            _circuit_gallery()
    if circ is None:
        return
    spectra = [_fz(d) for d in sel]
    lf0 = float(np.floor(min(np.log10(f.min()) for f, _ in spectra) * 10) / 10)
    lf1 = float(np.ceil(max(np.log10(f.max()) for f, _ in spectra) * 10) / 10)
    many = len(sel) > 1
    with c2:
        cc = st.columns(2)
        frange = cc[0].slider("Khoảng tần số dùng để fit (log₁₀ Hz)", lf0, lf1, (lf0, lf1), 0.1,
                              key=f"fit_fr_{lf0:g}_{lf1:g}")
        weighting = cc[1].radio("Trọng số", ["modulus", "unit"], horizontal=True, key="fit_w",
                                format_func=lambda x: {"modulus": "1/|Z| (khuyên dùng)", "unit": "Bằng nhau"}[x])
        tg = st.columns(2)
        has_L = "L" in circ.param_kinds
        drop = tg[0].toggle(
            L("Bỏ điểm Z'' > 0", "Drop points with Z'' > 0"), value=not has_L, key=f"fit_drop_{has_L}",
            help=L("Các điểm nằm trên trục thực (Z'' > 0) ở tần số rất cao chủ yếu do dây đo và thiết bị; mạch không "
                   "có L không mô tả được chúng nên đường fit bị kéo lệch. Các điểm này vẫn hiện trên đồ thị.",
                   "The points above the real axis (Z'' > 0) at very high frequency come mostly from the cables and "
                   "the instrument; a circuit without L cannot describe them, so they pull the fit off. They are "
                   "still shown in the plot."))
        seq = many and tg[1].toggle("Fit nối tiếp (dùng kết quả phổ trước làm giá trị ban đầu)", value=False,
                                    key="fitbatch_seq")
        box = st.expander(L("Giá trị ban đầu và tham số cố định", "Starting values and fixed parameters"),
                          icon=":material/tune:", expanded=not many)
    # large sets wait for a click; the same set is then fitted again whenever a setting changes
    todo = hash((expr, tuple(d.name for d in sel)))
    if len(sel) > AUTO_FIT_MAX and ss.get("eis_fit_go") != todo:
        st.info(L("Đã chọn {} phổ. Bấm nút dưới đây để fit tất cả.",
                  "{} spectra are selected. Press the button below to fit them all.").format(len(sel)))
        if not st.button("Fit tất cả", icon=":material/playlist_play:", type="primary", key="fitbatch_go"):
            return
        ss["eis_fit_go"] = todo
    fits, pstart = [], None
    with st.spinner("Đang fit..."):
        for d, (f, z) in zip(sel, spectra):
            p0, fixed = starts.get((d.name, circ.expr), (None, None))
            if p0 is None and seq and pstart is not None:
                p0 = pstart
            r = _fit_cached(f, z.real, z.imag, circ.expr, weighting, 10 ** frange[0] * 0.999, 10 ** frange[1] * 1.001,
                            drop, p0, fixed)
            if "error" not in r:
                pstart = tuple(float(x) for x in r["params"])
            fits.append(r)
    done = [(d, sp, r) for d, sp, r in zip(sel, spectra, fits) if "error" not in r]
    for d, r in zip(sel, fits):
        if "error" in r:
            st.error(L("{} – Fit lỗi: {}", "{} – Fit error: {}").format(d.name, tr(r["error"])))

    with box:
        det = common.pick_detail(sel, L("Phổ xem chi tiết", "Spectrum shown in detail"), "fit_detail")
        k = [d.name for d in sel].index(det.name)
        res = fits[k]
        own = (det.name, circ.expr) in starts
        src = st.radio(L("Bắt đầu từ", "Start from"), ["auto", "res"], horizontal=True, key="fit_src",
                       format_func=lambda x: {"auto": L("Ước lượng từ phổ", "Estimate from the spectrum"),
                                              "res": L("Kết quả fit hiện tại", "Current fit result")}[x])
        f, z = spectra[k]
        if src == "res" and "error" not in res:
            base = np.asarray(res["params"], float)
        else:
            cap = eeis.capacitive_points(z) if drop else np.ones(len(f), dtype=bool)
            base = np.asarray(eeis.initial_guess(circ, f[cap], z[cap]), float)
        fix0 = list(starts[(det.name, circ.expr)][1]) if own else [False] * len(base)
        ig = pd.DataFrame({"Tham số": circ.param_names, "Giá trị ban đầu": base, "Cố định": fix0})
        sig = hash((tuple(np.round(np.log(np.maximum(base, 1e-30)), 6)), tuple(fix0)))
        ig = st.data_editor(ig, hide_index=True, disabled=["Tham số"], width="stretch",
                            key=f"fit_ig_{det.name}_{circ.expr}_{sig}", column_config={"Giá trị ban đầu": NUMFMT})
        row = st.container(horizontal=True)
        if row.button(L("Fit lại với các giá trị này", "Fit again from these values"), icon=":material/play_arrow:",
                      key="fit_go"):
            starts[(det.name, circ.expr)] = (tuple(float(x) for x in ig["Giá trị ban đầu"]),
                                             tuple(bool(x) for x in ig["Cố định"]))
            st.rerun()
        if own and row.button(L("Về tự động", "Back to automatic"), icon=":material/restart_alt:", key="fit_auto"):
            starts.pop((det.name, circ.expr), None)
            st.rerun()
    if not done:
        return
    cols = series_colors(len(sel), s)
    col_of = {d.name: c for d, c in zip(sel, cols)}
    r1, r2 = st.columns([1, 2])
    with r1:
        if "error" not in res:
            if many:
                st.markdown(f"**{det.name}**")
            tab = eeis.params_table(circ, res["params"], res["rel_err_pct"])
            st.dataframe(tab, hide_index=True, width="stretch",
                         column_config={"Giá trị": NUMFMT, "Sai số (%)": st.column_config.NumberColumn(format="%.2f")})
            st.caption(f"χ² (đã chia bậc tự do) = {res['chi2']:.3e} · {':material/check_circle: hội tụ' if res['success'] else ':material/warning: ' + str(res['message'])}")
            if res["n_dropped"]:
                st.caption(L("Số điểm Z'' > 0 đã bỏ khi fit: {}.", "Points with Z'' > 0 left out of the fit: {}.")
                           .format(res["n_dropped"]))
            if len(res["derived"]):
                st.markdown("**Điện dung hiệu dụng (Brug) & tần số đặc trưng**")
                st.dataframe(res["derived"], hide_index=True, width="stretch",
                             column_config={c: NUMFMT for c in res["derived"].columns if c != "Cặp"})
            common.download_df(tab, f"fit_{det.name}.csv", key="fit_dl")
    with r2:
        items = []
        for d, (f, z), r in done:
            ff = np.geomspace(f.min(), f.max(), 300)
            items.append((d.name, f, z, "markers", col_of[d.name], None))
            items.append((f"Fit – {d.name}" if many else "Fit", ff, circ.impedance(r["params"], ff), "lines",
                          col_of[d.name] if many else RED, None))
        common.show_fig(_pair_legend(nyquist_fig(items, s), many), "fit_nyquist", key="fit_nyq")
    if not many:
        return

    rows = []
    for d, _, r in done:
        row = {"Bộ dữ liệu": d.name, "Nhãn": d.label_value, "χ²": r["chi2"]}
        for nm, v, e in zip(circ.param_names, r["params"], r["rel_err_pct"]):
            row[nm] = v
            row[f"{nm} (± %)"] = e
        for _, dr in r["derived"].iterrows():
            row[f"C_eff[{dr['Cặp']}]"] = dr["C_eff (F)"]
        rows.append(row)
    bt = pd.DataFrame(rows)
    pcols = [c for c in bt.columns if c not in ("Bộ dữ liệu", "Nhãn") and not c.endswith("(± %)")]
    st.markdown("**" + L("Kết quả fit của mọi phổ", "Fit results of every spectrum") + "**")
    g1, g2 = st.columns(2)
    with g1:
        err = st.toggle(L("Hiện sai số (%)", "Show the errors (%)"), key="fit_err")
        show = bt if err else bt[["Bộ dữ liệu", "Nhãn"] + pcols]
        if bt["Nhãn"].isna().all():
            show = show.drop(columns="Nhãn")
        st.dataframe(show, hide_index=True, width="stretch",
                     column_config={c: NUMFMT for c in show.columns if c != "Bộ dữ liệu"})
        common.download_df(bt, "fit_hang_loat.csv", key="fitbatch_dl")
    with g2:
        y = st.columns([3, 1], vertical_alignment="bottom")
        yc = y[0].multiselect("Tham số cần vẽ", pcols, default=[c for c in pcols if c.startswith("R")][:3],
                              key=f"fitbatch_y_{circ.expr}")
        ylog = y[1].toggle("Trục y log", key="fitbatch_log")
        by_label = bt["Nhãn"].notna().all() and bt["Nhãn"].is_unique
        xv = bt["Nhãn"] if by_label else bt["Bộ dữ liệu"]
        fig = go.Figure()
        for c in yc:
            fig.add_trace(go.Scatter(x=xv, y=bt[c], mode="lines+markers", name=c,
                                     line=dict(width=s["line_width"]), marker=dict(size=marker_px(s, 2))))
        style_fig(fig, (sel[0].meta.get("label") or "Nhãn") if by_label else None, "Giá trị", s, height=380)
        if ylog:
            fig.update_yaxes(type="log")
        common.show_fig(fig, "fit_params_vs_label", key="fitbatch_fig")


def _pair_legend(fig, many: bool):
    """Measured points and the curve fitted to them share one legend entry when several spectra are shown."""
    if many:
        for i in range(0, len(fig.data) - 1, 2):
            fig.data[i].legendgroup = fig.data[i + 1].legendgroup = fig.data[i].name
            fig.data[i + 1].showlegend = False
    return fig


# --------------------------------------------------------------------------------------
@st.cache_data(show_spinner=False, max_entries=500, ttl=3600)
def _kk_cached(freq, zre, zim, c, addL, addC):
    z = np.asarray(zre, float) + 1j * np.asarray(zim, float)
    return eeis.lin_kk(np.asarray(freq, float), z, c=c, add_inductance=addL, add_capacitance=addC)


def _tab_kk():
    s = common.S()
    sel = common.pick_many("EIS", key="kk", role="eis")
    if not sel:
        return
    c2, c3, c4 = st.columns(3)
    cval = c2.slider("Ngưỡng μ (Schönleber)", 0.5, 0.95, 0.85, 0.01, key="kk_c")
    addL = c3.toggle("Thêm cảm kháng L", value=True, key="kk_L")
    addC = c4.toggle("Thêm tụ nối tiếp (đuôi khuếch tán)", value=True, key="kk_C")
    many = len(sel) > 1
    cols = series_colors(len(sel), s)
    rows, items = [], []
    fig = go.Figure()
    fig.add_hrect(y0=-1, y1=1, fillcolor="lightgrey", opacity=0.3, line_width=0)
    for d, col in zip(sel, cols):
        f, z = _fz(d)
        r = _kk_cached(f, z.real, z.imag, cval, addL, addC)
        mx = float(max(np.max(np.abs(r["res_re_pct"])), np.max(np.abs(r["res_im_pct"]))))
        rows.append({"Bộ dữ liệu": d.name, "M": r["M"], "μ": r["mu"], L("Sai lệch lớn nhất (%)", "Largest deviation (%)"): mx,
                     L("Đánh giá", "Verdict"): L("Tốt", "Good") if mx < 1 else
                     L("Vừa phải", "Moderate") if mx < 3 else L("Lớn", "Large")})
        for nm, y, dash, sym in (("Δ Re", r["res_re_pct"], "solid", "circle"),
                                 ("Δ Im", r["res_im_pct"], "dash", "circle-open")):
            kw = dict(line=dict(color=col, dash=dash), marker=dict(color=col, symbol=sym)) if many else {}
            fig.add_trace(go.Scatter(x=f, y=y, mode="markers+lines", name=f"{d.name} – {nm}" if many else nm, **kw))
        items.append((d.name, f, z, "markers", col, None))
        items.append((f"Lin-KK – {d.name}" if many else "Lin-KK", f, r["z_fit"], "lines",
                      col if many else RED, None))
    if many:
        tab = pd.DataFrame(rows)
        st.dataframe(tab, hide_index=True, width="stretch", column_config={
            "μ": st.column_config.NumberColumn(format="%.3f"), tab.columns[3]: st.column_config.NumberColumn(format="%.2f")})
        st.caption(L("Sai lệch dưới 1 %: dữ liệu tuân thủ tốt quan hệ Kramers–Kronig. Trên 3 %: có thể bị trôi hoặc "
                     "nhiễu, nên kiểm tra các điểm sai lệch lớn.",
                     "Deviation below 1 %: the data follow the Kramers–Kronig relations well. Above 3 %: drift or "
                     "noise is likely; check the points with a large deviation."))
    else:
        m1, m2, m3 = st.columns(3)
        m1.metric("Số phần tử RC (M)", rows[0]["M"])
        m2.metric("μ", f"{rows[0]['μ']:.3f}")
        m3.metric("Sai lệch lớn nhất", f"{mx:.2f} %", help="< 1% thường được coi là dữ liệu tuân thủ K-K tốt.")
        if mx < 1:
            st.success("Dữ liệu tuân thủ tốt quan hệ Kramers–Kronig (tuyến tính, nhân quả, ổn định).")
        elif mx < 3:
            st.warning("Sai lệch vừa phải – kiểm tra vùng tần số có sai lệch lớn (thường là tần số rất thấp/cao).")
        else:
            st.error("Sai lệch lớn – dữ liệu có thể bị trôi (không ổn định) hoặc nhiễu; cân nhắc loại bỏ các điểm đó.")
    style_fig(fig, "<i>f</i> (Hz)", "Sai lệch (% |Z|)", s)
    fig.update_xaxes(type="log")
    g1, g2 = st.columns(2)
    with g1:
        common.show_fig(fig, "linkk", key="kk_fig")
    with g2:
        common.show_fig(_pair_legend(nyquist_fig(items, s), many), "linkk_nyquist", key="kk_nyq")


# --------------------------------------------------------------------------------------
def _suggest_lambda(freq, zre, zim, ppd, fwhm, order, incL, weighting, drop):
    scan = edrt.lambda_reim_scan(freq, zre, zim, LAMBDAS[:-2], ppd=ppd, fwhm_coeff=fwhm, deriv_order=order,
                                 include_L=incL, weighting=weighting, drop_inductive=drop)
    best = float(scan.loc[scan["Re-Im discrepancy"].idxmin(), "lambda"])
    st.session_state["drt_lam"] = best
    st.session_state["drt_scan"] = scan


def _drt_controls(prefix: str):
    c = st.columns(6)
    st.session_state.setdefault(f"{prefix}_lam", 1e-3)
    lam = c[0].select_slider("λ (điều chuẩn)", LAMBDAS, key=f"{prefix}_lam", format_func=lambda x: f"{x:.0e}")
    order = c[1].radio("Bậc đạo hàm phạt", [1, 2], index=1, horizontal=True, key=f"{prefix}_ord")
    fwhm = c[2].slider("Hệ số FWHM của RBF", 0.1, 2.0, 0.5, 0.05, key=f"{prefix}_fwhm",
                       help="Nhỏ → hàm cơ sở rộng (trơn hơn). DRTtools mặc định 0.5.")
    ppd = c[3].slider("Số điểm τ / thập phân", 5, 25, 10, key=f"{prefix}_ppd")
    weighting = c[4].radio("Trọng số", ["none", "modulus"], horizontal=True, key=f"{prefix}_w",
                           format_func=lambda x: {"none": "Không", "modulus": "1/|Z|"}[x])
    with c[5]:
        incL = st.toggle("Có cảm kháng L", value=True, key=f"{prefix}_L")
        drop = st.toggle(
            L("Bỏ điểm Z'' > 0", "Drop points with Z'' > 0"), value=True, key=f"{prefix}_drop",
            help=L("Các điểm nằm trên trục thực (Z'' > 0) ở tần số rất cao chủ yếu do dây đo và thiết bị. Phần thực "
                   "của chúng thường giảm khi tần số tăng, điều mà R∞ + jωL + γ không mô tả được, nên khi giữ "
                   "lại chúng R∞ bị kéo về 0. Bỏ đi giống tuỳ chọn \"Discard inductive data\" của DRTtools; "
                   "L vẫn hiệu chỉnh phần cảm kháng nhỏ còn lại ở các điểm được giữ.",
                   "The points above the real axis (Z'' > 0) at very high frequency come mostly from the cables "
                   "and the instrument. Their real part often falls as the frequency rises, which R∞ + jωL + γ "
                   "cannot reproduce, so keeping them pulls R∞ down to 0. Dropping them matches the \"Discard "
                   "inductive data\" option of DRTtools; L still corrects the small inductive shift of the points "
                   "that are kept."))
    return lam, order, fwhm, ppd, weighting, incL, drop


def _tab_drt():
    s = common.S()
    st.caption("Mô hình: Z(ω) = R∞ + jωL + ∫ γ(ln τ)/(1 + jωτ) d ln τ, giải bằng điều chuẩn Tikhonov + ràng "
               "buộc γ ≥ 0 (hàm cơ sở Gauss). Diện tích dưới đỉnh γ–ln τ = điện trở phân cực của quá trình đó.")
    sel = common.pick_many("EIS", L("Các phổ", "Spectra"), key="drt", role="drt")
    if not sel:
        return
    lam, order, fwhm, ppd, weighting, incL, drop = _drt_controls("drt")
    c = st.columns(4)
    used = c[0].radio("Dữ liệu dùng", ["both", "re", "im"], horizontal=True, key="drt_used",
                      format_func=lambda x: {"both": "Re + Im", "re": "Chỉ Re", "im": "Chỉ Im"}[x])
    xaxis = c[1].radio("Trục x", ["tau", "f"], horizontal=True, key="drt_x",
                       format_func=lambda x: {"tau": "τ (s)", "f": "f (Hz)"}[x])
    prom = c[2].slider("Độ nổi bật tối thiểu của đỉnh (% max)", 1, 30, 3, key="drt_prom") / 100
    f0, z0 = _fz(sel[0])
    c[3].button("Gợi ý λ", icon=":material/lightbulb:", help=L("Chọn λ bằng Re-Im cross-validation trên phổ đầu tiên.", "Choose λ by Re-Im cross-validation on "
                                                                         "the first spectrum."),
                key="drt_suggest", on_click=_suggest_lambda,
                args=(f0, z0.real, z0.imag, ppd, fwhm, order, incL, weighting, drop))
    if "drt_scan" in st.session_state:
        with st.expander("Kết quả quét λ", expanded=False):
            sc = st.session_state["drt_scan"]
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_trace(go.Scatter(x=sc["lambda"], y=sc["Re-Im discrepancy"], mode="lines+markers",
                                     name="Re-Im discrepancy"), secondary_y=False)
            fig.add_trace(go.Scatter(x=sc["lambda"], y=sc["RMS residual (%)"], mode="lines+markers",
                                     name="RMS residual (%)"), secondary_y=True)
            style_fig(fig, "λ", "Re-Im discrepancy", s, height=320)
            fig.update_xaxes(type="log")
            fig.update_yaxes(type="log", secondary_y=False)
            fig.update_yaxes(title_text="RMS residual (%)", secondary_y=True)
            common.show_fig(fig, "lambda_scan", key="drt_scan_fig")
            st.caption("λ gợi ý = điểm cực tiểu của Re-Im discrepancy (Saccoccio et al., 2014).")

    results = []
    for d in sel:
        f, z = _fz(d)
        results.append(_drt_cached(f, z.real, z.imag, lam, ppd, fwhm, order, used, incL, weighting, drop))
    cols = series_colors(len(sel), s)
    many = len(sel) > 1
    name = L("Bộ dữ liệu", "Dataset")
    fig = go.Figure()
    all_peaks, summary = [], []
    for i, (d, r) in enumerate(zip(sel, results)):
        x = r["tau"] if xaxis == "tau" else 1 / (2 * np.pi * r["tau"])
        fig.add_trace(go.Scatter(x=x, y=r["gamma"], mode="lines", name=d.name,
                                 line=dict(color=cols[i], width=s["line_width"])))
        peaks = edrt.find_drt_peaks(r["tau"], r["gamma"], prom)
        f, z = _fz(d)
        summary.append({name: d.name, "R∞ (Ω)": r["R_inf"], L("R_s đo (Ω)", "Measured R_s (Ω)"):
                        eeis.hf_intercept(f, z), "R_pol (Ω)": r["R_pol"], L("Số đỉnh", "Peaks"): len(peaks),
                        L("Điểm Z'' > 0 đã bỏ", "Points with Z'' > 0 left out"): r.get("n_dropped") or 0})
        if len(peaks):
            all_peaks.append(peaks.assign(**{name: d.name})[[name] + list(peaks.columns)] if many else peaks)
        if len(peaks) and len(sel) <= 8:  # more curves: the marks would hide them
            px_ = peaks["τ (s)"] if xaxis == "tau" else peaks["f (Hz)"]
            col = cols[i] if many else "black"
            fig.add_trace(go.Scatter(x=px_, y=peaks["γ (Ω)"], mode="markers" if many else "markers+text",
                                     name=L("Đỉnh – {}", "Peaks – {}").format(d.name) if many else "Đỉnh",
                                     showlegend=not many, text=[f"P{j + 1}" for j in range(len(peaks))],
                                     textposition="top center",
                                     marker=dict(symbol="triangle-down", size=marker_px(s, 4), color=col,
                                                 line=dict(color="black", width=1 if many else 0))))
    peaks = pd.concat(all_peaks, ignore_index=True) if all_peaks else pd.DataFrame()
    style_fig(fig, "<i>τ</i> (s)" if xaxis == "tau" else "<i>f</i> (Hz)", "<i>γ</i> (Ω)", s)
    fig.update_xaxes(type="log")
    if xaxis == "f":
        fig.update_xaxes(autorange="reversed")
    g1, g2 = st.columns([3, 2])
    with g1:
        common.show_fig(fig, "drt", key="drt_fig")
    with g2:
        if many:
            tab = pd.DataFrame(summary)
            st.dataframe(tab, hide_index=True, width="stretch", height=min(300, 38 + 35 * len(tab)),
                         column_config={c: NUMFMT for c in tab.columns[1:4]})
        else:
            main = results[0]
            m = st.columns(3)
            m[0].metric("R∞ (Ω)", f"{main['R_inf']:.4g}",
                        help=L("Điện trở ở tần số vô cùng theo mô hình DRT. R∞ ≤ R_s: giao điểm đo được còn gồm điện "
                               "trở của các quá trình rất nhanh mà DRT tách thành đỉnh riêng.",
                               "Resistance at infinite frequency from the DRT model. R∞ ≤ R_s: the measured intercept "
                               "also holds the resistance of very fast processes that the DRT shows as peaks."))
            m[1].metric(L("R_s đo (Z'' = 0)", "Measured R_s (Z'' = 0)"), f"{eeis.hf_intercept(f0, z0):.4g}",
                        help=L("Giao điểm với trục thực ở tần số cao, nội suy từ dữ liệu.",
                               "High-frequency real-axis intercept, interpolated from the data."))
            m[2].metric("R_pol = ∫γ d ln τ (Ω)", f"{main['R_pol']:.4g}")
            if main.get("n_dropped"):
                st.caption(L("Đã bỏ {} điểm có Z'' > 0 của {}.", "Left out {} points with Z'' > 0 of {}.")
                           .format(main["n_dropped"], sel[0].name))
        st.markdown("**" + L("Các đỉnh", "Peaks") + (f" – {sel[0].name}" if not many else "") + "**")
        st.dataframe(peaks, hide_index=True, width="stretch", height=300 if many else "auto",
                     column_config={c: NUMFMT for c in peaks.columns if c != name})
        out = pd.DataFrame({"tau (s)": results[0]["tau"], "f (Hz)": 1 / (2 * np.pi * results[0]["tau"])})
        same = all(len(r["tau"]) == len(out) and np.allclose(r["tau"], results[0]["tau"]) for r in results)
        if not same:  # spectra of different frequency ranges have their own τ grids
            out = pd.DataFrame()
        for d, r in zip(sel, results):
            if not same:
                out = pd.concat([out, pd.DataFrame({f"tau {d.name} (s)": r["tau"]})], axis=1)
            out = pd.concat([out, pd.DataFrame({f"gamma {d.name} (Ohm)": r["gamma"]})], axis=1)
        dl = st.container(horizontal=True)
        with dl:
            common.download_df(out, "drt.csv", "DRT", key="drt_dl", help="Tải đường DRT (CSV)")
            common.download_df(peaks, "drt_peaks.csv", "Đỉnh", key="drt_dl_pk", help="Tải bảng đỉnh DRT (CSV)")
            if many:
                common.download_df(pd.DataFrame(summary), "drt_summary.csv", L("Tóm tắt", "Summary"), key="drt_dl_sum")
    with st.expander(L("Chất lượng tái tạo phổ", "Reconstruction quality"), expanded=False):
        q1, q2 = st.columns(2)
        items = []
        fr = go.Figure()
        for d, r, col in zip(sel, results, cols):
            items.append((d.name, r["freq"], r["z"], "markers", col, None))
            items.append((f"DRT fit – {d.name}" if many else "DRT fit", r["freq"], r["z_fit"], "lines",
                          col if many else RED, None))
            for nm, y, dash, sym in (("Δ Re", r["res_re_pct"], "solid", "circle"),
                                     ("Δ Im", r["res_im_pct"], "dash", "circle-open")):
                kw = dict(line=dict(color=col, dash=dash), marker=dict(color=col, symbol=sym)) if many else {}
                fr.add_trace(go.Scatter(x=r["freq"], y=y, mode="markers+lines",
                                        name=f"{d.name} – {nm}" if many else nm, **kw))
        with q1:
            common.show_fig(_pair_legend(nyquist_fig(items, s), many), "drt_nyquist_fit", key="drt_nyq")
        with q2:
            style_fig(fr, "<i>f</i> (Hz)", "Sai lệch (% |Z|)", s)
            fr.update_xaxes(type="log")
            common.show_fig(fr, "drt_residuals", key="drt_res")


# --------------------------------------------------------------------------------------
def _tab_drt_map():
    s = common.S()
    st.caption(L("Tính DRT cho một chuỗi phổ (theo SOC, chu kỳ, nhiệt độ, điện thế khi sạc rồi xả...) trên cùng "
                 "lưới τ rồi vẽ bản đồ contour: trục x = τ (hoặc f), trục y = thứ tự đo hoặc giá trị nhãn, màu = γ.",
                 "Compute the DRT of a series of spectra (vs SOC, cycle, temperature, voltage during a charge and "
                 "discharge...) on a common τ grid and draw a contour map: x axis = τ (or f), y axis = measurement "
                 "order or label value, colour = γ."))
    sel = common.pick_many("EIS", "Các phổ trong chuỗi", key="drtmap", role="drt", group=True)
    if len(sel) < 2:
        st.info("Cần ít nhất 2 phổ.")
        return
    lam, order, fwhm, ppd, weighting, incL, drop = _drt_controls("drtmap")
    labelled = all(d.label_value is not None for d in sel)
    c = st.columns(6)
    xaxis = c[0].radio("Trục x", ["tau", "f"], horizontal=True, key="drtmap_x",
                       format_func=lambda x: {"tau": "τ", "f": "f"}[x])
    mode = c[1].radio("Kiểu", ["contour", "heatmap"], horizontal=True, key="drtmap_mode")
    normalize = c[2].toggle("Chuẩn hoá mỗi phổ về max = 1", key="drtmap_norm")
    ncont = c[3].slider("Số mức contour", 10, 80, 40, key="drtmap_nc")
    show_pk = c[4].toggle("Đánh dấu đỉnh", value=True, key="drtmap_pk")
    yopts = ["seq", "label"] if labelled else ["seq"]
    ymode = c[5].radio(
        L("Trục y", "y axis"), yopts, index=1 if labelled and not common.is_sweep(sel) else 0,
        key=f"drtmap_y{len(yopts)}",
        format_func=lambda x: {"seq": L("Thứ tự đo", "Measurement order"), "label": L("Giá trị nhãn", "Label value")}[x],
        help=L("Thứ tự đo: các phổ nối tiếp nhau theo thời điểm đo, ví dụ sạc 2.8 → 4.7 V rồi xả về 2.8 V trên "
               "một trục liền mạch; vạch chia ghi giá trị nhãn. Giá trị nhãn: sắp theo giá trị, hợp với chuỗi chỉ "
               "đi một chiều (SOC 0 → 100 %, chu kỳ, nhiệt độ).",
               "Measurement order: the spectra follow one another in the order they were measured, e.g. a charge "
               "2.8 → 4.7 V and then the discharge back to 2.8 V on one continuous axis; the ticks show the label "
               "values. Label value: sorted by value, for a series that runs one way (SOC 0 → 100 %, cycle, "
               "temperature)."))
    vals = [d.label_value for d in sel]
    if ymode == "seq":
        sel = common.in_measurement_order(sel)
        vals = [d.label_value for d in sel]
        ys = [float(i) for i in range(len(sel))]
        dirs, turns = edrt.sweep_turns(vals) if labelled else (np.ones(len(sel), int), [])
    else:
        idx = np.argsort(vals, kind="stable")
        sel = [sel[i] for i in idx]
        vals = [vals[i] for i in idx]
        ys = [float(v) for v in vals]
        dirs, turns = None, []
        if len(set(vals)) < len(vals):
            st.warning(L("Có giá trị nhãn trùng nhau (ví dụ cùng điện thế khi sạc và khi xả). Chọn trục y "
                         "**Thứ tự đo** để xếp các phổ liền mạch.",
                         "Some label values repeat (e.g. the same voltage on charge and on discharge). Choose the "
                         "**Measurement order** y axis to lay the spectra out continuously."))
    mark = False
    if turns:
        mark = st.toggle(L("Ghi sạc / xả", "Mark charge / discharge"), value=True, key="drtmap_branch",
                         help=L("Đoạn nhãn tăng ghi là sạc, đoạn nhãn giảm ghi là xả (đúng với điện áp của "
                                "cell có cathode như Li//NCM). Tắt đi nếu quy ước của bạn khác.",
                                "Where the label rises it is marked charge, where it falls discharge (right for "
                                "the voltage of a cell with a cathode such as Li//NCM). Turn off if your "
                                "convention differs."))

    def branch(i):
        return (L("sạc", "charge") if dirs[i] > 0 else L("xả", "discharge")) if mark else ""

    names = []
    for i, (d, v) in enumerate(zip(sel, vals)):
        base = d.name if v is None else "{:g}".format(v)
        names.append("{} ({})".format(base, branch(i)) if branch(i) else base)
    items = tuple((tuple(d.df["freq"].astype(float)), tuple(d.df["z_re"].astype(float)),
                   tuple(d.df["z_im"].astype(float)), float(v) if v is not None else float(i + 1))
                  for i, (d, v) in enumerate(zip(sel, vals)))
    with st.spinner("Đang tính DRT cho cả chuỗi..."):
        tau, G, tab = _drt_map_cached(items, lam, ppd, fwhm, order, weighting, incL, normalize, drop)
    tab[L("R_s đo (Ω)", "Measured R_s (Ω)")] = [eeis.hf_intercept(*_fz(d)) for d in sel]
    x = tau if xaxis == "tau" else 1 / (2 * np.pi * tau)
    ylab = (sel[0].meta.get("label") or "Nhãn") if labelled else "Thứ tự phổ"
    ztitle = "γ / γ<sub>max</sub>" if normalize else "γ (Ω)"
    fig = contour_figure(x, np.array(ys, float), G, "τ (s)" if xaxis == "tau" else "f (Hz)", ylab,
                         ztitle, s, mode=mode, ncontours=ncont, log_x=True, zmin=0)
    if ymode == "seq":
        _sequence_axis(fig, "y", ys, vals, dirs, turns if mark else [], mark, names)
    if show_pk:
        px_, py_ = [], []
        for y, g in zip(ys, G):
            pk = edrt.find_drt_peaks(tau, g, 0.05)
            for t in pk["τ (s)"]:
                px_.append(np.log10(t if xaxis == "tau" else 1 / (2 * np.pi * t)))
                py_.append(y)
        fig.add_trace(go.Scatter(x=px_, y=py_, mode="markers", name="Đỉnh", showlegend=False,
                                 marker=dict(color="white", size=s["marker_size"], line=dict(color="black",
                                                                                             width=1))))
    if xaxis == "f":
        fig.update_xaxes(autorange="reversed")
    g1, g2 = st.columns([3, 2])
    with g1:
        common.show_fig(fig, "drt_contour", key="drtmap_fig")
    with g2:
        off = st.slider("Độ lệch giữa các đường (waterfall)", 0.0, float(np.nanmax(G)) if np.isfinite(G).any()
                        else 1.0, float(np.nanmax(G) * 0.3) if np.isfinite(G).any() else 0.0, key="drtmap_off")
        fw = go.Figure()
        colw = series_colors(len(sel), s)
        for k, (nm, g) in enumerate(zip(names, G)):
            fw.add_trace(go.Scatter(x=x, y=g + k * off, mode="lines", name=nm,
                                    line=dict(color=colw[k], width=s["line_width"])))
        style_fig(fw, "<i>τ</i> (s)" if xaxis == "tau" else "<i>f</i> (Hz)", ztitle + " (+ offset)", s,
                  legend_title=ylab)
        if off > 0:  # the legend lists the curves top-down, as they are stacked
            fw.update_layout(legend_traceorder="reversed")
        fw.update_xaxes(type="log")
        if xaxis == "f":
            fw.update_xaxes(autorange="reversed")
        common.show_fig(fw, "drt_waterfall", key="drtmap_wf")
    if ymode == "seq":
        tab.insert(0, L("Thứ tự", "Order"), range(1, len(sel) + 1))
        tab.insert(1, L("Bộ dữ liệu", "Dataset"), [d.name for d in sel])
        if mark:
            tab.insert(3, L("Nhánh", "Branch"), [branch(i) for i in range(len(sel))])
    else:
        tab.insert(1, "y", ys)
    fr = go.Figure()
    fr.add_trace(go.Scatter(x=ys, y=tab["R_pol (Ω)"], mode="lines+markers", name="R_pol",
                            line=dict(width=s["line_width"]), marker=dict(size=marker_px(s, 2))))
    fr.add_trace(go.Scatter(x=ys, y=tab["R_inf (Ω)"], mode="lines+markers", name="R∞",
                            line=dict(width=s["line_width"]), marker=dict(size=marker_px(s, 2))))
    style_fig(fr, ylab, "<i>R</i> (Ω)", s, height=350)
    if ymode == "seq":
        _sequence_axis(fr, "x", ys, vals, dirs, turns if mark else [], mark, names)
    h1, h2 = st.columns([3, 2])
    with h1:
        common.show_fig(fr, "drt_Rpol_vs_label", key="drtmap_r")
    with h2:
        st.dataframe(tab, hide_index=True, width="stretch")
        cols = names if ymode == "label" and len(set(names)) == len(names) else \
            ["{}. {}".format(i + 1, nm) for i, nm in enumerate(names)]
        mat = pd.DataFrame(G.T, columns=cols)
        mat.insert(0, "f (Hz)", 1 / (2 * np.pi * tau))
        mat.insert(0, "tau (s)", tau)
        common.download_df(mat, "drt_map.csv", "Ma trận DRT", key="drtmap_dl", help="Tải ma trận DRT (CSV)")


def _sequence_axis(fig, axis, pos, vals, dirs, turns, mark, names=()):
    """Axis of spectra in measurement order: one tick per spectrum labelled with its label value, or its name if it has
    none (thinned out for long series), a dashed line at each turn (e.g. the end of charge) and, with `mark`, the name of each branch."""
    n = len(pos)
    step = max(1, int(np.ceil(n / 24)))
    keep = sorted(set(range(0, n, step)) | set(turns) | {n - 1})
    text = ["{:g}".format(vals[i]) if vals[i] is not None else names[i] if names else str(i + 1) for i in keep]
    upd = fig.update_yaxes if axis == "y" else fig.update_xaxes
    upd(tickmode="array", tickvals=[pos[i] for i in keep], ticktext=text)
    line = dict(color="white" if axis == "y" else "grey", dash="dash", width=1.5)
    for t in turns:
        if axis == "y":
            fig.add_hline(y=pos[t], line=line)
        else:
            fig.add_vline(x=pos[t], line=line)
    if not mark:
        return
    starts = [0] + [t + 1 for t in turns]
    ends = list(turns) + [n - 1]
    for a, b in zip(starts, ends):
        if b < a:
            continue
        txt = L("Sạc", "Charge") if dirs[a] > 0 else L("Xả", "Discharge")
        mid = (pos[a] + pos[b]) / 2
        if axis == "y":
            fig.add_annotation(x=0.01, xref="paper", xanchor="left", y=mid, yref="y", text=txt, showarrow=False,
                               bgcolor="rgba(255,255,255,0.8)", font=dict(color="black"))
        else:
            fig.add_annotation(x=mid, xref="x", y=0.98, yref="paper", yanchor="top", text=txt, showarrow=False,
                               bgcolor="rgba(255,255,255,0.8)", font=dict(color="black"))
