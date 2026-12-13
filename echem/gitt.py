"""Galvanostatic intermittent titration technique (Weppner & Huggins, 1977).

    D = 4/(π τ) · (L)² · (ΔEs/ΔEt)²       valid for τ << L²/D
with L = m_B·V_M/(M_B·S)  (or the electrode thickness).
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd


def detect_pulses(df: pd.DataFrame, thr_frac: float = 0.02, min_points: int = 3) -> pd.DataFrame:
    """Label each point: state +1/-1 (pulse, sign of I) or 0 (relaxation); seg id."""
    d = df.copy().reset_index(drop=True)
    I = d["current"].to_numpy(float)
    thr = thr_frac * np.nanmax(np.abs(I))
    state = np.where(I > thr, 1, np.where(I < -thr, -1, 0))
    seg = np.r_[0, np.cumsum(np.diff(state) != 0)]
    counts = np.bincount(seg)
    if (counts < min_points).any():
        for k in np.flatnonzero(counts[seg] < min_points):
            if k > 0:
                state[k] = state[k - 1]
        seg = np.r_[0, np.cumsum(np.diff(state) != 0)]
    d["state"] = state
    d["seg"] = seg
    return d


def analyze_gitt(d: pd.DataFrame, L_cm: float, mass_mg: Optional[float] = None, method: str = "endpoints",
                 sqrt_window: tuple = (0.1, 1.0), ir_points: int = 1, min_pulse_s: float = 0.0) -> pd.DataFrame:
    """One row per pulse (+ following relaxation).

    method: 'endpoints' -> ΔEt = E2 - E1 ; 'sqrt' -> ΔEt from the linear E vs √t fit (slope·√τ)
    """
    rows = []
    segs = d.groupby("seg")
    seg_ids = sorted(d["seg"].unique())
    info = {s: (int(g["state"].iloc[0]), g.index.min(), g.index.max()) for s, g in segs}
    t_all = d["time"].to_numpy(float)
    V_all = d["voltage"].to_numpy(float)
    I_all = d["current"].to_numpy(float)
    q_cum = 0.0
    for k, s in enumerate(seg_ids):
        st, i0, i1 = info[s]
        if st == 0:
            continue
        tau = t_all[i1] - t_all[i0]
        if tau <= min_pulse_s or i1 - i0 < 3:
            continue
        # previous relaxation end (E0) and next relaxation end (E3)
        E0 = V_all[i0 - 1] if i0 > 0 else V_all[i0]
        nxt = seg_ids[k + 1] if k + 1 < len(seg_ids) else None
        if nxt is None or info[nxt][0] != 0:
            continue
        _, r0, r1 = info[nxt]
        E3 = V_all[r1]
        E1 = V_all[min(i0 + ir_points - 1, i1)]
        E2 = V_all[i1]
        Imean = float(np.mean(I_all[i0:i1 + 1]))
        dEs = E3 - E0
        if method == "sqrt":
            tt = t_all[i0:i1 + 1] - t_all[i0]
            m = (tt >= sqrt_window[0] * tau) & (tt <= sqrt_window[1] * tau)
            if m.sum() >= 3:
                slope, icpt = np.polyfit(np.sqrt(tt[m]), V_all[i0:i1 + 1][m], 1)
                dEt = slope * np.sqrt(tau)
            else:
                dEt = E2 - E1
        else:
            dEt = E2 - E1
        D = 4 / (np.pi * tau) * L_cm ** 2 * (dEs / dEt) ** 2 if dEt != 0 else np.nan
        dq = abs(Imean) * tau / 3.6  # mAh
        q_cum += dq * np.sign(Imean)
        r = {"Xung": len(rows) + 1, "Hướng": "Sạc (I>0)" if st > 0 else "Xả (I<0)", "t bắt đầu (s)": t_all[i0],
             "τ (s)": tau, "I (mA)": Imean * 1e3, "E0 (V)": E0, "E1 (V)": E1, "E2 (V)": E2, "E3 (V)": E3,
             "ΔEs (mV)": dEs * 1e3, "ΔEt (mV)": dEt * 1e3, "D (cm²/s)": D,
             "IR drop (mV)": (E1 - E0) * 1e3, "R_IR (Ω)": abs(E1 - E0) / abs(Imean) if Imean else np.nan,
             "η = E2−E3 (mV)": (E2 - E3) * 1e3,
             "R_pol (Ω)": abs(E2 - E3) / abs(Imean) if Imean else np.nan,
             "Q tích luỹ (mAh)": q_cum,
             "L²/(Dτ)": L_cm ** 2 / (D * tau) if D and np.isfinite(D) and D > 0 else np.nan}
        if mass_mg:
            r["Q tích luỹ (mAh/g)"] = q_cum / (mass_mg * 1e-3)
        rows.append(r)
    return pd.DataFrame(rows)


def effective_length(mass_g: float, molar_mass: float, molar_volume: float, area_cm2: float) -> float:
    """L = m_B V_M / (M_B S)  [cm]"""
    return mass_g * molar_volume / (molar_mass * area_cm2)
