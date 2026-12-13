import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st, tr
from plotly.subplots import make_subplots

from echem import dqdv as edq
from echem import gcd as egcd
from echem.plotting import GREY, RED, contour_figure, marker_px, series_colors, style_fig
from ui import common, layout

NUMFMT = st.column_config.NumberColumn(format="%.4g")


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def segment_cached(df, pos_is_charge, use_cap, use_cyc, thr):
    return egcd.segment_gcd(df, pos_is_charge=pos_is_charge, thr_frac=thr, use_capacity_col=use_cap,
                            use_cycle_col=use_cyc)


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def _segments_cached(d, mass):
    return egcd.segments_table(d, mass)


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def _summary_cached(seg_tab, mass, area, ref, d):
    return egcd.cycle_summary(seg_tab, mass, area, ref, d)


def default_cycles(cycles, n: int = 9):
    """The first cycle and round numbers after it (1, 100, 200 …), at most n of them."""
    cycles = list(cycles)
    if len(cycles) <= max(n - 2, 3):
        return cycles
    step = next(a * 10 ** k for k in range(9) for a in (1, 2, 5) if cycles[-1] // (a * 10 ** k) <= n - 1)
    pick = [cycles[0]] + [c for c in range(step, cycles[-1] + 1, step) if c in cycles]
    return sorted(set(pick))


class Cell:
    """One GCD dataset with its settings: segmented data d, table of steps, cycles, mass, area and normalization."""

    def __init__(self, ds, d, mass, area, norm):
        self.ds, self.d, self.mass, self.area, self.norm = ds, d, mass, area, norm
        self.name = ds.name
        self.cap_only = bool(ds.meta.get("capacity_only"))  # no time and no current in the file
        self.seg_tab = _segments_cached(d, mass)
        self.cycles = sorted(int(x) for x in d.loc[d["state"] != 0, "cycle_auto"].unique())

    def curve(self, cycle, state):
        return egcd.get_curve(self.d, cycle, state, self.mass, self.area, self.norm)


def _cell_table(sel, key):
    """Mass and area of every dataset, editable. Returns {name: (mass, area)}."""
    col, cm, ca = L("Bộ dữ liệu", "Dataset"), L("Khối lượng (mg)", "Mass (mg)"), L("Diện tích (cm²)", "Area (cm²)")
    base = pd.DataFrame({col: [d.name for d in sel], cm: [float(d.meta.get("mass_mg") or 0.0) for d in sel],
                         ca: [float(d.meta.get("area_cm2") or 0.0) for d in sel]})
    sig = hash(tuple(map(tuple, base.to_numpy().tolist())))
    ed = st.data_editor(base, hide_index=True, disabled=[col], width="stretch", key=f"{key}_{sig}",
                        column_config={c: st.column_config.NumberColumn(format="%.4f", min_value=0.0) for c in (cm, ca)})
    val = lambda v: float(v) if pd.notna(v) else 0.0  # noqa: E731
    return {d.name: (val(m), val(a)) for d, m, a in zip(sel, ed[cm], ed[ca])}


def gcd_settings(prefix: str, role: str = "gcd"):
    """Datasets and settings shared by the tabs; returns (cells, capacity unit). role: the example datasets selected
    first (see common.default_selection)."""
    sel = common.pick_many("GCD", key=prefix, role=role)
    if not sel:
        return [], ""
    # files that give the capacity per gram and no current: their mAh/g are taken as they are (mass = 1 g)
    per_g = [d for d in sel if d.meta.get("capacity_only") and d.meta.get("capacity_specific")]
    weigh = [d for d in sel if d not in per_g]
    one = len(sel) == 1
    c = st.columns([1, 1, 1] if not weigh else [1, 1, 1, 1, 1] if one else [2.4, 1, 1, 1])
    size = {d.name: (1000.0, 0.0) for d in per_g}
    if not weigh:
        pass
    elif one:
        ds = sel[0]
        mass = c[0].number_input("Khối lượng (mg)", value=float(ds.meta.get("mass_mg") or 0.0), min_value=0.0,
                                 format="%.4f", key=f"{prefix}_mass_{ds.name}")
        area = c[1].number_input("Diện tích (cm²)", value=float(ds.meta.get("area_cm2") or 0.0), min_value=0.0,
                                 format="%.4f", key=f"{prefix}_area_{ds.name}")
        size[ds.name] = (mass, area)
        c = c[2:]
    else:
        with c[0]:
            size.update(_cell_table(weigh, f"{prefix}_sizes"))
        c = c[1:]
    norm = c[0].selectbox("Chuẩn hoá dung lượng", ["mass"] if per_g else ["mass", "area", "none"],
                          key=f"{prefix}_norm" + ("_g" if per_g else ""),
                          format_func=lambda x: {"mass": "mAh/g", "area": "mAh/cm²", "none": "mAh"}[x])
    pos = c[1].selectbox("Dòng dương là", ["Sạc", "Xả"], key=f"{prefix}_pos") == "Sạc"
    has_cyc, has_cap = any("cycle" in d.df for d in sel), any("capacity" in d.df for d in weigh)
    with c[2]:
        use_cyc = st.toggle("Dùng cột chu kỳ", value=has_cyc, key=f"{prefix}_cyc_{has_cyc}", disabled=not has_cyc)
        use_cap = st.toggle("Dùng cột dung lượng", value=False, key=f"{prefix}_cap", disabled=not has_cap,
                            help="Mặc định dung lượng được tích phân từ dòng điện (đáng tin cậy nhất).")
    idx = {"mass": 0, "area": 1}.get(norm)
    missing = [n for n, v in size.items() if idx is not None and v[idx] <= 0]
    if missing:
        if one:
            st.warning("Chưa có khối lượng → hiển thị theo mAh." if norm == "mass"
                       else "Chưa có diện tích → hiển thị theo mAh.")
        else:
            st.warning(L("Chưa có khối lượng hoặc diện tích của: {} → hiển thị theo mAh.",
                         "No mass or area given for: {} → shown in mAh.").format(", ".join(missing)))
        norm = "none"
    specific = use_cap and not per_g and all(d.meta.get("capacity_specific") for d in sel)  # the files already give mAh/g
    if specific:
        norm = "none"
    no_i = [d.name for d in sel if d.meta.get("capacity_only")]
    if no_i:
        st.caption(":material/info: " + L("{}: file chỉ có dung lượng và điện áp, không có thời gian và dòng điện, nên "
                                          "không có đồ thị theo thời gian và C-rate.",
                                          "{}: the file holds capacity and voltage only, no time and no current, so "
                                          "there are no plots against time and no C-rate.").format(", ".join(no_i)))
    cells = []
    for ds in sel:
        d = segment_cached(ds.df, pos, use_cap and "capacity" in ds.df, use_cyc and "cycle" in ds.df, 0.005)
        mass, area = size[ds.name]
        cells.append(Cell(ds, d, mass if mass > 0 else None, area if area > 0 else None, norm))
    return cells, "mAh g⁻¹" if specific else egcd.capacity_unit(norm)


def render():
    if not layout.tool_intro("gcd"):
        return
    layout.step(2, L("Thông số", "Settings"), L("Bộ dữ liệu, khối lượng, diện tích và cách chuẩn hoá",
                                                "Dataset, mass, area and normalization"))
    cells, unit = gcd_settings("gcd")
    if not cells:
        return
    if len(cells) == 1:
        n = cells[0].seg_tab["state"]
        st.caption(f"Phát hiện **{len(cells[0].cycles)}** chu kỳ, {int((n == 1).sum())} bước sạc, "
                   f"{int((n == -1).sum())} bước xả, {int((n == 0).sum())} bước nghỉ.")
    else:
        st.caption(L("Số chu kỳ phát hiện được:", "Cycles detected:") + " "
                   + " · ".join(f"{c.name}: **{len(c.cycles)}**" for c in cells))
    cells = [c for c in cells if c.cycles]
    if not cells:
        st.warning(L("Không tìm thấy bước sạc hoặc xả nào trong dữ liệu.", "No charge or discharge step was found."))
        return
    layout.step(3, L("Phân tích", "Analysis"))
    t1, t2, t3, t4, t5 = st.tabs(["Đường sạc-xả", "Hiệu năng theo chu kỳ", "dQ/dV", "Bản đồ dQ/dV (contour)",
                                  "dV/dQ"])
    with t1:
        _tab_profiles(cells, unit)
    with t2:
        _tab_performance(cells)
    with t3:
        _tab_dqdv(cells, unit)
    with t4:
        _tab_dqdv_map(cells, unit)
    with t5:
        _tab_dvdq(cells, unit)


def _all_cycles(cells):
    return sorted(set().union(*[set(c.cycles) for c in cells]))


def pick_cycles(where, cells, key: str, n: int = 9):
    """Cycle selector of a tab. One dataset: a few cycles over its life; several: one cycle (the second, or the last one
    they share), so that the samples are compared with each other."""
    opts = _all_cycles(cells)
    if len(cells) == 1:
        first = default_cycles(opts, n)
    else:
        shared = sorted(set.intersection(*[set(c.cycles) for c in cells]))
        first = [2] if 2 in shared else shared[-1:] or opts[:1]
    return where.multiselect("Chu kỳ", opts, default=first, key=f"{key}_{hash((tuple(opts), tuple(first)))}")


def cell_curves(cells, cycles):
    """[(dataset, cycle, curve name)] to draw. A dataset with none of the chosen cycles shows its last one, so that it is
    never missing from the figure."""
    out = []
    for c in cells:
        for cy in [x for x in cycles if x in c.cycles] or (c.cycles[-1:] if cycles else []):
            if len(cells) == 1:
                nm = f"CK {cy}"
            else:
                nm = c.name if list(cycles) == [cy] else f"{c.name} – CK {cy}"
            out.append((c, cy, nm))
    return out


def _csv_tag(cells, c, cy, st_):
    """Column suffix of the exported curves."""
    return f"CK{cy}_{'sac' if st_ == 1 else 'xa'}" + ("" if len(cells) == 1 else f"_{c.name}")


def _tab_profiles(cells, unit):
    s = common.S()
    c = st.columns([3, 1, 1])
    sel = pick_cycles(c[0], cells, "gp_cyc")
    branch = c[1].radio("Hiển thị", ["both", "ch", "dis"], horizontal=False, key="gp_br",
                        format_func=lambda x: {"both": "Sạc + xả", "ch": "Sạc", "dis": "Xả"}[x])
    style_d = c[2].radio("Kiểu đường xả", ["solid", "dash"], key="gp_dash",
                         format_func=lambda x: {"solid": "Liền", "dash": "Nét đứt"}[x])
    curves = cell_curves(cells, sel)
    cols = series_colors(len(curves), s, ordered=len(cells) == 1)
    fig = go.Figure()
    out = []
    for k, (cl, cy, nm) in enumerate(curves):
        for st_, show in ((1, branch in ("both", "ch")), (-1, branch in ("both", "dis"))):
            q, v = cl.curve(cy, st_)
            if q is None:
                continue
            tag = _csv_tag(cells, cl, cy, st_)
            out.append(pd.DataFrame({f"Q_{tag}": q, f"V_{tag}": v}))
            if not show:
                continue
            fig.add_trace(go.Scatter(x=q, y=v, mode="lines", name=nm, legendgroup=f"{cl.name}|{cy}",
                                     showlegend=(st_ == 1 or branch == "dis"),
                                     line=dict(color=cols[k], width=s["line_width"],
                                               dash=style_d if st_ == -1 else "solid")))
    style_fig(fig, common.capacity_title(unit), common.voltage_title(), s)
    timed = [c for c in cells if not c.cap_only]
    g1, g2 = st.columns([3, 2]) if timed else (st.container(), st.container())
    with g1:
        common.show_fig(fig, "gcd_profiles", key="gp_fig")
    with g2:
        if not timed:
            fig2 = None
        elif len(cells) == 1:
            d = cells[0].d
            idx = common.downsample(len(d), 15000)
            fig2 = make_subplots(specs=[[{"secondary_y": True}]])
            fig2.add_trace(go.Scatter(x=d["time"].values[idx] / 3600, y=d["voltage"].values[idx], mode="lines",
                                      name="V", line=dict(color="black", width=1.2)), secondary_y=False)
            fig2.add_trace(go.Scatter(x=d["time"].values[idx] / 3600, y=d["current"].values[idx] * 1e3, mode="lines",
                                      name="I", line=dict(color=RED, width=1)), secondary_y=True)
            style_fig(fig2, common.time_title(), common.voltage_title(), s)
            fig2.update_yaxes(title_text=common.current_title(), secondary_y=True, showline=True)
            fig2.update_yaxes(mirror=False, secondary_y=False)
        else:
            fig2 = time_overlay([(c.name, c.d) for c in timed], s, common.voltage_title())
        if fig2 is not None:
            common.show_fig(fig2, "gcd_time", key="gp_time")
    if out:
        common.download_df(pd.concat(out, axis=1), "profiles.csv", "Các đường (CSV)", key="gp_dl")


def time_overlay(items, s, ytitle):
    """Voltage (top) and current (bottom) against time for several samples. items: [(name, data)]."""
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.68, 0.32])
    for (name, d), col in zip(items, series_colors(len(items), s)):
        idx = common.downsample(len(d), max(20000 // len(items), 3000))
        t = d["time"].values[idx] / 3600
        for row, y in ((1, d["voltage"].values[idx]), (2, d["current"].values[idx] * 1e3)):
            fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name=name, legendgroup=name, showlegend=row == 1,
                                     line=dict(color=col, width=1.2)), row=row, col=1)
    style_fig(fig, None, None, s)
    fig.update_xaxes(title_text=common.time_title(), row=2, col=1)
    fig.update_yaxes(title_text=ytitle, row=1, col=1)
    fig.update_yaxes(title_text=common.current_title(), row=2, col=1)
    return fig


