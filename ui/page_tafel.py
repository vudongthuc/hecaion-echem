import hashlib

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st

from echem import lsv as elsv
from echem.plotting import BLUE, RED, line_px, marker_px, series_colors, style_fig
from ui import common, layout

NUMFMT = st.column_config.NumberColumn(format="%.4g")
PREFER = ("tafel", "lili", "bv")
FIT_A, FIT_C = RED, BLUE   # fit colours when a single curve is shown


def render():
    if not layout.tool_intro("tafel"):
        return
    layout.step(2, L("Phân tích", "Analysis"), L("Dữ liệu thuộc loại LSV trong workspace; chọn nhiều đường để so "
                                                 "sánh trên cùng đồ thị.",
                                                 "Datasets of type LSV in the workspace; pick several curves to "
                                                 "compare them on one plot."))
    t1, t2 = st.tabs(["Phân tích Tafel", "Fit Butler–Volmer"])
    with t1:
        _tab_tafel()
    with t2:
        _tab_bv()


def _area(ds):
    return float(ds.meta.get("area_cm2") or 1.0)


def _log_abs(y):
    """log10 |y|, with gaps where y = 0 (a zero reading would otherwise pull the axis down to −30)."""
    y = np.abs(np.asarray(y, float))
    out = np.full(len(y), np.nan)
    np.log10(y, out=out, where=y > 0)
    return out


def _eeq_auto(ds) -> float:
    """Equilibrium (or corrosion) potential: where |i| is smallest."""
    E = ds.df["potential"].to_numpy(float)
    i = ds.df["current"].to_numpy(float)
    return round(float(E[np.argmin(np.abs(i))]), 4)


def _eeq_table(sel, key: str):
    """Editable table of E_eq per curve (starts at the potential of the smallest |i|)."""
    col = L("Bộ dữ liệu", "Dataset")
    base = pd.DataFrame({col: [d.name for d in sel], "E_eq (V)": [_eeq_auto(d) for d in sel]})
    h = hashlib.md5("|".join(d.name for d in sel).encode()).hexdigest()[:8]
    ed = st.data_editor(base, hide_index=True, disabled=[col], width="stretch", key=f"{key}_{h}",
                        column_config={"E_eq (V)": st.column_config.NumberColumn(
                            format="%.4f", help=L("E cân bằng / E_corr; mặc định là điện thế tại |i| nhỏ nhất.",
                                                  "Equilibrium potential / E_corr; starts at the potential of the "
                                                  "smallest |i|."))})
    out = []
    for d, v in zip(sel, ed["E_eq (V)"]):
        out.append(float(v) if pd.notna(v) else _eeq_auto(d))
    return out


def _span_mV(sel, eeqs) -> int:
    """Largest |E − E_eq| over the selected curves, in mV (rounded up to 10 mV)."""
    m = max(float(np.max(np.abs(d.df["potential"].to_numpy(float) - e))) for d, e in zip(sel, eeqs))
    return max(50, int(np.ceil(m * 1000 / 10.0) * 10))


