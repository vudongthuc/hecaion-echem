"""Battery states: SoC and SoE over time (Coulomb and energy counting), SoH over cycles (capacity, energy, DC resistance)
and HPPC pulse resistance and power. The calculations are in echem/state.py; texts are bilingual through L(vi, en)."""
from typing import List

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st

from echem import gcd as egcd
from echem import state as est
from echem.plotting import BLUE, GREEN, GREY, RED, marker_px, series_colors, style_fig
from ui import common, layout
from ui.page_gcd import _segments_cached, _summary_cached, gcd_settings, segment_cached, time_overlay

NUMFMT = st.column_config.NumberColumn(format="%.4g")
TIME_KINDS = ("GCD", "HPPC")


def render():
    if not layout.tool_intro("state"):
        return
    layout.step(2, L("Phân tích", "Analysis"), L("Mỗi tab là một phép tính trạng thái, với thông số riêng",
                                                 "Each tab computes one state, with its own settings"))
    t1, t2, t3 = st.tabs([L("SoC & SoE theo thời gian", "SoC & SoE over time"), L("SoH theo chu kỳ", "SoH over cycles"),
                          L("HPPC: điện trở & công suất", "HPPC: resistance & power")])
    with t1:
        _tab_soc()
    with t2:
        _tab_soh()
    with t3:
        _tab_hppc()


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------
def _pick(kinds, key, role, label=None) -> List:
    """Multiselect over datasets of several kinds that hold time and current (capacity-only files are left out)."""
    d = common.all_datasets()
    opts = common.sort_by_label([n for n, ds in d.items() if ds.kind in kinds and not ds.meta.get("capacity_only")
                                 and {"time", "current", "voltage"} <= set(ds.df.columns)])
    if not opts:
        return []
    wkey = f"pickN_state_{key}"
    common.follow_selection(wkey, opts, common.default_selection(opts, role))
    names = st.multiselect(label or L("Chọn các bộ dữ liệu", "Select datasets"), opts, key=wkey)
    return [d[n] for n in names]


def _signed(ds, pos_is_charge: bool) -> np.ndarray:
    """Current with charge > 0."""
    return ds.df["current"].to_numpy(float) * (1.0 if pos_is_charge else -1.0)


def _edit_table(base: pd.DataFrame, key: str, fixed: List[str]) -> pd.DataFrame:
    sig = hash(tuple(map(tuple, base.round(6).astype(str).to_numpy().tolist())))
    return st.data_editor(base, hide_index=True, disabled=fixed, width="stretch", key=f"{key}_{sig}",
                          column_config={c: st.column_config.NumberColumn(format="%.4g") for c in base.columns
                                         if c not in fixed})


def _measured_reference(ds, pos_is_charge: bool):
    """Discharge capacity (mAh), energy (mWh) and curve of the first complete cycle of a dataset, or of its largest
    discharge step: (Q, E, segmented data, reference curve for the SoE or None). Q and E are None without a discharge.
    An HPPC test has no complete discharge: no curve (its OCV points are used instead)."""
    d = segment_cached(ds.df, pos_is_charge, False, "cycle" in ds.df, 0.005)
    seg = _segments_cached(d, None)
    dis = seg[seg["state"] == -1]
    if dis.empty:
        return None, None, d, None
    sm = _summary_cached(seg, None, None, 1, d)
    if len(sm) and sm["Q xả (mAh)"].iloc[0] > 0 and sm["Q sạc (mAh)"].iloc[0] > 0:
        q, v = egcd.get_curve(d, int(sm["Chu kỳ"].iloc[0]), -1)
        curve = est.ocv_reference(q, v) if ds.kind == "GCD" and q is not None and len(q) > 5 else None
        return float(sm["Q xả (mAh)"].iloc[0]), float(sm["E xả (mWh)"].iloc[0]), d, curve
    k = dis["Q (mAh)"].idxmax()
    g = d[d["seg"] == dis.loc[k, "seg"]]
    curve = est.ocv_reference(g["q_mAh"], g["voltage"]) if ds.kind == "GCD" and len(g) > 5 else None
    return float(dis.loc[k, "Q (mAh)"]), float(dis.loc[k, "E (mWh)"]), d, curve


def _hppc_curve(ds, pos_is_charge, q_ref, soc0):
    """OCV points of an HPPC test as a reference curve for the SoE, or None."""
    h = est.hppc_analysis(ds.df["time"], _signed(ds, pos_is_charge), ds.df["voltage"], q_ref, soc0)
    pts = h[h["OCV point"]] if len(h) else h
    return est.ocv_points(pts["SoC (%)"], pts["V0 (V)"]) if len(pts) >= 2 else None


