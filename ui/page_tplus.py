import difflib
import re
import unicodedata

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as raw_st
from ui.i18n import L, st, tr

from echem import eis as eeis
from echem import transference as etp
from echem.plotting import BLUE, GREEN, RED, marker_px, series_colors, style_fig
from ui import common, layout
from ui.page_eis import nyquist_fig

NUMFMT = st.column_config.NumberColumn(format="%.4g")
MANUAL = "(nhập tay)"


@st.cache_data(show_spinner=False, max_entries=50, ttl=3600)
def _fit_sym(freq, zre, zim, expr, drop):
    """Fit of one spectrum: {parameter: value}, χ², number of inductive points (Z'' > 0) left out."""
    c = eeis.Circuit(expr)
    f = np.asarray(freq)
    z = np.asarray(zre) + 1j * np.asarray(zim)
    keep = eeis.capacitive_points(z) if drop else np.ones(len(f), dtype=bool)
    f, z = f[keep], z[keep]
    r = eeis.fit_circuit(c, f, z, eeis.initial_guess(c, f, z))
    return dict(zip(c.param_names, r["params"])), r["chi2"], int((~keep).sum())


BEFORE = ("truoc", "before", "initial", "bandau")
AFTER = ("sau", "after", "steady", "final")


def _plain(name: str) -> str:
    """Lower case, without accents."""
    out = unicodedata.normalize("NFD", name.lower().replace(chr(0x111), "d"))
    return "".join(ch for ch in out if not unicodedata.combining(ch))


def _stem(name: str) -> str:
    """What a file name says about the cell: the name without the words for the measurement itself."""
    out = _plain(name)
    for w in BEFORE + AFTER + ("peis", "eis", "chrono", "mau"):
        out = out.replace(w, " ")
    return " ".join(x for x in re.split(r"[^a-z0-9.]+", out) if x and x != "ca")


def pair_spectra(cas, eis, loose: bool):
    """Which impedance spectra belong to each current curve, from the file names: {ca: (before, after)}, None where
    nothing fits. Names holding "before" / "trước" or "after" / "sau" decide; loose=True: without such words the spectra
    are taken two by two in their order."""
    first = [e for e in eis if any(w in _plain(e) for w in BEFORE)]
    second = [e for e in eis if e not in first and any(w in _plain(e) for w in AFTER)]
    rest = [e for e in eis if e not in first and e not in second]
    if loose and not first and len(rest) == len(second):
        first = rest
    elif loose and not second and len(rest) == len(first):
        second = rest

    def assign(cands):
        """cands: groups of spectra; each curve gets the group whose names are closest to its own."""
        score = [(np.mean([difflib.SequenceMatcher(None, _stem(c), _stem(e)).ratio() for e in g]), -abs(i - j), c, j)
                 for i, c in enumerate(cas) for j, g in enumerate(cands)]
        out, used = {}, set()
        for _, _, c, j in sorted(score, key=lambda x: (-x[0], -x[1])):
            if c not in out and j not in used:
                out[c] = cands[j]
                used.add(j)
        return out

    if loose and not first and not second:
        two = assign([(x, y) for x, y in zip(rest[0::2], rest[1::2])])
        return {c: two.get(c, (None, None)) for c in cas}
    before, after = assign([(e,) for e in first]), assign([(e,) for e in second])
    return {c: (before.get(c, (None,))[0], after.get(c, (None,))[0]) for c in cas}


def _default_pairs(cas):
    """Spectra proposed for each current curve (dataset names): those of the example workspace for the example curve,
    else from the names of the user's spectra."""
    d = common.all_datasets()
    eis = [x.name for x in common.in_measurement_order(list(common.datasets("EIS").values()))]
    own = [e for e in eis if not common.is_demo(d[e])]
    if not own:
        role = {r: next((e for e in eis if r in (d[e].meta.get("default_for") or ())), None)
                for r in ("tplus_before", "tplus_after")}
        return {c: (role["tplus_before"], role["tplus_after"]) for c in cas}
    here = [e for e in own if d[e].meta.get("tool") == "tplus"]
    return pair_spectra(cas, here or own, loose=bool(here) or len(own) == 2 * len(cas))