def _tab_performance(cells):
    s = common.S()
    many = len(cells) > 1
    c = st.columns(4)
    ref = c[0].number_input("Chu kỳ tham chiếu (tính duy trì)", 1, 10000, 1, key="perf_ref")
    use_mass = all(x.mass for x in cells)
    thc = c[3].number_input("Dung lượng lý thuyết để tính C-rate (mAh/g, 0 = bỏ qua)", value=0.0, min_value=0.0,
                            key="perf_th")
    sums = []
    for x in cells:
        sm = _summary_cached(x.seg_tab, x.mass, x.area, ref, x.d)
        if sm.empty:
            continue
        if x.cap_only:  # the current is not measured; neither are the mAh when the file gives mAh/g
            drop = ["I sạc (mA)", "I xả (mA)"]
            if x.ds.meta.get("capacity_specific"):
                drop += ["Q sạc (mAh)", "Q xả (mAh)", "E sạc (mWh)", "E xả (mWh)"]
            sm = sm.drop(columns=[c for c in drop if c in sm])
        elif thc > 0 and x.mass:
            sm["C-rate xả"] = sm["I xả (mA)"].abs() / (thc * x.mass * 1e-3)
        sums.append((x, sm))
    if not sums:
        st.info("Không có chu kỳ hoàn chỉnh.")
        return
    qch, qdis = ("Q sạc (mAh/g)", "Q xả (mAh/g)") if use_mass else ("Q sạc (mAh)", "Q xả (mAh)")
    unit = "mAh g⁻¹" if use_mass else "mAh"
    ce_range = c[1].slider("Giới hạn trục CE (%)", 50.0, 110.0, (80.0, 102.0), 0.5, key="perf_ce")
    cols = series_colors(len(sums), s)
    long = max(len(sm) for _, sm in sums) > 120  # so many points that they touch: smaller markers, or a line alone
    mpx = marker_px(s, -2 if long else 0)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for (x, sm), col in zip(sums, cols):
        ce_col = col if many else GREY
        for nm, y, mk, sec in (
                ("Sạc", sm[qch], dict(symbol="circle-open", size=mpx, color=col if many else RED,
                                       line=dict(width=1)), False),
                ("Xả", sm[qdis], dict(symbol="circle", size=mpx, color=col), False),
                ("CE", sm["CE (%)"], dict(symbol="diamond-open", size=mpx, color=ce_col,
                                          line=dict(width=1)), True)):
            fig.add_trace(go.Scatter(x=sm["Chu kỳ"], y=y, mode="markers", marker=mk, legendgroup=x.name if many else nm,
                                     name=(x.name if nm == "Xả" else f"{x.name} – {tr(nm)}") if many else nm,
                                     showlegend=not many or nm == "Xả"), secondary_y=sec)
    style_fig(fig, "Số chu kỳ", common.capacity_title(unit), s)
    fig.update_yaxes(title_text="Hiệu suất Coulomb (%)", secondary_y=True, range=list(ce_range), mirror=False)
    fig.update_yaxes(mirror=False, secondary_y=False, rangemode="tozero")
    fig.update_layout(legend=dict(x=1.22))  # clear of the right-hand axis
    g1, g2 = st.columns(2)
    with g1:
        common.show_fig(fig, "cycling", key="perf_fig")
        if many:
            st.caption(L("● dung lượng xả · ○ dung lượng sạc · ◇ hiệu suất Coulomb",
                         "● discharge capacity · ○ charge capacity · ◇ Coulombic efficiency"))
    with g2:
        if many:
            opts = {"V": L("Điện áp trung bình (V)", "Average voltage (V)"),
                    "Duy trì dung lượng (%)": None, "Hiệu suất năng lượng (%)": None, "ΔV trễ (V)": None,
                    "IR drop (mV)": None}
            opts = [k for k in opts if k == "V" or any(k in sm for _, sm in sums)]
            q = c[2].selectbox(L("Đại lượng ở hình bên phải", "Quantity in the right-hand figure"), opts,
                               key="perf_q", format_func=lambda k: L("Điện áp trung bình sạc / xả", "Average charge / "
                                                                     "discharge voltage") if k == "V" else k)
            fig2 = go.Figure()
            for (x, sm), col in zip(sums, cols):
                if q == "V":
                    for nm, key, dash, sym in (("Sạc", "V sạc TB (V)", "solid", "circle-open"),
                                               ("Xả", "V xả TB (V)", "dash", "circle")):
                        fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm[key], mode="lines" if long else "lines+markers",
                                                  name=f"{x.name} – {tr(nm)}", line=dict(color=col, dash=dash),
                                                  marker=dict(color=col, symbol=sym)))
                elif q in sm:
                    fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm[q], mode="lines" if long else "lines+markers", name=x.name,
                                              line=dict(color=col), marker=dict(color=col)))
            style_fig(fig2, "Số chu kỳ", "Điện áp trung bình (V)" if q == "V" else q, s)
        else:
            show_ret = c[2].toggle("Vẽ thêm duy trì dung lượng (%)", key="perf_ret")
            sm = sums[0][1]
            fig2 = make_subplots(specs=[[{"secondary_y": True}]])
            fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm["V sạc TB (V)"], mode="lines" if long else "lines+markers", name="V sạc TB"),
                           secondary_y=False)
            fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm["V xả TB (V)"], mode="lines" if long else "lines+markers", name="V xả TB"),
                           secondary_y=False)
            if show_ret and "Duy trì dung lượng (%)" in sm:
                fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm["Duy trì dung lượng (%)"], mode="lines",
                                          name="Duy trì (%)", line=dict(color=GREY, dash="dot")), secondary_y=True)
            else:
                fig2.add_trace(go.Scatter(x=sm["Chu kỳ"], y=sm["Hiệu suất năng lượng (%)"], mode="lines",
                                          name="Hiệu suất năng lượng (%)", line=dict(color=GREY, dash="dot")),
                               secondary_y=True)
            style_fig(fig2, "Số chu kỳ", "Điện áp trung bình (V)", s)
            fig2.update_yaxes(title_text="Duy trì (%)" if show_ret else "Hiệu suất năng lượng (%)", secondary_y=True,
                              mirror=False)
            fig2.update_yaxes(mirror=False, secondary_y=False)
            fig2.update_layout(legend=dict(x=1.22))
        common.show_fig(fig2, "avgV", key="perf_fig2")
    if many:
        for x, sm in sums:
            sm.insert(0, "Bộ dữ liệu", x.name)
    big = pd.concat([sm for _, sm in sums], ignore_index=True)
    st.dataframe(big, hide_index=True, width="stretch",
                 column_config={c: NUMFMT for c in big.columns if c not in ("Chu kỳ", "Bộ dữ liệu")})
    common.download_df(big, "cycle_summary.csv", key="perf_dl")


