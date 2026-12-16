import hashlib
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st

from echem import io as eio
from echem.io import FIELDS, KINDS, UNITS, Dataset
from echem.plotting import series_colors, style_fig
from ui import common, layout

ACCEPT = ["csv", "txt", "tsv", "dat", "mpt", "dta", "z", "xlsx", "xls", "xlsm", "asc", "idf"]
LABEL_PRESETS = ["SOC (%)", "DOD (%)", "Chu kỳ", "Nhiệt độ (°C)", "Thời gian (h)", "Điện thế (V)",
                 "Tốc độ quét (mV/s)", "Mẫu số", "(tự nhập)"]


@st.cache_data(show_spinner=False, max_entries=100, ttl=3600)
def _parse(name: str, raw: bytes, sheet):
    return eio.read_any(name, raw, sheet)


@st.cache_data(show_spinner=False, max_entries=50, ttl=3600)
def _sheets(raw: bytes):
    return eio.excel_sheets(raw)


def _is_excel(name: str) -> bool:
    return name.lower().endswith((".xlsx", ".xls", ".xlsm"))


def _guess_sheet(sheets):
    for i, s in enumerate(sheets):
        if any(k in s.lower() for k in ("record", "detail", "data", "raw")):
            return i
    return 0


def render():
    layout.page_intro(L("Dữ liệu · Bước đầu tiên của mọi phân tích", "Data · The first step of every analysis"),
                      "Nhập & quản lý dữ liệu", L(
                          "Tải file từ máy đo, kiểm tra cột và đơn vị, gán giá trị nhãn (SOC, chu kỳ, nhiệt độ…) rồi "
                          "đưa vào workspace. File chỉ dùng trong phiên làm việc này và không được lưu lên server.",
                          "Upload files from your instrument, check the columns and units, give label values (SOC, "
                          "cycle, temperature…) and add them to the workspace. Files are used in this session only and "
                          "are not stored on the server."), topic="data")
    tab_imp, tab_ws = st.tabs(["Nhập file đo", f"Workspace ({len(common.all_datasets())})"])
    with tab_imp:
        _import_section()
    with tab_ws:
        _workspace_section()