def render():
    layout.tool_intro("tplus", require_data=False)
    with st.expander("Công thức và điều kiện áp dụng", icon=":material/function:", expanded=True):
        f1, f2 = st.columns([3, 2])
        with f1:
            st.markdown("**Bruce–Vincent** (có hiệu chỉnh lớp thụ động trên bề mặt điện cực):")
            st.latex(r"t_+ = \frac{I_{ss}\,(\Delta V - I_0R_0)}{I_0\,(\Delta V - I_{ss}R_{ss})}")
            st.markdown("- **ΔV**: hiệu thế phân cực\n"
                        "- **I₀**, **I_ss**: dòng ban đầu và dòng ổn định\n"
                        "- **R₀**, **R_ss**: điện trở bề mặt trước và sau phân cực (tổng của **cả hai** bề mặt)")
        with f2:
            st.markdown("**Điều kiện áp dụng**\n"
                        "- ΔV nhỏ, để dòng tỉ lệ tuyến tính với quá thế bề mặt.\n"
                        "- Điện giải loãng, gần lý tưởng; dòng I_ss đã thật sự ổn định.\n"
                        "- I₀ nên tính từ EIS: I₀ = ΔV/(R_b + R₀), vì dòng đo ở t → 0 bị lẫn dòng nạp lớp kép.\n"
                        "- Nếu bỏ qua bề mặt (R₀ = R_ss = 0), công thức trở về tỉ số của Evans: t⁺ = I_ss/I₀.")
    s = common.S()

    # ---------------- Step 1: EIS ----------------
    layout.step(2, L("Điện trở từ EIS trước / sau phân cực", "Resistances from EIS before / after polarization"),
                L("Chọn phổ hoặc nhập tay R₀, R_ss", "Pick the spectra or type R₀, R_ss"))
    cells = []
    if len(common.datasets("CA")) > 1:  # one current curve = one sample; all of them are compared on the same figures
        cells = common.pick_many("CA", L("Các mẫu (mỗi đường dòng–thời gian CA là một mẫu)",
                                         "Samples (each CA current–time curve is one sample)"), key="tp", role="tplus")
        if len(cells) > 1:
            _several(cells)
            return
    eis_opts = [MANUAL] + common.sort_by_label(list(common.datasets("EIS").keys()))
    c = st.columns(4)
    ca_names = [d.name for d in cells] or list(common.datasets("CA"))
    b_def, a_def = _default_pairs(ca_names[:1] or [""])[(ca_names[:1] or [""])[0]]
    common.follow_choice("tp_e0", eis_opts, b_def or MANUAL)
    common.follow_choice("tp_e1", eis_opts, a_def or MANUAL)
    e0 = c[0].selectbox("EIS trước phân cực", eis_opts, key="tp_e0")
    e1 = c[1].selectbox("EIS sau phân cực (trạng thái ổn định)", eis_opts, key="tp_e1")
    expr = c[2].selectbox("Mạch fit", ["R0-p(R1,CPE1)", "R0-p(R1,CPE1)-p(R2,CPE2)", "R0-p(R1,CPE1)-CPE2",
                                       "L0-R0-p(R1,CPE1)-p(R2,CPE2)"], key="tp_expr")
    drop = c[2].toggle(
        L("Bỏ điểm Z'' > 0", "Drop points with Z'' > 0"), value=True, key="tp_drop",
        help=L("Các điểm nằm trên trục thực (Z'' > 0) ở tần số rất cao chủ yếu do dây đo và thiết bị; mạch không có L "
               "không mô tả được chúng nên đường fit bị kéo lệch. Các điểm này vẫn hiện trên đồ thị.",
               "The points above the real axis (Z'' > 0) at very high frequency come mostly from the cables and the "
               "instrument; a circuit without L cannot describe them, so they pull the fit off. They are still shown "
               "in the plot."))
    circ = eeis.Circuit(expr)
    rnames = [n for n, k in zip(circ.param_names, circ.param_kinds) if k == "R"]
    rint_names = c[3].multiselect("Các R tạo thành R_bề mặt", rnames, default=[r for r in rnames if r != "R0"],
                                  key=f"tp_rint_{expr}")
    vals = {}
    items = []
    dropped = []
    for lab, name, col in (("trước", e0, BLUE), ("sau", e1, RED)):
        if name == MANUAL:
            continue
        ds = common.all_datasets()[name]
        f = ds.df["freq"].to_numpy(float)
        z = ds.df["z_re"].to_numpy(float) + 1j * ds.df["z_im"].to_numpy(float)
        p, chi2, n_drop = _fit_sym(tuple(f), tuple(z.real), tuple(z.imag), expr, drop)
        if n_drop:
            dropped.append(f"{n_drop} ({tr('EIS ' + lab)})")
        vals[lab] = (p["R0"] if "R0" in p else np.nan, sum(p[r] for r in rint_names))
        ff = np.geomspace(f.min(), f.max(), 300)
        items += [(f"EIS {lab}", f, z, "markers", col, None),
                  (f"Fit {lab}", ff, circ.impedance(list(p.values()), ff), "lines", col, None)]
    m = st.columns([2, 1])
    with m[1]:
        rb_def = vals.get("trước", (25.0, 0))[0]
        R0_def = vals.get("trước", (0, 300.0))[1]
        Rss_def = vals.get("sau", (0, 330.0))[1]
        # the suggested value is part of each key: a keyed number box keeps its old value when only `value` changes
        Rb = st.number_input("R_b – điện trở khối (Ω)", value=float(np.round(rb_def, 3)), min_value=0.0,
                             format="%.3f", key=f"tp_Rb_{e0}_{rb_def:.6g}")
        R0 = st.number_input("R₀ – điện trở bề mặt ban đầu (Ω)", value=float(np.round(R0_def, 3)), min_value=1e-9,
                             format="%.3f", key=f"tp_R0_{e0}_{R0_def:.6g}")
        Rss = st.number_input("R_ss – điện trở bề mặt sau phân cực (Ω)", value=float(np.round(Rss_def, 3)),
                              min_value=1e-9, format="%.3f", key=f"tp_Rss_{e1}_{Rss_def:.6g}")
        st.caption("Giá trị tự động lấy từ fit; có thể sửa tay. R_bề mặt là tổng điện trở của cả **hai** bề mặt.")
        if dropped:
            st.caption(L("Số điểm Z'' > 0 đã bỏ khi fit: {}.", "Points with Z'' > 0 left out of the fit: {}.")
                       .format(", ".join(dropped)))
    with m[0]:
        if items:
            common.show_fig(nyquist_fig(items, s), "tplus_eis", key="tp_nyq")
        else:
            st.info("Chọn phổ EIS trước/sau (hoặc nhập tay R ở bên phải).")

    # ---------------- Step 2: chronoamperometry ----------------
    layout.step(3, L("Dòng phân cực I₀ và I_ss", "Polarization current I₀ and I_ss"))
    ca_opts = [MANUAL] + list(common.datasets("CA").keys())
    c = st.columns(4)
    common.follow_choice("tp_ca", ca_opts, (ca_names or [MANUAL])[0])
    ca = c[0].selectbox("Đường dòng–thời gian (CA)", ca_opts, key="tp_ca")
    dv_def = common.all_datasets()[ca].meta.get("dV_mV", 10.0) if ca != MANUAL else 10.0
    dV = c[1].number_input("ΔV (mV)", value=float(dv_def), min_value=0.01, key=f"tp_dV_{ca}") * 1e-3
    i0_methods = ["ohm", "max", "extrap", "first", "manual"]
    # with R_b far below R₀, ΔV − I₀R₀ is a small difference of large numbers and I₀ = ΔV/(R_b + R₀) would leave t⁺
    # to R_b alone: the measured current is the better start
    rb_small = ca != MANUAL and Rb < 0.05 * (Rb + R0)
    i0m = c[2].selectbox("Cách lấy I₀", i0_methods, key=f"tp_i0m_{ca}_{rb_small}",
                        index=i0_methods.index("max") if rb_small else 0,
                         format_func=lambda x: {"ohm": "ΔV/(R_b + R₀) – tính từ EIS (khuyên dùng)",
                                                "max": "Cực đại đầu đường CA", "extrap": "Ngoại suy fit hàm mũ t=0",
                                                "first": "Điểm đầu tiên", "manual": "Nhập tay"}[x])
    issm = c[3].selectbox("Cách lấy I_ss", ["tail", "fit", "manual"], key="tp_issm",
                          format_func=lambda x: {"fit": "Tiệm cận fit hàm mũ", "tail": "Trung bình đoạn cuối",
                                                 "manual": "Nhập tay"}[x])
    ex = None
    if ca != MANUAL:
        ds = common.all_datasets()[ca]
        tail = st.slider("Đoạn cuối dùng để lấy trung bình (%)", 1, 50, 10, key="tp_tail") / 100
        ex = etp.extract_currents(ds.df["time"].to_numpy(), ds.df["current"].to_numpy(), tail)
    cands_i0 = {"ohm": etp.i0_from_ohm(dV, Rb, R0)}
    if ex:
        cands_i0.update({"max": ex["I0 (cực đại)"], "first": ex["I0 (điểm đầu)"],
                         "extrap": ex.get("I0 (ngoại suy t=0)", np.nan)})
    cands_iss = {}
    if ex:
        cands_iss = {"fit": ex.get("Iss (fit hàm mũ)", np.nan), "tail": ex["Iss (trung bình đuôi)"]}
    m = st.columns([2, 1])
    with m[1]:
        I0 = st.number_input("I₀ (µA)", value=float(np.round(cands_i0.get(i0m, 30e-6) * 1e6, 4))
                             if i0m != "manual" else 30.0, format="%.4f", key=f"tp_I0_{i0m}_{ca}_{dV}_{Rb}_{R0}",
                             disabled=i0m != "manual") * 1e-6
        Iss = st.number_input("I_ss (µA)", value=float(np.round(cands_iss.get(issm, 12e-6) * 1e6, 4))
                              if issm != "manual" else 12.0, format="%.4f", key=f"tp_Iss_{issm}_{ca}_{cands_iss.get(issm, 0):.6g}",
                              disabled=issm != "manual") * 1e-6
        if ex:
            st.dataframe(pd.DataFrame({"Đại lượng": ["I0 điểm đầu", "I0 cực đại", "I0 ngoại suy", "I0 = ΔV/(Rb+R0)",
                                                     "Iss trung bình đuôi", "Iss fit"],
                                       "µA": [ex["I0 (điểm đầu)"] * 1e6, ex["I0 (cực đại)"] * 1e6,
                                              ex.get("I0 (ngoại suy t=0)", np.nan) * 1e6, cands_i0["ohm"] * 1e6,
                                              ex["Iss (trung bình đuôi)"] * 1e6,
                                              ex.get("Iss (fit hàm mũ)", np.nan) * 1e6]}),
                         hide_index=True, width="stretch", column_config={"µA": NUMFMT})
    with m[0]:
        if ex:
            ds = common.all_datasets()[ca]
            t = ds.df["time"].to_numpy()
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=t, y=ds.df["current"] * 1e6, mode="lines", name="I(t)",
                                     line=dict(color="black", width=s["line_width"])))
            if "fit" in ex:
                fig.add_trace(go.Scatter(x=t, y=ex["fit"] * 1e6, mode="lines", name="Fit hàm mũ",
                                         line=dict(color=RED, dash="dash")))
            fig.add_hline(y=Iss * 1e6 * ex["sign"], line=dict(color=BLUE, dash="dot"),
                          annotation_text="I_ss", annotation_position="bottom right")
            fig.add_hline(y=I0 * 1e6 * ex["sign"], line=dict(color=GREEN, dash="dot"),
                          annotation_text="I₀", annotation_position="top right")
            style_fig(fig, common.time_title("s"), common.current_title("µA"), s, height=380)
            common.show_fig(fig, "tplus_ca", key="tp_ca_fig")
        else:
            st.info("Không có đường CA – nhập I₀ và I_ss bằng tay (chọn 'Nhập tay').")

    # ---------------- Step 3: result ----------------
    layout.step(4, L("Kết quả", "Result"))
    try:
        r = etp.compute_all(dV, I0, Iss, R0, Rss)
    except Exception as e:
        st.error(f"Không tính được: {e}")
        return
    t = r["t+ (Bruce-Vincent)"]
    m = st.columns(4)
    m[0].metric("t⁺ (Bruce–Vincent)", f"{t:.3f}")
    m[1].metric("I_ss/I₀ (Evans, chưa hiệu chỉnh bề mặt)", f"{r['Iss/I0 (Evans)']:.3f}")
    m[2].metric("I₀R₀ / I_ss·R_ss (mV)", f"{r['I0·R0 (mV)']:.2f} / {r['Iss·Rss (mV)']:.2f}",
                help="Phần hiệu thế rơi trên bề mặt điện cực lúc đầu / lúc ổn định.")
    m[3].metric("R bề mặt thay đổi", f"{r['ΔR bề mặt (%)']:+.1f} %", help="(R_ss − R₀)/R₀")
    rt = pd.DataFrame([r])
    st.dataframe(rt, hide_index=True, width="stretch", column_config={c: NUMFMT for c in rt.columns})
    common.download_df(rt, "tplus.csv", key="tp_dl")
    dv_mV = dV * 1e3
    if dV - I0 * R0 <= 0 or dV - Iss * Rss <= 0:
        st.error("ΔV phải lớn hơn I₀R₀ và I_ss·R_ss. Hãy kiểm tra lại R₀, R_ss (tổng của hai bề mặt, đơn vị Ω) "
                 "và các dòng.")
    elif not 0 < t < 1:
        st.warning("t⁺ nằm ngoài khoảng (0, 1). Hãy kiểm tra dòng ổn định (đã đủ thời gian phân cực chưa) "
                   "và các điện trở R₀, R_ss.")
    if dv_mV > 20:
        st.warning(f"ΔV = {dv_mV:g} mV khá lớn. Phương pháp Bruce–Vincent giả thiết ΔV nhỏ (thường 10 mV) để "
                   "dòng tỉ lệ tuyến tính với quá thế bề mặt; ΔV lớn thường làm t⁺ sai lệch.")
    if rb_small:
        t_ohm = etp.bruce_vincent(dV, cands_i0["ohm"], Iss, R0, Rss)
        t_ca = etp.bruce_vincent(dV, cands_i0["max"], Iss, R0, Rss)
        st.warning(L("R_b chỉ bằng {:.2g} % của R_b + R₀: gần như toàn bộ ΔV rơi trên bề mặt điện cực, nên t⁺ rất nhạy "
                     "với sai số nhỏ của ΔV, I₀, R₀ và R_ss. Với I₀ đo được, t⁺ = {:.3f}; với I₀ = ΔV/(R_b + R₀), "
                     "t⁺ = {:.3f}.",
                     "R_b is only {:.2g} % of R_b + R₀: nearly all of ΔV drops at the electrode surfaces, so t⁺ is very "
                     "sensitive to small errors in ΔV, I₀, R₀ and R_ss. With the measured I₀, t⁺ = {:.3f}; with "
                     "I₀ = ΔV/(R_b + R₀), t⁺ = {:.3f}.").format(Rb / (Rb + R0) * 100, t_ca, t_ohm))
    elif i0m in ("max", "first", "extrap"):
        st.caption(f"I₀ đo trực tiếp có thể bị lẫn dòng nạp lớp kép và phụ thuộc tốc độ lấy mẫu của máy đo. "
                   f"Để so sánh: I₀ = ΔV/(R_b + R₀) = {cands_i0['ohm'] * 1e6:.3f} µA.")