def _dq_controls(prefix):
    c = st.columns(5)
    dv = c[0].slider("Bước điện áp ΔV (mV)", 1, 30, 5, key=f"{prefix}_dv") / 1000
    sm = c[1].slider("Cửa sổ làm trơn Savitzky–Golay (điểm)", 0, 51, 9, 2, key=f"{prefix}_sm",
                     help="0 = không làm trơn. Cửa sổ lớn → trơn hơn nhưng đỉnh thấp/rộng hơn.")
    po = c[2].slider("Bậc đa thức SG", 1, 4, 2, key=f"{prefix}_po")
    cut = c[3].toggle("Bỏ đoạn thế không đổi (CV)", value=True, key=f"{prefix}_cut")
    skip = c[4].number_input("Bỏ N điểm đầu mỗi nhánh", 0, 50, 2, key=f"{prefix}_skip",
                             help="Loại bước nhảy IR ngay khi đổi dòng.")
    return dv, sm, po, cut, skip


def _curve_dq(cell, cy, st_, dv, sm, po, cut, skip):
    q, v = cell.curve(cy, st_)
    if q is None:
        return None
    return edq.dqdv(q, v, st_, dv=dv, smooth=sm, polyorder=po, cut_cv=cut, skip_points=int(skip))


def _tab_dqdv(cells, unit):
    s = common.S()
    many = len(cells) > 1
    dv, sm, po, cut, skip = _dq_controls("dq")
    c = st.columns([3, 1, 1, 1])
    sel = pick_cycles(c[0], cells, "dq_cyc", 4)
    branch = c[1].radio("Nhánh", ["both", "ch", "dis"], key="dq_br",
                        format_func=lambda x: {"both": "Sạc + xả", "ch": "Sạc", "dis": "Xả"}[x])
    combo = c[2].toggle("Ghép với đường sạc-xả (chung trục V)", value=True, key="dq_combo")
    prom = c[3].slider("Ngưỡng đỉnh (% max)", 1, 50, 8, key="dq_prom") / 100
    curves = cell_curves(cells, sel)
    cols = series_colors(len(curves), s, ordered=len(cells) == 1)
    yunit = f"d<i>Q</i>/d<i>V</i> ({unit} V⁻¹)"
    if combo:
        fig = make_subplots(rows=1, cols=2, shared_yaxes=True, column_widths=[0.45, 0.55], horizontal_spacing=0.03)
    else:
        fig = go.Figure()
    peaks_rows, export = [], []
    for k, (cl, cy, nm) in enumerate(curves):
        for st_, show in ((1, branch in ("both", "ch")), (-1, branch in ("both", "dis"))):
            if not show:
                continue
            r = _curve_dq(cl, cy, st_, dv, sm, po, cut, skip)
            if r is None or not len(r["V"]):
                continue
            kw = dict(mode="lines", name=nm, legendgroup=f"{cl.name}|{cy}", line=dict(color=cols[k],
                                                                                       width=s["line_width"]))
            first = st_ == 1 or branch == "dis"
            if combo:
                q, v = cl.curve(cy, st_)
                fig.add_trace(go.Scatter(x=q, y=v, showlegend=first, **kw), row=1, col=1)
                fig.add_trace(go.Scatter(x=r["dqdv"], y=r["V"], showlegend=False, **kw), row=1, col=2)
            else:
                fig.add_trace(go.Scatter(x=r["V"], y=r["dqdv"], showlegend=first, **kw))
            pk = edq.dqdv_peaks(r["V"], r["dqdv"], prom)
            for _, p in pk.iterrows():
                peaks_rows.append({"Bộ dữ liệu": cl.name, "Chu kỳ": cy, "Nhánh": "Sạc" if st_ == 1 else "Xả",
                                   **p.to_dict()})
            tag = _csv_tag(cells, cl, cy, st_)
            export.append(pd.DataFrame({f"V_{tag}": r["V"], f"dQdV_{tag}": r["dqdv"]}))
    if combo:
        style_fig(fig, None, None, s)
        fig.update_xaxes(title_text=common.capacity_title(unit), row=1, col=1)
        fig.update_xaxes(title_text=yunit, row=1, col=2, zeroline=True, zerolinecolor="grey", zerolinewidth=0.8)
        fig.update_yaxes(title_text=common.voltage_title(), row=1, col=1)
    else:
        style_fig(fig, common.voltage_title(), yunit, s)
        fig.add_hline(y=0, line=dict(color="grey", width=0.8))
    common.show_fig(fig, "dqdv", key="dq_fig")
    pk = pd.DataFrame(peaks_rows)
    g1, g2 = st.columns([2, 3])
    with g1:
        st.markdown("**Các đỉnh dQ/dV**")
        st.dataframe(pk if many or pk.empty else pk.drop(columns="Bộ dữ liệu"), hide_index=True, width="stretch",
                     height=300, column_config={"V đỉnh (V)": st.column_config.NumberColumn(format="%.4f"),
                                                "dQ/dV": NUMFMT})
        if export:
            common.download_df(pd.concat(export, axis=1), "dqdv.csv", "dQ/dV (CSV)", key="dq_dl")
    with g2:
        st.markdown("**Theo dõi vị trí đỉnh theo chu kỳ** (chọn nhiều chu kỳ hơn để thấy xu hướng)")
        if len(pk):
            figp = go.Figure()
            pcol = series_colors(len(cells), s)
            for cl, col in zip(cells, pcol):
                for br, sym in (("Sạc", "triangle-up"), ("Xả", "triangle-down")):
                    g = pk[(pk["Nhánh"] == br) & (pk["Bộ dữ liệu"] == cl.name)]
                    if g.empty:
                        continue
                    mk = dict(symbol=sym, size=marker_px(s, 3))
                    if many:
                        mk["color"] = col
                    figp.add_trace(go.Scatter(x=g["Chu kỳ"], y=g["V đỉnh (V)"], mode="markers", marker=mk,
                                              name=f"{cl.name} – {tr(br)}" if many else br))
            style_fig(figp, "Số chu kỳ", "<i>V</i><sub>đỉnh</sub> (V)", s, height=320)
            common.show_fig(figp, "dqdv_peak_tracking", key="dq_track")