def _tab_tafel():
    s = common.S()
    sel = common.pick_many("LSV", L("Các đường LSV cần phân tích", "LSV curves to analyse"), key="taf",
                           role="tafel", prefer=PREFER)
    if not sel:
        st.info(L("Chọn ít nhất một đường.", "Pick at least one curve."))
        return
    c = st.columns([1, 1, 1.4, 2.6])
    n = c[0].number_input("n", 1.0, 4.0, 1.0, 1.0, key="taf_n")
    T = c[1].number_input("T (K)", value=298.15, key="taf_T")
    xmode = c[2].radio(L("Trục x", "x axis"), ["E", "eta"], horizontal=True, key="taf_x",
                       format_func=lambda x: {"E": "E", "eta": "η = E − E_eq"}[x])
    with c[3]:
        eeqs = _eeq_table(sel, "taf_eeq")
    span = _span_mV(sel, eeqs)
    w = st.columns(2)
    hi = min(150, span)
    lo = min(60, max(hi - 20, 0))
    ra = w[0].slider(L("Vùng Tafel anot, η (mV)", "Anodic Tafel region, η (mV)"), 0, span, (lo, hi), 5,
                     key=f"taf_ra_{span}")
    rc = w[1].slider(L("Vùng Tafel catot, −η (mV)", "Cathodic Tafel region, −η (mV)"), 0, span, (lo, hi), 5,
                     key=f"taf_rc_{span}")
    use_j = all(d.meta.get("area_cm2") for d in sel)
    one = len(sel) == 1
    cols = ["black"] if one else series_colors(len(sel), s)
    fig = go.Figure()
    rows = []
    for k, (d, Eeq) in enumerate(zip(sel, eeqs)):
        E = d.df["potential"].to_numpy(float)
        i = d.df["current"].to_numpy(float)
        A = _area(d) if use_j else 1.0
        shift = Eeq if xmode == "eta" else 0.0
        fig.add_trace(go.Scatter(x=E - shift, y=_log_abs(i / A * 1e3), mode="lines", name=d.name,
                                 legendgroup=d.name, line=dict(color=cols[k], width=s["line_width"])))
        for nm, (a, b), sign, fcol in (("Anot", ra, 1, FIT_A), ("Catot", rc, -1, FIT_C)):
            if b - a < 1:
                continue
            rg = (Eeq + a / 1000, Eeq + b / 1000) if sign > 0 else (Eeq - b / 1000, Eeq - a / 1000)
            r = elsv.tafel_fit(E, i, rg, Eeq, n, T)
            if "error" in r:
                st.warning(f"{d.name} – {nm}: {r['error']}")
                continue
            sl, ic = r["line"]
            xx = np.linspace(min(Eeq, rg[0]), max(Eeq, rg[1]), 50)
            fig.add_trace(go.Scatter(x=xx - shift, y=sl * xx + ic + np.log10(1e3 / A), mode="lines",
                                     name=f"Fit {nm}" if one else f"Fit {nm} – {d.name}", legendgroup=d.name,
                                     showlegend=one, line=dict(color=fcol if one else cols[k], dash="dash",
                                                               width=s["line_width"])))
            row = {"Bộ dữ liệu": d.name, "Nhánh": nm, "E_eq (V)": Eeq,
                   "Độ dốc Tafel (mV/dec)": r["Tafel slope (mV/dec)"], "i₀ (A)": r["i0 (A)"]}
            if use_j:
                row["j₀ (mA/cm²)"] = r["i0 (A)"] / A * 1e3
            row.update({"α": r["α"], "R²": r["R²"]})
            rows.append(row)
        if xmode == "E" and not one:
            fig.add_vline(x=Eeq, line=dict(color=cols[k], dash="dot", width=1))
    # Tafel regions: shared in η, or those of the single curve in E
    if xmode == "eta" or one:
        e0 = 0.0 if xmode == "eta" else eeqs[0]
        for (a, b), sign, fcol in ((ra, 1, FIT_A), (rc, -1, FIT_C)):
            if b - a >= 1:
                x0, x1 = (e0 + a / 1000, e0 + b / 1000) if sign > 0 else (e0 - b / 1000, e0 - a / 1000)
                fig.add_vrect(x0=x0, x1=x1, fillcolor=fcol, opacity=0.07, line_width=0)
        fig.add_vline(x=e0, line=dict(color="grey", dash="dot"))
    xt = "<i>η</i> (V)" if xmode == "eta" else common.potential_title()
    style_fig(fig, xt, "log (|<i>j</i>| / mA cm⁻²)" if use_j else "log (|<i>I</i>| / mA)", s)
    g1, g2 = st.columns([3, 2])
    with g1:
        common.show_fig(fig, "tafel", key="taf_fig")
    with g2:
        tab = pd.DataFrame(rows)
        num = [c for c in tab.columns if c not in ("Bộ dữ liệu", "Nhánh")]
        st.dataframe(tab, hide_index=True, width="stretch", column_config={c: NUMFMT for c in num})
        common.download_df(tab, "tafel.csv", key="taf_dl")
        st.caption("α = 2.303RT/(nF·b). Vùng Tafel nên cách E cân bằng > ~50–60 mV và không bị giới hạn khuếch tán.")
        if not use_j:
            st.caption(L("Một số đường chưa có diện tích điện cực nên trục y là dòng I. Nhập diện tích trong bảng "
                         "workspace ở trang Dữ liệu để có mật độ dòng j và j₀.",
                         "Some curves have no electrode area, so the y axis is the current I. Enter the area in "
                         "the workspace table on the Data page to get the current density j and j₀."))