# --------------------------------------------------------------------------------------
# Several samples
# --------------------------------------------------------------------------------------
def _several(cells):
    """Several current curves (one per sample): the same three steps, all samples on the same figures."""
    s = common.S()
    d = common.all_datasets()
    names = [x.name for x in cells]
    cols = dict(zip(names, series_colors(len(names), s)))
    sample = L("Mẫu", "Sample")
    c = st.columns(3)
    expr = c[0].selectbox("Mạch fit", ["R0-p(R1,CPE1)", "R0-p(R1,CPE1)-p(R2,CPE2)", "R0-p(R1,CPE1)-CPE2",
                                       "L0-R0-p(R1,CPE1)-p(R2,CPE2)"], key="tpm_expr")
    circ = eeis.Circuit(expr)
    rnames = [n for n, k in zip(circ.param_names, circ.param_kinds) if k == "R"]
    rint = c[1].multiselect("Các R tạo thành R_bề mặt", rnames, default=[r for r in rnames if r != "R0"],
                            key=f"tpm_rint_{expr}")
    drop = c[2].toggle(L("Bỏ điểm Z'' > 0", "Drop points with Z'' > 0"), value=True, key="tpm_drop")

    # ---- which spectra belong to which sample ----
    st.caption(L("Kiểm tra EIS trước / sau và ΔV của từng mẫu (ghép tự động theo tên file; bấm vào ô để đổi):",
                 "Check the EIS before / after and ΔV of each sample (matched by the file names; click a cell to "
                 "change it):"))
    eis_names = common.sort_by_label(list(common.datasets("EIS")))
    pairs = _default_pairs(names)
    cb, ca_, cv = L("EIS trước", "EIS before"), L("EIS sau", "EIS after"), "ΔV (mV)"
    base = pd.DataFrame({sample: names, cb: [pairs[n][0] for n in names], ca_: [pairs[n][1] for n in names],
                         cv: [float(d[n].meta.get("dV_mV") or 10.0) for n in names]})
    key = hash((tuple(names), tuple(eis_names), tuple(base[cb]), tuple(base[ca_]), tuple(base[cv])))
    conf = {x: raw_st.column_config.SelectboxColumn(options=eis_names) for x in (cb, ca_)}
    conf[cv] = raw_st.column_config.NumberColumn(format="%.4g", min_value=0.001)
    pick = raw_st.data_editor(base, hide_index=True, disabled=[sample], width="stretch", column_config=conf,
                              key=f"tpm_pairs_{key}")
    dV = {n: (float(v) if pd.notna(v) else 10.0) * 1e-3 for n, v in zip(names, pick[cv])}

    rows, items, marks = [], [], []
    with st.spinner("Đang fit..."):
        for n, e0, e1 in zip(names, pick[cb], pick[ca_]):
            r = {sample: n, "R_b (Ω)": np.nan, "R₀ (Ω)": np.nan, "R_ss (Ω)": np.nan}
            for e, after in ((e0, False), (e1, True)):
                if not isinstance(e, str) or e not in d:
                    continue
                f = d[e].df["freq"].to_numpy(float)
                z = d[e].df["z_re"].to_numpy(float) + 1j * d[e].df["z_im"].to_numpy(float)
                p, _, _ = _fit_sym(tuple(f), tuple(z.real), tuple(z.imag), expr, drop)
                if after:
                    r["R_ss (Ω)"] = sum(p[x] for x in rint)
                else:
                    r["R_b (Ω)"], r["R₀ (Ω)"] = p.get("R0", np.nan), sum(p[x] for x in rint)
                ff = np.geomspace(f.min(), f.max(), 300)
                lab = f"{n} – {ca_ if after else cb}"
                items += [(lab, f, z, "markers", cols[n], None),
                          (f"Fit – {lab}", ff, circ.impedance(list(p.values()), ff), "lines", cols[n],
                           "dash" if after else None)]
                marks.append(after)
            rows.append(r)
    m = st.columns([3, 2])
    with m[0]:
        if items:
            fig = nyquist_fig(items, s)
            for k, after in enumerate(marks):
                pts, fit = fig.data[2 * k], fig.data[2 * k + 1]
                pts.marker.symbol = "circle-open" if after else "circle"
                pts.legendgroup = fit.legendgroup = pts.name
                fit.showlegend = False
            common.show_fig(fig, "tplus_eis", key="tpm_nyq")
        else:
            st.info(L("Chưa có phổ EIS nào được ghép với các mẫu. Tải phổ EIS trước / sau lên, hoặc nhập điện trở vào "
                      "bảng bên phải.", "No EIS spectrum is matched with the samples yet. Upload the spectra before / "
                                        "after, or type the resistances in the table on the right."))
    with m[1]:
        st.markdown("**" + L("Điện trở của từng mẫu (có thể sửa)", "Resistances of each sample (editable)") + "**")
        res = _editor(rows, sample, "tpm_R", "%.3f")
        st.caption("Giá trị tự động lấy từ fit; có thể sửa tay. R_bề mặt là tổng điện trở của cả **hai** bề mặt.")

    # ---- currents ----
    layout.step(3, L("Dòng phân cực I₀ và I_ss", "Polarization current I₀ and I_ss"))
    small = any(r["R_b (Ω)"] < 0.05 * (r["R_b (Ω)"] + r["R₀ (Ω)"]) for _, r in res.iterrows())
    known = all(np.isfinite(r["R_b (Ω)"]) and np.isfinite(r["R₀ (Ω)"]) for _, r in res.iterrows())
    c = st.columns(3)
    opts = ["ohm", "max", "extrap", "first"]
    i0m = c[0].selectbox("Cách lấy I₀", opts, index=0 if known and not small else 1, key=f"tpm_i0m_{known}_{small}",
                         format_func=lambda x: {"ohm": "ΔV/(R_b + R₀) – tính từ EIS (khuyên dùng)",
                                                "max": "Cực đại đầu đường CA", "extrap": "Ngoại suy fit hàm mũ t=0",
                                                "first": "Điểm đầu tiên"}[x])
    issm = c[1].selectbox("Cách lấy I_ss", ["tail", "fit"], key="tpm_issm",
                          format_func=lambda x: {"fit": "Tiệm cận fit hàm mũ", "tail": "Trung bình đoạn cuối"}[x])
    tail = c[2].slider("Đoạn cuối dùng để lấy trung bình (%)", 1, 50, 10, key="tpm_tail") / 100
    rows, sign = [], {}
    for n, (_, r) in zip(names, res.iterrows()):
        ex = _currents(tuple(d[n].df["time"]), tuple(d[n].df["current"]), tail)
        sign[n] = ex["sign"]
        if i0m == "ohm":
            i0 = etp.i0_from_ohm(dV[n], r["R_b (Ω)"], r["R₀ (Ω)"])
        else:
            i0 = ex.get({"max": "I0 (cực đại)", "extrap": "I0 (ngoại suy t=0)", "first": "I0 (điểm đầu)"}[i0m], np.nan)
        iss = ex.get("Iss (fit hàm mũ)" if issm == "fit" else "Iss (trung bình đuôi)", np.nan)
        rows.append({sample: n, "I₀ (µA)": i0 * 1e6, "I_ss (µA)": iss * 1e6})
    m = st.columns([3, 2])
    with m[1]:
        st.markdown("**" + L("Dòng của từng mẫu (có thể sửa)", "Currents of each sample (editable)") + "**")
        cur = _editor(rows, sample, "tpm_I", "%.4g")
    with m[0]:
        fig = go.Figure()
        for n, (_, r) in zip(names, cur.iterrows()):
            t = d[n].df["time"].to_numpy(float)
            fig.add_trace(go.Scatter(x=t, y=d[n].df["current"] * 1e6, mode="lines", name=n, legendgroup=n,
                                     line=dict(color=cols[n], width=s["line_width"])))
            fig.add_trace(go.Scatter(x=[t[0], t[-1]], y=[r["I₀ (µA)"] * sign[n], r["I_ss (µA)"] * sign[n]],
                                     mode="markers", name=f"I₀, I_ss – {n}", legendgroup=n, showlegend=False,
                                     marker=dict(color=cols[n], size=marker_px(s, 3), symbol="diamond",
                                                 line=dict(color="black", width=1))))
        style_fig(fig, common.time_title("s"), common.current_title("µA"), s, height=420)
        common.show_fig(fig, "tplus_ca", key="tpm_ca_fig")
        st.caption(L("Hình thoi: I₀ (đầu) và I_ss (cuối) của từng mẫu.", "Diamonds: I₀ (start) and I_ss (end) of each "
                                                                         "sample."))

    # ---- result ----
    layout.step(4, L("Kết quả", "Result"))
    out, bad = [], []
    for (_, r), (_, i), n in zip(res.iterrows(), cur.iterrows(), names):
        vals = [r["R₀ (Ω)"], r["R_ss (Ω)"], i["I₀ (µA)"], i["I_ss (µA)"]]
        if not all(np.isfinite(v) for v in vals) or vals[2] == 0:
            bad.append(n)
            continue
        out.append({sample: n, **etp.compute_all(dV[n], vals[2] * 1e-6, vals[3] * 1e-6, vals[0], vals[1])})
    if bad:
        st.warning(L("Chưa đủ số liệu (điện trở hoặc dòng) để tính t⁺ của: {}.",
                     "Not enough data (resistances or currents) to calculate t⁺ of: {}.").format(", ".join(bad)))
    if not out:
        return
    tab = pd.DataFrame(out)
    tp = tab["t+ (Bruce-Vincent)"]
    m = st.columns([2, 3])
    with m[0]:
        fig = go.Figure()
        for nm, col, color in (("t⁺ (Bruce–Vincent)", "t+ (Bruce-Vincent)", BLUE),
                               ("I_ss/I₀ (Evans)", "Iss/I0 (Evans)", "#c7c7c7")):
            fig.add_trace(go.Bar(x=tab[sample], y=tab[col], name=nm, marker_color=color,
                                 text=[f"{v:.3f}" for v in tab[col]], textposition="outside"))
        fig.update_layout(barmode="group")
        style_fig(fig, None, "<i>t</i><sup>+</sup>", s, height=400)
        top = float(np.nanmax(tab[["t+ (Bruce-Vincent)", "Iss/I0 (Evans)"]].to_numpy(float)))
        if 0 < top <= 1.5 and tp.min() >= 0:
            fig.update_yaxes(range=[0, top * 1.15])  # room for the numbers above the bars
        common.show_fig(fig, "tplus_compare", key="tpm_bar")
    with m[1]:
        st.dataframe(tab, hide_index=True, width="stretch", column_config={x: NUMFMT for x in tab.columns[1:]})
        common.download_df(tab, "tplus.csv", key="tpm_dl")
        odd = [n for n, v in zip(tab[sample], tp) if not 0 < v < 1]
        if odd:
            st.warning("**" + ", ".join(odd) + "**: " + tr(
                "t⁺ nằm ngoài khoảng (0, 1). Hãy kiểm tra dòng ổn định (đã đủ thời gian phân cực chưa) và các điện trở "
                "R₀, R_ss."))
        big = [n for n in tab[sample] if dV[n] > 0.02]
        if big:
            st.warning(L("ΔV của {} lớn hơn 20 mV. Phương pháp Bruce–Vincent giả thiết ΔV nhỏ (thường 10 mV).",
                         "ΔV of {} is above 20 mV. The Bruce–Vincent method assumes a small ΔV (usually 10 mV).")
                       .format(", ".join(big)))


@st.cache_data(show_spinner=False, max_entries=50, ttl=3600)
def _currents(t, i, tail):
    return etp.extract_currents(np.asarray(t), np.asarray(i), tail)


def _editor(rows, first: str, key: str, fmt: str):
    """Editable table of numbers, one row per sample. It starts again when the calculated values change."""
    base = pd.DataFrame(rows)
    sig = hash(tuple(str(x) for x in base.to_numpy().ravel()))
    return raw_st.data_editor(base, hide_index=True, disabled=[first], width="stretch", key=f"{key}_{sig}",
                              column_config={c: raw_st.column_config.NumberColumn(format=fmt)
                                             for c in base.columns if c != first})