def _dq_matrix(cell, use, branch, *params):
    """dQ/dV of one dataset over voltage and cycle: (V, cycles, Z) or None."""
    cols = ["cycle_auto", "state", "seg", "q_mAh", "voltage"]
    return _dq_matrix_cached(cell.d[cols], cell.mass, cell.area, cell.norm, tuple(use), branch, *params)


@st.cache_data(show_spinner=False, max_entries=10, ttl=3600)
def _dq_matrix_cached(d, mass, area, norm, use, branch, dv, sm, po, cut, skip):
    empty = {"V": np.array([]), "dqdv": np.array([])}
    by_cycle = {int(cy): g for cy, g in d.groupby("cycle_auto")}

    def curve(cy, st_):
        q, v = egcd.get_curve(by_cycle[cy], cy, st_, mass, area, norm)
        if q is None:
            return empty
        return edq.dqdv(q, v, st_, dv=dv, smooth=sm, polyorder=po, cut_cv=cut, skip_points=int(skip)) or empty

    def curves(st_):
        return [curve(cy, st_) for cy in use]

    if branch != "both":
        M = edq.dqdv_map(curves(1 if branch == "ch" else -1), use, dv)
        return (M["V"], M["y"], M["Z"]) if np.size(M["Z"]) else None
    maps = [edq.dqdv_map(curves(st_), use, dv) for st_ in (1, -1)]
    maps = [M for M in maps if len(M["V"])]
    if not maps:
        return None
    # sum charge (+) and discharge (−) maps on one voltage grid
    grid = np.arange(min(M["V"].min() for M in maps), max(M["V"].max() for M in maps) + dv / 2, dv)
    Z = np.full((len(use), len(grid)), np.nan)
    for M in maps:
        for k, yv in enumerate(M["y"]):
            row = np.interp(grid, M["V"], np.nan_to_num(M["Z"][k], nan=0.0), left=0, right=0)
            kk = [int(u) for u in use].index(int(yv))
            Z[kk] = np.where(np.isnan(Z[kk]), 0, Z[kk]) + row
    return grid, np.array(use, float), Z