# --------------------------------------------------------------------------------------
# SoC and SoE
# --------------------------------------------------------------------------------------
def _ocv_source(pos_is_charge: bool):
    """OCV reference chosen by the user: the discharge of a GCD cycle (pseudo-OCV) or the rest points of an HPPC test."""
    d = common.all_datasets()
    gcds = [n for n, ds in d.items() if ds.kind == "GCD" and not ds.meta.get("capacity_only")]
    hppc = [n for n, ds in d.items() if ds.kind == "HPPC"]
    opts = [("GCD", n) for n in gcds] + [("HPPC", n) for n in hppc]
    if not opts:
        st.info(L("Cần một bộ dữ liệu GCD (đường xả chậm) hoặc HPPC (các điểm nghỉ) làm đường OCV tham chiếu.",
                  "An OCV reference needs a GCD dataset (a slow discharge) or an HPPC dataset (its rest points)."))
        return None
    c = st.columns(3)
    pick = c[0].selectbox(L("Đường OCV tham chiếu", "OCV reference"), opts, key="soc_ocv_src",
                          format_func=lambda o: f"{o[1]} ({L('xả chậm', 'slow discharge') if o[0] == 'GCD' else 'HPPC'})")
    ds = d[pick[1]]
    if pick[0] == "GCD":
        dd = segment_cached(ds.df, pos_is_charge, False, "cycle" in ds.df, 0.005)
        cycles = sorted(int(x) for x in dd.loc[dd["state"] == -1, "cycle_auto"].unique())
        if not cycles:
            st.warning(L("Bộ dữ liệu này không có bước xả.", "This dataset has no discharge step."))
            return None
        cy = c[1].selectbox(L("Chu kỳ", "Cycle"), cycles, key=f"soc_ocv_cy_{pick[1]}")
        q, v = egcd.get_curve(dd, cy, -1)
        ref = est.ocv_reference(q, v)
        c[2].caption(L("Pseudo-OCV: điện áp của lần xả chậm theo SoC (xả càng chậm càng gần OCV).",
                       "Pseudo-OCV: the voltage of a slow discharge versus SoC (the slower, the closer to the OCV)."))
    else:
        qn = float(ds.meta.get("q_nom_mAh") or 0.0)
        qn = c[1].number_input(L("Q tham chiếu của HPPC (mAh)", "Reference Q of the HPPC test (mAh)"),
                               value=qn if qn > 0 else 1000.0, min_value=1e-9, format="%.4g", key=f"soc_ocv_q_{pick[1]}")
        h = est.hppc_analysis(ds.df["time"], _signed(ds, pos_is_charge), ds.df["voltage"], qn, 100.0)
        pts = h[h["OCV point"]] if len(h) else h
        if len(pts) < 2:
            st.warning(L("Không đủ điểm nghỉ dài trong HPPC để dựng đường OCV.",
                         "Not enough long rests in the HPPC test to build an OCV curve."))
            return None
        ref = est.ocv_points(pts["SoC (%)"], pts["V0 (V)"])
    return ref