def _preview_fig(kind: str, items):
    """Raw curves of one or several files. items: list of (name, standard table)."""
    s = common.S()
    fig = go.Figure()
    lw = s["line_width"]
    cols = series_colors(len(items), s)
    cap_only = all(df.attrs.get("capacity_only") for _, df in items)  # GCD files without time and current
    for (name, df), col in zip(items, cols):
        kw = dict(name=name, line=dict(width=lw, color=col))
        if kind == "EIS":
            fig.add_trace(go.Scatter(x=df["z_re"], y=-df["z_im"], mode="markers+lines", **kw))
        elif kind in ("CV", "LSV"):
            fig.add_trace(go.Scatter(x=df["potential"], y=df["current"] * 1e3, mode="lines", **kw))
        elif kind in ("GCD", "GITT", "HPPC"):
            idx = common.downsample(len(df), max(8000 // len(items), 1500))
            if cap_only:  # one line per cycle-wise file: too many cycles to tell apart, the points show the spread
                fig.add_trace(go.Scatter(x=df["capacity"].values[idx], y=df["voltage"].values[idx], mode="markers",
                                         name=name, marker=dict(size=3, color=col)))
                continue
            fig.add_trace(go.Scatter(x=df["time"].values[idx] / 3600, y=df["voltage"].values[idx], mode="lines", **kw))
        elif kind == "CA":
            fig.add_trace(go.Scatter(x=df["time"], y=df["current"] * 1e6, mode="lines", **kw))
    if kind == "EIS":
        style_fig(fig, "<i>Z</i>' (Ω)", "−<i>Z</i>'' (Ω)", s, height=380, equal_aspect=True)
    elif kind in ("CV", "LSV"):
        style_fig(fig, common.potential_title(), common.current_title(), s, height=380)
    elif cap_only:
        unit = "mAh g⁻¹" if items[0][1].attrs.get("capacity_specific") else "mAh"
        style_fig(fig, common.capacity_title(unit), common.voltage_title(), s, height=380)
    elif kind in ("GCD", "GITT", "HPPC"):
        style_fig(fig, common.time_title(), common.voltage_title(), s, height=380)
    elif kind == "CA":
        style_fig(fig, common.time_title("s"), common.current_title("µA"), s, height=380)
    fig.update_layout(showlegend=1 < len(items) <= 20, margin=dict(t=20))
    return fig


def _import_section(kinds=None, tool=None):
    """Import form. kinds: the measurement types offered (all by default; a tool page passes its own). tool: id of the
    tool page the form is on. Adding the files runs the page again, so its analysis starts at once on the new data."""
    opts = list(kinds or KINDS)
    suffix = "" if kinds is None else "_" + "_".join(opts)
    if tool is None:
        show_flash()
    ver = st.session_state.setdefault("imp_ver", 0)  # a new number empties the file box after the files are added
    c1, c2 = st.columns([1, 2])
    with c1:
        wkey = f"imp_kind{suffix}"
        if tool and len(opts) > 1:  # a tool that needs several types: the first one still missing
            common.follow_choice(wkey, opts, next((k for k in opts if not common.datasets(k)), opts[0]))
        kind = st.selectbox("① Loại phép đo", opts, format_func=lambda k: KINDS[k], key=wkey)
    with c2:
        files = st.file_uploader("② Chọn file đo (có thể chọn nhiều file cùng định dạng)", type=ACCEPT,
                                 accept_multiple_files=True, key=f"imp_files{suffix}_{ver}")
    if not files:
        st.caption("Hỗ trợ: .csv .txt .tsv .dat .mpt (EC-Lab) .dta (Gamry) .xlsx/.xls (Neware, Landt, Arbin...). "
                   "Có thể thử với các file trong thư mục `sample_data/` của app.")
        tip = "Các file giống file xuất từ máy đo, để thử bước nhập dữ liệu."
        if sys.platform == "emscripten":  # browser version: a file of the website, not read into memory for the button
            st.link_button("File đo mẫu (.zip)", "/sample_data.zip", icon=":material/download:", help=tip)
        else:
            st.download_button("File đo mẫu (.zip)", common.sample_files_zip(), file_name="sample_data.zip",
                               mime="application/zip", key="dl_samples", icon=":material/download:", help=tip)
        return

    first = files[0]
    sheet = None
    if _is_excel(first.name):
        sheets = _sheets(first.getvalue())
        sheet = st.selectbox("Sheet chứa dữ liệu", sheets, index=_guess_sheet(sheets), key="imp_sheet")
    parsed, errors = [], []
    with st.spinner("Đang đọc file..."):
        for f in files:
            try:
                df, info = _parse(f.name, f.getvalue(), sheet if _is_excel(f.name) else None)
                parsed.append((f.name, df, info))
            except Exception as e:
                errors.append(f"**{f.name}**: {e}")
    for e in errors:
        st.error(e)
    if not parsed:
        return
    name0, df0, info0 = parsed[0]
    st.caption(f"File đầu: **{name0}** — {info0['n_rows']} dòng, {df0.shape[1]} cột; phân cách: "
               f"{info0['delimiter']}" + ("; dấu thập phân ','" if info0.get("decimal_comma") else "")
               + (f"; {info0['n_blocks']} khối dữ liệu (cột `_block`)" if info0.get("n_blocks", 1) > 1 else ""))
    with st.expander("Xem dữ liệu thô (30 dòng đầu)"):
        st.dataframe(df0.head(30), width="stretch")

    # ---------------- column mapping ----------------
    st.markdown("##### ③ Gán cột & đơn vị")
    cols = list(df0.columns)
    guess = eio.guess_mapping(cols, kind)
    mapping, units = {}, {}
    fields = FIELDS[kind]
    grid = st.columns(len(fields))
    for i, (fld, label, req) in enumerate(fields):
        with grid[i]:
            opts = ["—"] + cols
            g = guess.get(fld)
            sel = st.selectbox(f"{label}{' *' if req else ''}", opts, index=opts.index(g) if g in opts else 0,
                               key=f"map_{kind}_{fld}_{name0}")
            mapping[fld] = None if sel == "—" else sel
            if fld in UNITS:
                uopts = list(UNITS[fld])
                ug = eio.guess_unit(mapping[fld], fld)
                units[fld] = st.selectbox("Đơn vị", uopts, index=uopts.index(ug) if ug in uopts else 0,
                                          key=f"unit_{kind}_{fld}_{name0}_{mapping[fld]}",
                                          label_visibility="collapsed")
    neg_imag, cur_sign = False, 1.0
    if kind == "EIS":
        if mapping.get("z_im"):
            g = eio.guess_neg_imag(mapping["z_im"], df0[mapping["z_im"]].values)
            neg_imag = st.checkbox("Cột phần ảo đang là **−Z''** (giá trị dương cho cung điện dung)", value=g,
                                   key=f"negim_{name0}_{mapping['z_im']}")
    else:
        cur_sign = -1.0 if st.checkbox("Đảo dấu dòng điện (nếu máy đo quy ước dòng xả/khử là dương)",
                                       key=f"cursign_{kind}") else 1.0

    # ---------------- metadata ----------------
    st.markdown("##### ④ Thông tin bổ sung")
    meta_common = {}
    mc = st.columns(4)
    with mc[0]:
        lab = st.selectbox("Tên nhãn (dùng cho contour/so sánh)", LABEL_PRESETS,
                           index=2 if kind == "GCD" else 6 if kind == "CV" else 0, key=f"lab_{kind}")
        if lab == "(tự nhập)":
            lab = st.text_input("Nhãn", "Giá trị", key=f"labtxt_{kind}")
        meta_common["label"] = lab
    if kind in ("CV", "LSV", "GCD", "EIS", "GITT"):
        with mc[1]:
            a = st.number_input("Diện tích điện cực (cm²)", value=1.13 if kind != "EIS" else 0.0, min_value=0.0,
                                format="%.4f", key=f"area_{kind}", help="Để 0 nếu không dùng.")
            if a > 0:
                meta_common["area_cm2"] = a
    if kind in ("GCD", "GITT", "CV"):
        with mc[2]:
            m = st.number_input("Khối lượng hoạt chất (mg)", value=10.0 if kind != "CV" else 0.0, min_value=0.0,
                                format="%.4f", key=f"mass_{kind}")
            if m > 0:
                meta_common["mass_mg"] = m
    if kind == "HPPC":
        with mc[2]:
            qn = st.number_input(L("Dung lượng danh định (mAh)", "Nominal capacity (mAh)"), value=0.0, min_value=0.0,
                                 format="%.4f", key="qnom_hppc",
                                 help=L("Dùng để tính SoC khi đếm điện tích; để 0 nếu chưa biết (nhập lại được trên "
                                        "trang SoC · SoE · SoH).",
                                        "Used for the SoC by Coulomb counting; leave 0 if unknown (it can be entered "
                                        "on the SoC · SoE · SoH page)."))
            if qn > 0:
                meta_common["q_nom_mAh"] = qn
    if kind == "GITT":
        with mc[3]:
            meta_common["L_um"] = st.number_input("Chiều dài khuếch tán L (µm)", value=5.0, min_value=0.0,
                                                  key="L_gitt", help="Bán kính hạt hoặc độ dày điện cực; có thể "
                                                                     "đổi lại trong trang GITT.")
    if kind == "GCD" and units.get("capacity", "").startswith("mAh/g"):
        meta_common["capacity_specific"] = True

    rows = []
    for n, _, _ in parsed:
        v = eio.number_from_filename(n)
        r = {"File": n, "Tên bộ dữ liệu": n.rsplit(".", 1)[0], "Giá trị nhãn": v}
        if kind == "CV":
            r["Tốc độ quét (mV/s)"] = v
        if kind == "CA":
            r["ΔV (mV)"] = 10.0
        rows.append(r)
    h = hashlib.md5("|".join(n for n, _, _ in parsed).encode()).hexdigest()[:8]
    st.caption("Kiểm tra/sửa tên và giá trị nhãn cho từng file (giá trị được đoán từ số trong tên file):")
    table = st.data_editor(pd.DataFrame(rows), hide_index=True, disabled=["File"], width="stretch",
                           key=f"imp_table_{kind}_{h}")

    def standard(df):
        mp = dict(mapping)
        if any(c and c not in df.columns for c in mp.values()):
            mp = eio.guess_mapping(list(df.columns), kind)
        return eio.standardize(df, kind, mp, units, neg_imag=neg_imag, current_sign=cur_sign)

    # ---------------- preview ----------------
    try:
        std0 = eio.standardize(df0, kind, mapping, units, neg_imag=neg_imag, current_sign=cur_sign)
        shown = [(name0, std0)]
        for n, df, _ in parsed[1:]:
            try:
                shown.append((n, standard(df)))
            except Exception:  # reported when the files are added
                continue
        if std0.attrs.get("capacity_only"):
            st.info(L("File chỉ có dung lượng và điện áp (không có thời gian, dòng điện): vẫn dùng được cho đường "
                      "sạc-xả, hiệu năng theo chu kỳ và dQ/dV.",
                      "The file holds capacity and voltage only (no time, no current): charge–discharge curves, cycling "
                      "performance and dQ/dV still work."), icon=":material/info:")
        pc1, pc2 = st.columns([2, 1])
        with pc1:
            common.show_fig(_preview_fig(kind, shown), "preview", key="imp_preview")
        with pc2:
            st.markdown("**Dữ liệu chuẩn hoá (file đầu)**")
            st.dataframe(std0.head(12), width="stretch", height=380)
        ok = True
    except Exception as e:
        st.warning(f"Chưa chuẩn hoá được: {e}")
        ok = False

    if st.button(f"Thêm {len(parsed)} file vào workspace", icon=":material/add:", type="primary", disabled=not ok):
        added, failed = [], []
        for (n, df, info), (_, r) in zip(parsed, table.iterrows()):
            try:
                std = standard(df)
            except Exception as e:
                failed.append(f"**{n}**: {e}")
                continue
            meta = dict(meta_common)
            meta["source"] = n
            meta.update({k: True for k in ("capacity_only", "capacity_specific") if std.attrs.get(k)})
            if tool:
                meta["tool"] = tool
            t0 = eio.first_time(df)  # keeps a series (e.g. EIS during charge then discharge) in measurement order
            if t0 is not None:
                meta["t_start"] = t0
            lv = r.get("Giá trị nhãn")
            meta["label_value"] = None if lv is None or pd.isna(lv) else float(lv)
            if kind == "CV" and pd.notna(r.get("Tốc độ quét (mV/s)")):
                meta["scan_rate_mVs"] = float(r["Tốc độ quét (mV/s)"])
            if kind == "CA" and pd.notna(r.get("ΔV (mV)")):
                meta["dV_mV"] = float(r["ΔV (mV)"])
            name = str(r.get("Tên bộ dữ liệu") or n)
            added.append(common.add_dataset(Dataset(name, kind, std, meta)))
        if added:
            st.session_state["imp_flash"] = (added, errors + failed)
            st.session_state["imp_ver"] = ver + 1
            st.rerun()
        for e in failed:
            st.error(e)


def show_flash():
    """Message about the files added in the previous run (the page was run again to analyse them)."""
    added, errors = st.session_state.pop("imp_flash", None) or ([], [])
    if added:
        st.success("Đã thêm: " + ", ".join(added), icon=":material/check_circle:")
    for e in errors:
        st.error(e)


def _workspace_section():
    ds = common.all_datasets()
    st.session_state.setdefault("ws_ver", 0)
    if not ds:
        st.info("Workspace trống.")
        if st.button("Nạp dữ liệu mẫu", icon=":material/science:", key="ws_demo_empty"):
            common.load_demo()
            st.rerun()
        return
    keys = list(ds.keys())
    rows = []
    for k in keys:
        d = ds[k]
        rows.append({"Chọn": False, "Tên": k, "Tên trên đồ thị": str(d.meta.get("display") or ""), "Loại": d.kind, "Số điểm": len(d.df),
                     "Nhãn": d.meta.get("label", ""), "Giá trị nhãn": d.label_value,
                     "Khối lượng (mg)": d.meta.get("mass_mg"), "Diện tích (cm²)": d.meta.get("area_cm2"),
                     "Tốc độ quét (mV/s)": d.meta.get("scan_rate_mVs"), "Nguồn": d.meta.get("source", "")})
    ed = st.data_editor(pd.DataFrame(rows), hide_index=True, width="stretch",
                        disabled=["Loại", "Số điểm", "Nguồn"], key=f"ws_editor_{st.session_state['ws_ver']}",
                        column_config={"Chọn": st.column_config.CheckboxColumn(width="small"),
                                       "Tên trên đồ thị": st.column_config.TextColumn(
                                           help="Tên mẫu hiện trong chú thích của mọi đồ thị, độc lập với tên file. "
                                                "Để trống = dùng cột Tên.")})
    bar = st.container(horizontal=True)
    if bar.button("Lưu thay đổi", icon=":material/save:", type="primary", help="Lưu tên, nhãn và thông số đã sửa "
                  "trong bảng."):
        new = {}
        for k, (_, r) in zip(keys, ed.iterrows()):
            d = ds[k]
            nm = str(r["Tên"]).strip() or k
            if nm in new:
                nm = k
            d.name = nm
            shown = str(r["Tên trên đồ thị"]).strip() if pd.notna(r["Tên trên đồ thị"]) else ""
            if shown and shown != nm:
                d.meta["display"] = shown
            else:
                d.meta.pop("display", None)
            d.meta["label"] = r["Nhãn"]
            d.meta["label_value"] = None if pd.isna(r["Giá trị nhãn"]) else float(r["Giá trị nhãn"])
            for col, mk in (("Khối lượng (mg)", "mass_mg"), ("Diện tích (cm²)", "area_cm2"),
                            ("Tốc độ quét (mV/s)", "scan_rate_mVs")):
                if pd.notna(r[col]):
                    d.meta[mk] = float(r[col])
                else:
                    d.meta.pop(mk, None)
            new[nm] = d
        st.session_state["datasets"] = new
        st.session_state["ws_ver"] += 1
        st.rerun()
    if bar.button("Xoá mục đã chọn", icon=":material/delete:", help="Xoá các hàng đã đánh dấu ở cột Chọn."):
        for k, (_, r) in zip(keys, ed.iterrows()):
            if r["Chọn"]:
                ds.pop(k, None)
        st.session_state["ws_ver"] += 1
        st.rerun()
    if bar.button("Xoá tất cả", icon=":material/delete_sweep:"):
        st.session_state["datasets"] = {}
        st.session_state["ws_ver"] += 1
        st.rerun()
    if bar.button("Thêm dữ liệu mẫu", icon=":material/science:"):
        common.load_demo()
        st.session_state["ws_ver"] += 1
        st.rerun()

    st.markdown("##### Xem chi tiết một bộ dữ liệu")
    sel = st.selectbox("Bộ dữ liệu", keys, key="ws_view")
    d = ds[sel]
    cc1, cc2 = st.columns([2, 1])
    with cc1:
        common.show_fig(_preview_fig(d.kind, [(sel, d.df)]), sel, key="ws_preview")
    with cc2:
        st.json({k: v for k, v in d.meta.items() if k != "true_params"}, expanded=False)
        st.dataframe(d.df.head(200), width="stretch", height=300)
        common.download_df(d.df, f"{sel}_chuan_hoa.csv", "Dữ liệu chuẩn hoá (CSV)", key="ws_dl",
                           help="Tải dữ liệu đã chuẩn hoá đơn vị (CSV)")