def _tab_dqdv_map(cells, unit):
    s = common.S()
    st.caption("Bản đồ dQ/dV: trục x = điện áp, trục y = số chu kỳ, màu = dQ/dV. Nhánh xả âm, nhánh sạc dương "
               "(khi vẽ cả hai dùng dải màu phân kỳ, ví dụ RdBu).")
    dv, sm, po, cut, skip = _dq_controls("dqm")
    c = st.columns(5)
    cells = [x for x in cells if len(x.cycles) >= 2]
    if not cells:
        st.info("Cần ít nhất 2 chu kỳ.")
        return
    cycles = _all_cycles(cells)
    rng = c[0].select_slider("Khoảng chu kỳ", options=cycles, value=(cycles[0], cycles[-1]),
                             key=f"dqm_rng_{hash(tuple(cycles))}")
    branch = c[1].radio("Nhánh", ["dis", "ch", "both"], key="dqm_br",
                        format_func=lambda x: {"both": "Sạc + xả", "ch": "Sạc", "dis": "Xả"}[x])
    mode = c[2].radio("Kiểu", ["heatmap", "contour"], key="dqm_mode")
    clip = c[3].slider("Cắt thang màu tại phân vị (%)", 90.0, 100.0, 99.5, 0.1, key="dqm_clip",
                       help="Giảm ảnh hưởng của các gai nhiễu lên thang màu.")
    cs = c[4].selectbox("Dải màu", ["(theo cài đặt)", "RdBu", "Jet", "Viridis", "Turbo", "Hot", "Spectral"],
                        key="dqm_cs")
    symmetric = branch == "both"
    absz = branch == "dis" and st.toggle("Vẽ |dQ/dV| (đỉnh xả hiện màu nóng)", value=True, key="dqm_abs")
    maps = []
    with st.spinner("Đang tính dQ/dV cho các chu kỳ..."):
        for x in cells:
            use = [cy for cy in x.cycles if rng[0] <= cy <= rng[1]]
            M = _dq_matrix(x, use, branch, dv, sm, po, cut, skip) if use else None
            if M is not None:
                maps.append((common.display_name(x.ds), M[0], M[1], np.abs(M[2]) if absz else M[2]))
    if not maps:
        st.warning("Không tính được dQ/dV.")
        return
    # one colour scale for all samples
    vals = np.concatenate([np.abs(Z[np.isfinite(Z)]) for _, _, _, Z in maps])
    lim = float(np.percentile(vals, clip)) if vals.size else 1.0
    maps = [(n, x, y, np.clip(Z, -lim, lim)) for n, x, y, Z in maps]
    zmin, zmax = (-lim, lim) if symmetric else (min(float(np.nanmin(Z)) for *_, Z in maps),
                                                max(float(np.nanmax(Z)) for *_, Z in maps))
    colorscale = None if cs == "(theo cài đặt)" else cs
    if symmetric and colorscale is None:
        colorscale = "RdBu"
    figs = [contour_figure(x, y, Z, common.voltage_title(), "Số chu kỳ", f"dQ/dV ({unit} V⁻¹)", s, mode=mode, zmin=zmin,
                           zmax=zmax, colorscale=colorscale, reverse=(colorscale == "RdBu"), ncontours=40)
            for _, x, y, Z in maps]
    common.show_fig(map_grid(figs, [m[0] for m in maps], s), "dqdv_map", key="dqm_fig")
    mats = []
    for n, x, y, Z in maps:
        mat = pd.DataFrame(Z.T, columns=[f"CK{int(v)}" for v in y])
        mat.insert(0, "V (V)", x)
        mats.append(mat if len(maps) == 1 else mat.add_prefix(f"{n} – "))
    common.download_df(pd.concat(mats, axis=1), "dqdv_map.csv", "Ma trận dQ/dV (CSV)", key="dqm_dl")


