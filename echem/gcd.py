"""Galvanostatic charge-discharge: segmentation, capacity, efficiency, energy."""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

STATE_NAME = {1: "Sạc", -1: "Xả", 0: "Nghỉ"}


def segment_gcd(df: pd.DataFrame, pos_is_charge: bool = True, thr_frac: float = 0.005,
                use_capacity_col: bool = False, use_cycle_col: bool = True, min_points: int = 3) -> pd.DataFrame:
    """Add columns: state (+1 charge, -1 discharge, 0 rest), seg, cycle_auto, q_mAh (within segment)."""
    from scipy.integrate import cumulative_trapezoid
    d = df.copy().reset_index(drop=True)
    I = d["current"].to_numpy(float) * (1 if pos_is_charge else -1)
    thr = thr_frac * np.nanmax(np.abs(I)) if np.nanmax(np.abs(I)) > 0 else 0
    state = np.where(I > thr, 1, np.where(I < -thr, -1, 0))
    # remove very short glitches
    seg = np.r_[0, np.cumsum(np.diff(state) != 0)]
    counts = np.bincount(seg)
    short = counts[seg] < min_points
    if short.any():
        s2 = state.copy()
        for k in np.flatnonzero(short):
            s2[k] = s2[k - 1] if k > 0 else s2[k]
        state = s2
        seg = np.r_[0, np.cumsum(np.diff(state) != 0)]
    d["state"] = state
    d["seg"] = seg
    t = d["time"].to_numpy(float)
    q = np.zeros(len(d))
    has_cap = use_capacity_col and "capacity" in d and d["capacity"].notna().any()
    for s in np.unique(seg):
        m = seg == s
        idx = np.flatnonzero(m)
        if has_cap:
            c = d["capacity"].to_numpy(float)[idx]
            q[idx] = np.abs(c - c[0])
        else:
            q[idx] = np.abs(cumulative_trapezoid(np.abs(I[idx]), t[idx], initial=0)) / 3.6  # A·s -> mAh
    d["q_mAh"] = q
    # cycles
    if use_cycle_col and "cycle" in d and d["cycle"].notna().any():
        d["cycle_auto"] = d["cycle"].astype("float").ffill().bfill().astype(int)
        cmin = d["cycle_auto"].min()
        if cmin == 0:
            d["cycle_auto"] += 1
    else:
        seg_states = d.groupby("seg")["state"].first()
        active = seg_states[seg_states != 0]
        cyc_of_seg = {}
        if len(active):
            first_type = active.iloc[0]
            cyc = 0
            for s, st in seg_states.items():
                if st == first_type:
                    cyc += 1
                cyc_of_seg[s] = max(cyc, 1)
        d["cycle_auto"] = d["seg"].map(cyc_of_seg).fillna(1).astype(int)
    return d


def segments_table(d: pd.DataFrame, mass_mg: Optional[float] = None) -> pd.DataFrame:
    rows = []
    for s, g in d.groupby("seg"):
        st = int(g["state"].iloc[0])
        t = g["time"].to_numpy(float)
        V = g["voltage"].to_numpy(float)
        I = g["current"].to_numpy(float)
        q = g["q_mAh"].to_numpy(float)
        dt = t[-1] - t[0] if len(t) > 1 else 0
        energy = float(np.abs(np.sum(0.5 * (V[1:] + V[:-1]) * np.diff(q)))) if len(q) > 1 else 0.0  # mWh
        Q = float(q[-1]) if len(q) else 0
        rows.append({"seg": s, "cycle": int(g["cycle_auto"].iloc[0]), "state": st, "Loại": STATE_NAME[st],
                     "Bắt đầu (s)": t[0], "Thời lượng (s)": dt, "I trung bình (mA)": np.mean(I) * 1e3,
                     "Q (mAh)": Q, "E (mWh)": energy, "V trung bình (V)": energy / Q if Q > 0 else np.nan,
                     "V đầu (V)": V[0], "V cuối (V)": V[-1], "n_points": len(g)})
    out = pd.DataFrame(rows)
    if mass_mg and mass_mg > 0 and len(out):
        out["Q (mAh/g)"] = out["Q (mAh)"] / (mass_mg * 1e-3)
        out["E (Wh/kg)"] = out["E (mWh)"] / (mass_mg * 1e-3)
    return out


