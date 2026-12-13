import numpy as np
import pandas as pd
import plotly.graph_objects as go
from ui.i18n import L, st

from echem import lsv as elsv
from echem.plotting import marker_px, series_colors, style_fig
from ui import common, layout

NUMFMT = st.column_config.NumberColumn(format="%.4g")


def render():
    if not layout.tool_intro("lsv"):
        return
    layout.step(2, L("Cửa sổ ổn định điện hoá", "Electrochemical stability window"),
                L("Ngưỡng mật độ dòng hoặc giao điểm tiếp tuyến", "Current-density threshold or tangent crossing"))
    _tab_esw()


def _area(ds):
    return float(ds.meta.get("area_cm2") or 1.0)


def _rise_window(sel):
    """Potential range where the current rises steeply: from 10 to 50 % of its maximum (first time it gets there)."""
    lo, hi = [], []
    for d in sel:
        E, j = d.df["potential"].to_numpy(float), np.abs(d.df["current"].to_numpy(float))
        E10, E50 = (E[np.argmax(j >= f * np.nanmax(j))] for f in (0.1, 0.5))
        lo.append(min(E10, E50))
        hi.append(max(E10, E50))
    return float(min(lo)), float(max(hi))


def _tab_esw():
    s = common.S()
    sel = common.pick_many("LSV", key="esw", role="lsv", avoid=("tafel",))
    if not sel:
        return
    c = st.columns(4)
    direction = c[0].radio("Hướng quét", ["anodic", "cathodic"], horizontal=True, key="esw_dir",
                           format_func=lambda x: {"anodic": "Anot (oxy hoá)", "cathodic": "Catot (khử)"}[x])
    thr = c[1].number_input("Ngưỡng mật độ dòng (mA/cm²)", value=0.01, min_value=0.0, format="%.4f", key="esw_thr")
    logy = c[2].toggle("Trục y log |j|", key="esw_log")
    tang = c[3].toggle(L("Thêm phương pháp tiếp tuyến", "Add the tangent method"), key="esw_tan")
    cols = series_colors(len(sel), s)
    fig = go.Figure()
    rows = []
    for k, d in enumerate(sel):
        E = d.df["potential"].to_numpy()
        j = d.df["current"].to_numpy() / _area(d) * 1e3
        y = np.abs(j) if logy else j
        fig.add_trace(go.Scatter(x=E, y=y, mode="lines", name=d.name, line=dict(color=cols[k], width=s["line_width"])))
        Eon = elsv.onset_threshold(E, j, thr, direction)
        rows.append({"Bộ dữ liệu": d.name, f"E onset @ {thr:g} mA/cm² (V)": Eon})
        if np.isfinite(Eon):
            fig.add_trace(go.Scatter(x=[Eon], y=[thr if direction == "anodic" else (thr if logy else -thr)],
                                     mode="markers", showlegend=False,
                                     marker=dict(color=cols[k], size=marker_px(s, 6), symbol="star",
                                                 line=dict(color="black", width=1))))
    if tang:
        rise0 = _rise_window(sel)
        emin = min(float(d.df["potential"].min()) for d in sel)
        emax = max(float(d.df["potential"].max()) for d in sel)
        t = st.columns(2)
        rk = f"{emin:.6g}_{emax:.6g}"
        br = t[0].slider("Vùng nền (baseline) (V)", emin, emax, (emin, max(min(emin + 0.4 * (emax - emin), rise0[0] - 0.1), emin)), 0.01,
                         key=f"esw_base_{rk}")
        rr = t[1].slider("Vùng dòng tăng mạnh (V)", emin, emax, rise0, 0.01,
                         key=f"esw_rise_{rk}")
        many = len(sel) > 1
        for k, d in enumerate(sel):
            E = d.df["potential"].to_numpy()
            r = elsv.onset_tangent(E, d.df["current"].to_numpy() / _area(d) * 1e3, br, rr)
            if not np.isfinite(r["E_onset"]):
                continue
            xx = np.linspace(float(E.min()), float(E.max()), 100)
            a1, b1 = r["base"]
            a2, b2 = r["rise"]
            for nm, y in ((L("Tiếp tuyến nền", "Baseline tangent"), a1 * xx + b1),
                          (L("Tiếp tuyến dốc", "Rise tangent"), a2 * xx + b2)):
                fig.add_trace(go.Scatter(x=xx, y=np.abs(y) if logy else y, mode="lines", showlegend=not many,
                                         name=f"{nm} – {d.name}" if many else nm,
                                         line=dict(dash="dot", color=cols[k] if many else None)))
            rows[k]["E onset tiếp tuyến (V)"] = r["E_onset"]
    style_fig(fig, common.potential_title(), "|<i>j</i>| (mA cm⁻²)" if logy else common.current_title("mA/cm²"), s)
    if logy:
        fig.update_yaxes(type="log")
    elif tang:
        jmax = max(np.nanmax(np.abs(d.df["current"].to_numpy() / _area(d) * 1e3)) for d in sel)
        fig.update_yaxes(range=[-0.05 * jmax, 1.05 * jmax] if direction == "anodic" else [-1.05 * jmax, 0.05 * jmax])
    g1, g2 = st.columns([3, 1])
    with g1:
        common.show_fig(fig, "lsv_esw", key="esw_fig")
    with g2:
        tab = pd.DataFrame(rows)
        st.dataframe(tab, hide_index=True, width="stretch", column_config={c: NUMFMT for c in tab.columns[1:]})
        common.download_df(tab, "esw.csv", key="esw_dl")
        st.caption("Ngưỡng hay dùng: 0.01–0.1 mA/cm². Nên báo cáo kèm tốc độ quét và điện cực làm việc.")