def _tab_bv():
    s = common.S()
    st.markdown(r"$i = i_0\left[\exp\left(\frac{\alpha_a nF\eta}{RT}\right) - "
                r"\exp\left(-\frac{\alpha_c nF\eta}{RT}\right)\right],\quad \eta = E - E_{eq} - iR_u$")
    sel = common.pick_many("LSV", L("Các đường LSV cần fit", "LSV curves to fit"), key="bv",
                           role="tafel", prefer=PREFER)
    if not sel:
        st.info(L("Chọn ít nhất một đường.", "Pick at least one curve."))
        return
    c = st.columns(4)
    Ru = c[0].number_input("R_u (Ω) – điện trở không bù", value=0.0, min_value=0.0, key="bv_ru")
    fitRu = c[1].toggle("Fit cả R_u", key="bv_fitru")
    sym = c[2].toggle("Ràng buộc αa + αc = 1", value=True, key="bv_sym")
    n = c[3].number_input("n", 1.0, 4.0, 1.0, 1.0, key="bv_n")
    c2 = st.columns([1, 2.2, 2.6])
    T = c2[0].number_input("T (K)", value=298.15, key="bv_T")
    with c2[2]:
        eeqs = _eeq_table(sel, "bv_eeq")
    span = _span_mV(sel, eeqs)
    win = c2[1].slider(L("Khoảng quá thế dùng để fit, η (mV)", "Overpotential range used for the fit, η (mV)"),
                       -span, span, (-span, span), 5, key=f"bv_win_{span}")
    one = len(sel) == 1
    cols = ["black"] if one else series_colors(len(sel), s)
    f_lin, f_log = go.Figure(), go.Figure()
    rows = []
    fz = n * 96485.332 / (8.314462 * T)
    for k, (d, Eeq) in enumerate(zip(sel, eeqs)):
        E = d.df["potential"].to_numpy(float)
        i = d.df["current"].to_numpy(float)
        try:
            r = elsv.butler_volmer_fit(E, i, Eeq, Ru, n, T, sym, (Eeq + win[0] / 1000, Eeq + win[1] / 1000), fitRu)
        except Exception as e:
            st.error(L("{} – Fit lỗi: {}", "{} – Fit error: {}").format(d.name, e))
            continue
        fcol = RED if one else cols[k]
        for fig, y, yf in ((f_lin, i * 1e3, r["i_fit"] * 1e3),
                           (f_log, _log_abs(i), _log_abs(r["i_fit"]))):
            fig.add_trace(go.Scatter(x=E, y=y, mode="markers", name=d.name, legendgroup=d.name,
                                     marker=dict(size=marker_px(s, -2), color=cols[k])))
            fig.add_trace(go.Scatter(x=r["E_fit"], y=yf, mode="lines", name="Fit BV" if one else f"Fit BV – {d.name}",
                                     legendgroup=d.name, showlegend=one,
                                     line=dict(color=fcol, width=line_px(s, 1), dash="solid" if one else "dash")))
        A = _area(d)
        res = {"Bộ dữ liệu": d.name, "E_eq (V)": Eeq, "i₀ (A)": r["i0 (A)"]}
        if d.meta.get("area_cm2"):
            res["j₀ (mA/cm²)"] = r["i0 (A)"] / A * 1e3
        res.update({"αa": r["αa"], "αc": r["αc"]})
        if fitRu:
            res["R_u (Ω)"] = r["R_u (Ω)"]
        res["R_ct = RT/(nF·i₀) (Ω)"] = 1 / (fz * r["i0 (A)"])
        rows.append(res)
    if not rows:
        return
    style_fig(f_lin, common.potential_title(), common.current_title(), s)
    style_fig(f_log, common.potential_title(), "log (|<i>I</i>| / A)", s)
    g1, g2 = st.columns(2)
    with g1:
        common.show_fig(f_lin, "bv", key="bv_fig")
    with g2:
        common.show_fig(f_log, "bv_log", key="bv_fig_log")
    tab = pd.DataFrame(rows)
    st.dataframe(tab, hide_index=True, width="stretch",
                 column_config={c: NUMFMT for c in tab.columns if c != "Bộ dữ liệu"})
    common.download_df(tab, "butler_volmer.csv", key="bv_dl")
    st.caption("Với tế bào đối xứng Li|Li, đường phân cực chậm cho i₀ và α của phản ứng Li⁺/Li tại bề mặt điện cực.")