def cycle_summary(seg_tab: pd.DataFrame, mass_mg: Optional[float] = None, area_cm2: Optional[float] = None,
                  ref_cycle: int = 1, d: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """One row per cycle: Q_charge, Q_discharge, CE, energy efficiency, retention, IR drop."""
    act = seg_tab[seg_tab["state"] != 0]
    rows = []
    first_type = int(act["state"].iloc[0]) if len(act) else 1
    for cyc, g in act.groupby("cycle"):
        ch = g[g["state"] == 1]
        dc = g[g["state"] == -1]
        qc, qd = ch["Q (mAh)"].sum(), dc["Q (mAh)"].sum()
        ec, ed = ch["E (mWh)"].sum(), dc["E (mWh)"].sum()
        r = {"Chu kỳ": int(cyc), "Q sạc (mAh)": qc, "Q xả (mAh)": qd,
             "I sạc (mA)": ch["I trung bình (mA)"].mean() if len(ch) else np.nan,
             "I xả (mA)": dc["I trung bình (mA)"].mean() if len(dc) else np.nan,
             "E sạc (mWh)": ec, "E xả (mWh)": ed,
             "V sạc TB (V)": ec / qc if qc > 0 else np.nan, "V xả TB (V)": ed / qd if qd > 0 else np.nan}
        if qc > 0 and qd > 0:
            # CE = second half-cycle / first half-cycle (cathode: Qdis/Qch; anode half-cell: Qch/Qdis)
            r["CE (%)"] = (qd / qc if first_type == 1 else qc / qd) * 100
            r["Hiệu suất năng lượng (%)"] = (ed / ec if first_type == 1 else ec / ed) * 100 if ec > 0 and ed > 0 \
                else np.nan
        else:
            r["CE (%)"] = np.nan
            r["Hiệu suất năng lượng (%)"] = np.nan
        r["ΔV trễ (V)"] = r["V sạc TB (V)"] - r["V xả TB (V)"]
        rows.append(r)
    out = pd.DataFrame(rows)
    if not len(out):
        return out
    if mass_mg and mass_mg > 0:
        g = mass_mg * 1e-3
        out["Q sạc (mAh/g)"] = out["Q sạc (mAh)"] / g
        out["Q xả (mAh/g)"] = out["Q xả (mAh)"] / g
        out["E xả (Wh/kg)"] = out["E xả (mWh)"] / g
    if area_cm2 and area_cm2 > 0:
        out["Q xả (mAh/cm²)"] = out["Q xả (mAh)"] / area_cm2
    main = "Q xả (mAh)" if first_type == 1 else "Q sạc (mAh)"
    ref = out.loc[out["Chu kỳ"] == ref_cycle, main]
    if len(ref) and ref.iloc[0] > 0:
        out["Duy trì dung lượng (%)"] = out[main] / ref.iloc[0] * 100
    if d is not None:
        out["IR drop (mV)"] = out["Chu kỳ"].map(ir_drop_by_cycle(d))
    return out


def ir_drop_by_cycle(d: pd.DataFrame) -> Dict[int, float]:
    """Voltage jump at the start of each discharge (or the first active step) of a cycle, in mV."""
    out = {}
    starts = d.groupby("seg").head(1)
    prev_end = d.groupby("seg").tail(1).set_index("seg")
    for _, row in starts.iterrows():
        s = int(row["seg"])
        if row["state"] == 0 or s == 0:
            continue
        pv = prev_end.loc[s - 1, "voltage"]
        cyc = int(row["cycle_auto"])
        if row["state"] == -1 or cyc not in out:
            out[cyc] = abs(row["voltage"] - pv) * 1e3
    return out


def get_curve(d: pd.DataFrame, cycle: int, state: int, mass_mg: Optional[float] = None,
              area_cm2: Optional[float] = None, norm: str = "none"):
    """Q (normalised as requested) and V for a given cycle and state (+1/-1)."""
    g = d[(d["cycle_auto"] == cycle) & (d["state"] == state)]
    if g.empty:
        return None, None
    # concatenate segments of the same type within a cycle (e.g. CC + CV split by a short rest)
    q_all, v_all, off = [], [], 0.0
    for _, gs in g.groupby("seg"):
        q_all.append(gs["q_mAh"].to_numpy() + off)
        v_all.append(gs["voltage"].to_numpy())
        off = q_all[-1][-1]
    q = np.concatenate(q_all)
    v = np.concatenate(v_all)
    if norm == "mass" and mass_mg:
        q = q / (mass_mg * 1e-3)
    elif norm == "area" and area_cm2:
        q = q / area_cm2
    return q, v


def capacity_unit(norm: str) -> str:
    return {"mass": "mAh g⁻¹", "area": "mAh cm⁻²"}.get(norm, "mAh")