def _tab_soc():
    s = common.S()
    sel = _pick(TIME_KINDS, "soc", "state")
    if not sel:
        st.info(L("Cần dữ liệu có thời gian, dòng và điện áp (GCD hoặc HPPC).",
                  "This needs data with time, current and voltage (GCD or HPPC)."))
        return
    st.latex(r"\mathrm{SoC}(t)=\mathrm{SoC}(t_0)+\frac{100}{Q_\mathrm{ref}}\int_{t_0}^{t}I\,\mathrm{d}\tau"
             r"\qquad \mathrm{SoE}(t)=\mathrm{SoE}(t_0)+\frac{100}{E_\mathrm{ref}}\int_{t_0}^{t}V I\,\mathrm{d}\tau")
    c = st.columns(4)
    pos = c[0].selectbox(L("Dòng dương là", "Positive current is"), ["ch", "dis"], key="soc_pos",
                         format_func=lambda x: L("Sạc", "Charge") if x == "ch" else L("Xả", "Discharge")) == "ch"
    init = c[1].radio(L("Trạng thái ban đầu", "Initial state"), ["auto", "ocv"], key="soc_init",
                      format_func=lambda x: {"auto": L("Theo bước đầu (sạc → 0 %, xả → 100 %)",
                                                       "From the first step (charge → 0 %, discharge → 100 %)"),
                                             "ocv": L("Tra từ đường OCV (điện áp nghỉ ở điểm đầu)",
                                                      "From an OCV curve (rest voltage at the first point)")}[x])
    soe_mode = c[2].radio(L("Cách tính SoE", "SoE from"), ["ref", "count"], key="soc_soe_mode",
                          format_func=lambda x: {"ref": L("SoC trên đường xả tham chiếu", "SoC on a reference discharge"),
                                                 "count": L("Đếm năng lượng (Ha et al.)", "Energy counting (Ha et al.)")}[x],
                          help=L("Đếm năng lượng ở hai cực tính cả năng lượng mất khi sạc, nên SoE trôi lên sau mỗi chu "
                                 "kỳ sạc–xả; hợp với phép thử chỉ có xả. Cách đầu đọc SoE từ SoC trên đường xả chậm "
                                 "(hoặc các điểm OCV của HPPC), không bị trôi.",
                                 "Counting the energy at the terminals includes the energy lost on charge, so the SoE "
                                 "drifts up after every charge–discharge cycle; it suits discharge-only tests. The first "
                                 "option reads the SoE from the SoC on a slow discharge (or the OCV points of an HPPC "
                                 "test) and does not drift."))
    c[3].caption(L("Q_ref, E_ref, SoC₀ và SoE₀ sửa được trong bảng dưới. Mặc định: giá trị danh định của file "
                   "(nếu có), nếu không thì dung lượng và năng lượng xả của chu kỳ đầu.",
                   "Q_ref, E_ref, SoC₀ and SoE₀ can be edited in the table below. Defaults: the nominal value of the "
                   "file (if any), otherwise the discharge capacity and energy of the first cycle."))
    ref = _ocv_source(pos) if init == "ocv" else None
    cn, cq, ce, cs0, ce0 = (L("Bộ dữ liệu", "Dataset"), "Q_ref (mAh)", "E_ref (mWh)", "SoC₀ (%)", "SoE₀ (%)")
    rows, notes, curves = [], [], {}
    for ds in sel:
        qm, em, d, curves[ds.name] = _measured_reference(ds, pos)
        qn = float(ds.meta.get("q_nom_mAh") or 0.0)
        q_ref = qn if qn > 0 else (qm or 1.0)
        v_dis = ds.df["voltage"].to_numpy(float)[_signed(ds, pos) < 0]
        e_ref = em if (qn <= 0 and em) else q_ref * (float(np.mean(v_dis)) if len(v_dis) else float(ds.df["voltage"].mean()))
        soc0 = est.initial_state_from_steps(d["state"].to_numpy())
        soe0 = soc0
        if ref is not None:
            v0 = float(ds.df["voltage"].iloc[0])
            soc0, soe0, inside = est.state_from_ocv(v0, ref)
            if abs(float(ds.df["current"].iloc[0])) > 0.02 * np.nanmax(np.abs(ds.df["current"].to_numpy(float))):
                notes.append(L("**{}**: điểm đầu không ở trạng thái nghỉ; điện áp có sụt áp IR nên SoC₀ tra "
                               "từ OCV bị lệch.",
                               "**{}**: the first point is not at rest; its voltage includes the IR drop, so "
                               "the SoC₀ from the OCV is biased.").format(ds.name))
            if not inside:
                notes.append(L("**{}**: điện áp đầu {:.4f} V nằm ngoài đường OCV tham chiếu; SoC₀ lấy ở "
                               "đầu mút gần nhất.",
                               "**{}**: the first voltage {:.4f} V lies outside the OCV reference; SoC₀ is "
                               "taken at its nearest end.").format(ds.name, v0))
        rows.append({cn: ds.name, cq: q_ref, ce: e_ref, cs0: soc0, ce0: soe0})
    base = pd.DataFrame(rows)
    if soe_mode == "ref":  # E_ref and SoE₀ are not used: the SoE follows from the SoC
        base = base.drop(columns=[ce, ce0])
    tab = _edit_table(base, "soc_tab", [cn])
    for n in notes:
        st.warning(n)
    runs = []
    for ds, (_, r) in zip(sel, tab.iterrows()):
        q_ref = float(r[cq] or 0)
        if q_ref <= 0:
            st.warning(L("**{}**: Q_ref phải dương.", "**{}**: Q_ref must be positive.").format(ds.name))
            continue
        if soe_mode == "count":
            out = est.soc_soe(ds.df["time"], _signed(ds, pos), ds.df["voltage"], q_ref, float(r[ce] or 0),
                              float(r[cs0]), float(r[ce0]))
        else:
            out = est.soc_soe(ds.df["time"], _signed(ds, pos), ds.df["voltage"], q_ref, None, float(r[cs0]))
            curve = curves.get(ds.name) or (_hppc_curve(ds, pos, q_ref, float(r[cs0])) if ds.kind == "HPPC" else None)
            if curve is None:
                st.caption(L("**{}**: không có đường xả tham chiếu → không tính SoE (chọn cách đếm năng lượng).",
                             "**{}**: no reference discharge → no SoE (choose energy counting).").format(ds.name))
            else:
                out["SoE (%)"] = est.soe_from_soc(out["SoC (%)"], curve)
        runs.append((ds, out))
    if not runs:
        return
    many = len(runs) > 1
    cols = series_colors(len(runs), s)
    f1, f2 = go.Figure(), go.Figure()
    summary = []
    for (ds, out), col in zip(runs, cols):
        idx = common.downsample(len(out), max(20000 // len(runs), 3000))
        th = out["time"].to_numpy()[idx] / 3600
        f1.add_trace(go.Scatter(x=th, y=out["SoC (%)"].to_numpy()[idx], mode="lines", line=dict(color=col if many else BLUE,
                     width=s["line_width"]), name=f"{ds.name} – SoC" if many else "SoC", legendgroup=ds.name))
        if "SoE (%)" in out:
            f1.add_trace(go.Scatter(x=th, y=out["SoE (%)"].to_numpy()[idx], mode="lines",
                                    line=dict(color=col if many else RED, width=s["line_width"], dash="dash"),
                                    name=f"{ds.name} – SoE" if many else "SoE", legendgroup=ds.name))
        f2.add_trace(go.Scatter(x=out["SoC (%)"].to_numpy()[idx], y=out["voltage"].to_numpy()[idx], mode="lines",
                                line=dict(color=col if many else BLUE, width=1.2), name=ds.name))
        soc = out["SoC (%)"]
        q = out["Q (mAh)"].to_numpy()
        dq = np.diff(q)
        summary.append({cn: ds.name, L("SoC cuối (%)", "Final SoC (%)"): soc.iloc[-1],
                        "SoC min (%)": soc.min(), "SoC max (%)": soc.max(),
                        L("SoE cuối (%)", "Final SoE (%)"): out["SoE (%)"].iloc[-1] if "SoE (%)" in out else np.nan,
                        L("Điện tích vào (mAh)", "Charge in (mAh)"): dq[dq > 0].sum(),
                        L("Điện tích ra (mAh)", "Charge out (mAh)"): -dq[dq < 0].sum()})
        if soc.max() > 101 or soc.min() < -1:
            st.warning(L("**{}**: SoC ra ngoài 0–100 % ({:.1f} đến {:.1f} %). Q_ref nhỏ hơn "
                         "dung lượng thực trao đổi, hoặc SoC₀ chưa đúng; SoC chỉ có nghĩa cùng với Q_ref đã dùng.",
                         "**{}**: the SoC leaves 0–100 % ({:.1f} to {:.1f} %). Q_ref is "
                         "smaller than the capacity actually exchanged, or SoC₀ is wrong; a SoC only has a meaning "
                         "together with the Q_ref used.").format(ds.name, soc.min(), soc.max()))
    for f in (f1,):
        f.add_hline(y=0, line=dict(color=GREY, width=0.8, dash="dot"))
        f.add_hline(y=100, line=dict(color=GREY, width=0.8, dash="dot"))
    style_fig(f1, common.time_title(), L("Trạng thái (%)", "State (%)"), s)
    style_fig(f2, "SoC (%)", common.voltage_title(), s)
    g1, g2 = st.columns(2) if not many else (st.container(), st.container())
    with g1:
        common.show_fig(f1, "soc_soe_time", key="soc_fig")
    with g2:
        common.show_fig(f2, "voltage_vs_soc", key="soc_v")
    sm = pd.DataFrame(summary)
    st.dataframe(sm, hide_index=True, width="stretch", column_config={c: NUMFMT for c in sm.columns if c != cn})
    exp = pd.concat([out.assign(**{cn: ds.name}) for ds, out in runs], ignore_index=True)
    common.download_df(exp[[cn] + [c for c in exp.columns if c != cn]], "soc_soe.csv", key="soc_dl")
    if ref is not None:
        with st.expander(L("Đường OCV tham chiếu", "OCV reference"), icon=":material/show_chart:"):
            fo = go.Figure(go.Scatter(x=ref["soc"], y=ref["v"], mode="lines+markers" if len(ref["v"]) < 60 else "lines",
                                      name="OCV", line=dict(color=GREEN, width=s["line_width"])))
            style_fig(fo, "SoC (%)", common.voltage_title(), s, height=320)
            common.show_fig(fo, "ocv_reference", key="soc_ocv_fig")


# --------------------------------------------------------------------------------------
# SoH
# --------------------------------------------------------------------------------------
def _norm_factor(cell) -> float:
    if cell.norm == "mass" and cell.mass:
        return cell.mass * 1e-3
    if cell.norm == "area" and cell.area:
        return cell.area
    return 1.0


def _tab_soh():
    s = common.S()
    cells, unit = gcd_settings("soh", role="soh")
    cells = [c for c in cells if c.cycles]
    if not cells:
        st.info(L("Cần dữ liệu GCD có ít nhất một chu kỳ.", "This needs GCD data with at least one cycle."))
        return
    st.latex(r"\mathrm{SoH}_Q=\frac{Q_{\mathrm{dis},n}}{Q_\mathrm{ref}}\qquad"
             r"\mathrm{SoH}_E=\frac{E_{\mathrm{dis},n}}{E_\mathrm{ref}}\qquad"
             r"\mathrm{SoH}_R=\frac{R_\mathrm{EOL}-R_n}{R_\mathrm{EOL}-R_\mathrm{ref}}")
    c = st.columns(4)
    branch = c[0].radio(L("Dung lượng dùng", "Capacity used"), ["dis", "ch"], key="soh_branch",
                        format_func=lambda x: L("Xả", "Discharge") if x == "dis" else L("Sạc", "Charge"),
                        help=L("Cathode và pin hoàn chỉnh: dung lượng xả. Nửa pin anode (xả = lithi hoá): có thể chọn sạc.",
                               "Cathodes and full cells: the discharge capacity. Anode half-cells (discharge = "
                               "lithiation): the charge capacity may be chosen."))
    mode = c[1].radio(L("Tham chiếu", "Reference"), ["first", "cycle", "nominal"], key="soh_ref",
                      format_func=lambda x: {"first": L("Chu kỳ đầu", "First cycle"),
                                             "cycle": L("Chu kỳ chọn", "Chosen cycle"),
                                             "nominal": L("Giá trị danh định", "Nominal value")}[x])
    ref_cy, q_nom, v_nom = 1, 0.0, 3.7
    if mode == "cycle":
        ref_cy = int(c[2].number_input(L("Chu kỳ tham chiếu", "Reference cycle"), 1, 100000, 2, key="soh_refcy"))
    elif mode == "nominal":
        q_nom = c[2].number_input(L("Q danh định ({})", "Nominal Q ({})").format(unit), value=0.0, min_value=0.0,
                                  format="%.4g", key="soh_qnom")
        v_nom = c[2].number_input(L("Điện áp danh định (V)", "Nominal voltage (V)"), value=3.7, min_value=0.0,
                                  format="%.3g", key="soh_vnom", help=L("E_ref = Q danh định × V danh định.",
                                                                        "E_ref = nominal Q × nominal voltage."))
    thr = c[3].number_input(L("Ngưỡng hết tuổi thọ, EOL (% SoH)", "End-of-life threshold, EOL (% SoH)"),
                            value=80.0, min_value=1.0, max_value=99.0, step=5.0, key="soh_thr",
                            help=L("80 % là tiêu chí truyền thống; xe điện ngày nay thường dùng 70 %.",
                                   "80 % is the traditional criterion; 70 % is now common for electric vehicles."))
    with st.expander(L("Tuỳ chọn nâng cao", "Advanced options")):
        a = st.columns(2)
        fac = a[0].number_input(L("R_EOL = hệ số × R_ref", "R_EOL = factor × R_ref"), value=2.0, min_value=1.01,
                                step=0.1, key="soh_rfac")
        nfit = int(a[1].number_input(L("Số chu kỳ cuối để ngoại suy EOL", "Last cycles used to extrapolate the EOL"),
                                     3, 1000, 20, key="soh_nfit"))
    eol_col = L("Chu kỳ đạt {:g} %", "Cycle at {:g} %").format(thr)
    qc, ec = ("Q xả (mAh)", "E xả (mWh)") if branch == "dis" else ("Q sạc (mAh)", "E sạc (mWh)")
    res, rows = [], []
    for cell in cells:
        sm = _summary_cached(cell.seg_tab, cell.mass, cell.area, 1, cell.d)
        if sm.empty or qc not in sm:
            continue
        sm = sm[sm[qc] > 0]
        if sm.empty:
            continue
        f = _norm_factor(cell)
        cyc = sm["Chu kỳ"].to_numpy(int)
        q, e = sm[qc].to_numpy(float) / f, sm[ec].to_numpy(float) / f
        r = None
        if not cell.cap_only and "IR drop (mV)" in sm and branch == "dis":
            i_dis = sm["I xả (mA)"].abs().to_numpy(float)
            r = np.where(i_dis > 0, sm["IR drop (mV)"].to_numpy(float) / i_dis, np.nan)
        if mode == "nominal":
            q_ref = q_nom if q_nom > 0 else None
            e_ref = q_nom * v_nom if q_nom > 0 and v_nom > 0 else None
        elif mode == "cycle" and ref_cy in cyc:
            k = int(np.flatnonzero(cyc == ref_cy)[0])
            q_ref, e_ref = q[k], e[k]
        else:
            q_ref = e_ref = None
        k0 = int(np.flatnonzero(cyc == ref_cy)[0]) if mode == "cycle" and ref_cy in cyc else 0
        r_ref = r[k0] if r is not None and np.isfinite(r[k0]) else None
        t = est.soh_table(cyc, q, e, r, q_ref, e_ref, r_ref, fac)
        res.append((cell, t))
        eol, reached = est.eol_cycle(t["cycle"], t["SoH_Q (%)"], thr, nfit)
        rows.append({L("Bộ dữ liệu", "Dataset"): cell.name, L("Số chu kỳ", "Cycles"): len(t),
                     f"Q_ref ({unit})": q_ref if q_ref else q[0],
                     L("SoH_Q cuối (%)", "Last SoH_Q (%)"): t["SoH_Q (%)"].iloc[-1],
                     L("SoH_E cuối (%)", "Last SoH_E (%)"): t["SoH_E (%)"].iloc[-1],
                     eol_col: eol,
                     L("Cách xác định", "How"): (L("đã đạt (nội suy)", "reached (interpolated)") if reached else
                                                 L("ngoại suy tuyến tính", "linear extrapolation") if eol else
                                                 L("chưa giảm", "no decline")),
                     L("R tăng (%)", "R increase (%)"): t["R increase (%)"].iloc[-1] if "R increase (%)" in t else np.nan})
    if not res:
        st.info(L("Không có chu kỳ nào có dung lượng ở nhánh đã chọn.", "No cycle has a capacity on the chosen branch."))
        return
    if mode == "nominal" and q_nom <= 0:
        st.caption(L("Chưa nhập Q danh định → tham chiếu là chu kỳ đầu.",
                     "No nominal Q entered → the first cycle is the reference."))
    many = len(res) > 1
    cols = series_colors(len(res), s)
    long = max(len(t) for _, t in res) > 120
    mpx = marker_px(s, -2 if long else 0)
    f1 = go.Figure()
    for (cell, t), col in zip(res, cols):
        f1.add_trace(go.Scatter(x=t["cycle"], y=t["SoH_Q (%)"], mode="markers",
                                marker=dict(color=col if many else BLUE, size=mpx),
                                name=f"{cell.name} – SoH_Q" if many else "SoH_Q", legendgroup=cell.name))
        f1.add_trace(go.Scatter(x=t["cycle"], y=t["SoH_E (%)"], mode="markers",
                                marker=dict(color=col if many else RED, size=mpx, symbol="circle-open"),
                                name=f"{cell.name} – SoH_E" if many else "SoH_E", legendgroup=cell.name))
    f1.add_hline(y=thr, line=dict(color=GREY, width=1, dash="dash"))
    for row, col in zip(rows, cols):
        eol = row[eol_col]
        if eol is not None and np.isfinite(eol):
            f1.add_vline(x=eol, line=dict(color=col if many else GREY, width=1, dash="dot"))
    style_fig(f1, L("Số chu kỳ", "Cycle number"), "SoH (%)", s)
    with_r = [(cell, t) for cell, t in res if "R (Ω)" in t and t["R (Ω)"].notna().any()]
    g1, g2 = st.columns(2) if with_r and not many else (st.container(), st.container())
    with g1:
        common.show_fig(f1, "soh_capacity_energy", key="soh_fig")
    if with_r:
        f2 = go.Figure()
        for k, (cell, t) in enumerate(with_r):
            col = cols[[c for c, _ in res].index(cell)]
            f2.add_trace(go.Scatter(x=t["cycle"], y=t["R (Ω)"], mode="markers",
                                    marker=dict(color=col if many else GREEN, size=mpx),
                                    name=f"{cell.name} – R_DC" if many else "R_DC"))
        style_fig(f2, L("Số chu kỳ", "Cycle number"), L("Điện trở DC, R_DC (Ω)", "DC resistance, R_DC (Ω)"), s)
        with g2:
            common.show_fig(f2, "soh_resistance", key="soh_r")
        st.caption(L("R_DC = bước nhảy điện áp khi bắt đầu xả / dòng xả. Độ chính xác phụ thuộc tần số ghi điểm: "
                     "điểm đầu càng muộn thì R_DC càng gồm thêm phần truyền điện tích.",
                     "R_DC = voltage jump at the start of the discharge / discharge current. Its accuracy depends on "
                     "the sampling: the later the first point, the more charge transfer it includes."))
    smt = pd.DataFrame(rows)
    st.dataframe(smt, hide_index=True, width="stretch", column_config={
        c: NUMFMT for c in smt.columns if c not in (L("Bộ dữ liệu", "Dataset"), L("Cách xác định", "How"))})
    if any(not r[L("Cách xác định", "How")] == L("đã đạt (nội suy)", "reached (interpolated)") for r in rows):
        st.caption(L("Ngoại suy tuyến tính chỉ là ước lượng: suy giảm thường tăng tốc về cuối đời pin.",
                     "A linear extrapolation is only an estimate: fading often accelerates towards the end of life."))
    names = {"cycle": L("Chu kỳ", "Cycle"), "Q": f"Q ({unit})", "E": f"E ({unit.replace('mAh', 'mWh')})"}
    tab = pd.concat([t.rename(columns=names).assign(**{L("Bộ dữ liệu", "Dataset"): cell.name}) for cell, t in res],
                    ignore_index=True)
    first = L("Bộ dữ liệu", "Dataset")
    tab = tab[[first] + [c for c in tab.columns if c != first]]
    with st.expander(L("Bảng theo chu kỳ", "Table per cycle"), icon=":material/table:"):
        st.dataframe(tab, hide_index=True, width="stretch", height=320,
                     column_config={c: NUMFMT for c in tab.columns if c != first})
    common.download_df(tab, "soh.csv", key="soh_dl")


# --------------------------------------------------------------------------------------
# HPPC
# --------------------------------------------------------------------------------------
def _tab_hppc():
    s = common.S()
    sel = _pick(("HPPC",), "hppc", "hppc")
    if not sel:
        st.info(L("Chưa có dữ liệu HPPC. Nhập file với loại phép đo **Xung dòng HPPC**, hoặc nạp dữ liệu mẫu.",
                  "No HPPC data yet. Import a file as **HPPC current pulses**, or load the example data."))
        return
    st.latex(r"R_0=\frac{|V_1-V_0|}{|I_1-I_0|}\qquad P_\mathrm{dis}=\frac{V_\mathrm{min}(V_0-V_\mathrm{min})}{R_0}"
             r"\qquad P_\mathrm{ch}=\frac{V_\mathrm{max}(V_\mathrm{max}-V_0)}{R_0}")
    c = st.columns(4)
    pos = c[0].selectbox(L("Dòng dương là", "Positive current is"), ["ch", "dis"], key="hppc_pos",
                         format_func=lambda x: L("Sạc", "Charge") if x == "ch" else L("Xả", "Discharge")) == "ch"
    max_p = c[1].number_input(L("Xung dài tối đa (s)", "Longest pulse (s)"), value=60.0, min_value=0.5, key="hppc_maxp",
                              help=L("Bước dòng dài hơn được coi là bước chỉnh SoC, không phải xung.",
                                     "Longer current steps are taken as SoC adjustments, not pulses."))
    t_r = c[2].number_input(L("R sau thời gian (s)", "R after (s)"), value=10.0, min_value=0.0, key="hppc_tr",
                            help=L("Điện trở xung sau t giây (DCIR 10 s là phổ biến), gồm cả phần truyền điện tích.",
                                   "Pulse resistance after t seconds (the 10 s DCIR is common); it includes charge "
                                   "transfer."))
    min_rest = c[3].number_input(L("Nghỉ tối thiểu cho điểm OCV (s)", "Minimum rest for an OCV point (s)"),
                                 value=600.0, min_value=0.0, key="hppc_rest")
    cn, cq, cs0, cvl, cvh = L("Bộ dữ liệu", "Dataset"), "Q_ref (mAh)", "SoC₀ (%)", "V_min (V)", "V_max (V)"
    rows = []
    for ds in sel:
        qn = float(ds.meta.get("q_nom_mAh") or 0.0)
        if qn <= 0:
            i = _signed(ds, pos)
            q, _ = est.throughput(ds.df["time"], np.minimum(i, 0), ds.df["voltage"])
            qn = float(-q[-1]) or 1.0
        v = ds.df["voltage"].to_numpy(float)
        rows.append({cn: ds.name, cq: qn, cs0: 100.0, cvl: float(ds.meta.get("v_min") or np.floor(np.nanmin(v) * 10) / 10),
                     cvh: float(ds.meta.get("v_max") or np.ceil(np.nanmax(v) * 10) / 10)})
    st.caption(L("Q_ref là dung lượng danh định (mặc định: giá trị nhập cùng file, nếu không có thì tổng điện tích "
                 "xả trong phép đo); V_min, V_max là giới hạn điện áp của pin, dùng để tính công suất.",
                 "Q_ref is the nominal capacity (default: the value given with the file, otherwise the total charge "
                 "discharged in the test); V_min and V_max are the voltage limits of the cell, used for the power."))
    tab = _edit_table(pd.DataFrame(rows), "hppc_tab", [cn])
    runs = []
    for ds, (_, r) in zip(sel, tab.iterrows()):
        h = est.hppc_analysis(ds.df["time"], _signed(ds, pos), ds.df["voltage"], float(r[cq] or 1.0), float(r[cs0]),
                              max_p, t_r, float(r[cvl]), float(r[cvh]), min_rest)
        if h.empty:
            st.warning(L("**{}**: không tìm thấy xung nào ngắn hơn {:g} s.",
                         "**{}**: no pulse shorter than {:g} s was found.").format(ds.name, max_p))
            continue
        runs.append((ds, h))
        coarse = h["Δt at step (s)"] > 0.5
        if coarse.any():
            st.warning(L("**{}**: {} xung có điểm đầu cách bước dòng > 0,5 s; R₀ khi đó gồm "
                         "thêm phần truyền điện tích (nên ghi điểm ≤ 0,1 s).",
                         "**{}**: {} pulses have their first point more than 0.5 s after "
                         "the current step; R₀ then includes part of the charge transfer (sample at ≤ 0.1 s).")
                       .format(ds.name, int(coarse.sum())))
    if not runs:
        return
    st.caption("  \n".join(
        (f"**{ds.name}**: " if len(runs) > 1 else "")
        + L("{} xung xả, {} xung sạc, {} điểm OCV.", "{} discharge pulses, {} charge pulses, {} OCV points.").format(
            int((h["sign"] < 0).sum()), int((h["sign"] > 0).sum()), int(h["OCV point"].sum())) for ds, h in runs))
    many = len(runs) > 1
    cols = series_colors(len(runs), s)
    common.show_fig(time_overlay([(ds.name, ds.df) for ds, _ in runs], s, common.voltage_title()), "hppc_overview",
                    key="hppc_ov")
    figs = {k: go.Figure() for k in ("r0", "rt", "p", "ocv")}
    for (ds, h), col in zip(runs, cols):
        for sg, lab, sym in ((-1, L("xả", "discharge"), "circle"), (1, L("sạc", "charge"), "triangle-up")):
            g = h[h["sign"] == sg]
            if g.empty:
                continue
            color = col if many else (BLUE if sg < 0 else RED)
            nm = f"{ds.name} – {lab}" if many else lab.capitalize()
            mk = dict(color=color, symbol=sym, size=marker_px(s, 1))
            for k, ycol in (("r0", "R0 (Ω)"), ("rt", "R_t (Ω)"), ("p", "P (W)")):
                figs[k].add_trace(go.Scatter(x=g["SoC (%)"], y=g[ycol], mode="lines+markers", name=nm, marker=mk,
                                             line=dict(color=color, width=s["line_width"],
                                                       dash="dash" if sg > 0 else "solid")))
        o = h[h["OCV point"]]
        if len(o):
            figs["ocv"].add_trace(go.Scatter(x=o["SoC (%)"], y=o["V0 (V)"], mode="lines+markers", name=ds.name,
                                             marker=dict(color=col if many else GREEN, size=marker_px(s, 1)),
                                             line=dict(color=col if many else GREEN, width=s["line_width"])))
    style_fig(figs["r0"], "SoC (%)", L("R₀ (Ω)", "R₀ (Ω)"), s)
    style_fig(figs["rt"], "SoC (%)", L("R sau {:g} s (Ω)", "R after {:g} s (Ω)").format(t_r), s)
    style_fig(figs["p"], "SoC (%)", L("Công suất khả dụng (W)", "Available power (W)"), s)
    style_fig(figs["ocv"], "SoC (%)", "OCV (V)", s)
    g = st.columns(2) if not many else [st.container() for _ in range(4)]
    for k, (key, name) in enumerate((("r0", "hppc_r0"), ("rt", "hppc_rt"), ("p", "hppc_power"), ("ocv", "hppc_ocv"))):
        if key == "ocv" and not figs["ocv"].data:
            continue
        with g[k % len(g)]:
            common.show_fig(figs[key], name, key=f"{name}_fig")
    names = {"pulse": L("Xung", "Pulse"), "duration (s)": L("Thời lượng (s)", "Duration (s)"),
             "rest before (s)": L("Nghỉ trước (s)", "Rest before (s)"), "Δt at step (s)": L("Δt tại bước (s)", "Δt at step (s)"),
             "OCV point": L("Điểm OCV", "OCV point"), "t_R (s)": "t_R (s)", "R_t (Ω)": L("R sau t_R (Ω)", "R after t_R (Ω)")}
    out = []
    for ds, h in runs:
        t = h.copy()
        t.insert(1, L("Loại", "Type"), np.where(t["sign"] < 0, L("Xả", "Discharge"), L("Sạc", "Charge")))
        t = t.drop(columns=["sign"]).rename(columns=names)
        if many:
            t.insert(0, cn, ds.name)
        out.append(t)
    tab = pd.concat(out, ignore_index=True)
    st.dataframe(tab, hide_index=True, width="stretch", column_config={
        c: NUMFMT for c in tab.columns if c not in (cn, L("Loại", "Type"), L("Điểm OCV", "OCV point"))})
    common.download_df(tab, "hppc.csv", key="hppc_dl")
    st.caption(L("R₀ dùng điểm cuối trước bước dòng và điểm đầu sau bước (Ha et al. 2024, Eq. 10); công suất theo "
                 "Eq. 12 với R₀. Điểm OCV = điện áp cuối các lần nghỉ dài trước xung xả.",
                 "R₀ uses the last point before and the first point after the current step (Ha et al. 2024, Eq. 10); "
                 "the power follows Eq. 12 with R₀. OCV points = voltage at the end of the long rests before the "
                 "discharge pulses."))