def map_grid(figs, names, s):
    """The maps of several samples side by side in one figure, with the same colour scale."""
    if len(figs) == 1:
        return figs[0]
    n = len(figs)
    ncol = 2 if n == 4 else min(n, 3)
    nrow = int(np.ceil(n / ncol))
    fig = make_subplots(rows=nrow, cols=ncol, shared_yaxes=True, shared_xaxes=True, subplot_titles=names,
                        horizontal_spacing=0.03, vertical_spacing=0.12 / nrow)
    for k, f in enumerate(figs):
        t = f.data[0]
        t.showscale = k == 0
        t.name = names[k]
        fig.add_trace(t, row=k // ncol + 1, col=k % ncol + 1)
    style_fig(fig, None, None, s, height=int(s["height"] * (1 if nrow == 1 else 0.75 * nrow)))
    f0 = figs[0].layout
    for k in range(n):
        r, c = k // ncol + 1, k % ncol + 1
        if k + ncol >= n:
            fig.update_xaxes(title_text=f0.xaxis.title.text, showticklabels=True, row=r, col=c)
        if c == 1:
            fig.update_yaxes(title_text=f0.yaxis.title.text, row=r, col=c)
    return fig


def _tab_dvdq(cells, unit):
    s = common.S()
    c = st.columns([3, 1, 1, 1])
    sel = pick_cycles(c[0], cells, "dvq_cyc", 3)
    br = c[1].radio("Nhánh", [1, -1], key="dvq_br", format_func=lambda x: "Sạc" if x == 1 else "Xả")
    sm = c[2].slider("Làm trơn SG", 0, 51, 11, 2, key="dvq_sm")
    ylim = c[3].number_input("Giới hạn |dV/dQ| (0 = tự động)", value=0.0, min_value=0.0, key="dvq_lim")
    curves = cell_curves(cells, sel)
    cols = series_colors(len(curves), s, ordered=len(cells) == 1)
    fig = go.Figure()
    for k, (cl, cy, nm) in enumerate(curves):
        q, v = cl.curve(cy, br)
        if q is None:
            continue
        r = edq.dvdq(q, v, smooth=sm)
        fig.add_trace(go.Scatter(x=r["Q"], y=r["dvdq"], mode="lines", name=nm,
                                 line=dict(color=cols[k], width=s["line_width"])))
    style_fig(fig, common.capacity_title(unit), f"d<i>V</i>/d<i>Q</i> (V / {unit})", s)
    if ylim > 0:
        fig.update_yaxes(range=[-ylim if br == -1 else 0, ylim if br == 1 else 0])
    common.show_fig(fig, "dvdq", key="dvq_fig")
    st.caption("dV/dQ hữu ích để tách đóng góp của điện cực âm/dương trong pin toàn phần (vị trí đỉnh theo dung "
               "lượng dịch chuyển khi mất Li hoạt động / mất vật liệu hoạt động).")
