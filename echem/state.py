"""Battery states from galvanostatic and pulse data.

- State of charge (SoC) and state of energy (SoE) by Coulomb and energy counting from a known initial state;
- initial SoC and SoE from an open-circuit voltage (OCV) reference: the pseudo-OCV of a slow discharge, or the
  relaxed voltages of an HPPC test;
- state of health (SoH) over cycles from the discharge capacity, the discharge energy and the DC resistance, with the
  cycle at which an end-of-life threshold is reached;
- HPPC pulses: ohmic resistance R0, resistance after a set time, discharge and charge power, OCV points.

Definitions follow S. Ha, G. Pozzato, S. Onori, J. Solid State Electrochem. 28 (2024) 1131 (Modules 1–4) and the
DOE/INL battery test manuals. Sign convention of the app: current > 0 charges the cell (segment_gcd's pos_is_charge).
Units: time s, current A, voltage V, capacity mAh, energy mWh, resistance Ω, power W.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------------------
# SoC and SoE by counting
# --------------------------------------------------------------------------------------
def throughput(t, current, voltage, thr_frac: float = 0.005) -> Tuple[np.ndarray, np.ndarray]:
    """Charge (mAh) and energy (mWh) put into the cell since the first point, by trapezoidal integration (charge > 0).

    An interval whose two points belong to different steps (charge, discharge or rest, by the sign of the current
    above thr_frac·max|I|) adds nothing: the current changed at an unknown moment inside it. Integrating within the
    steps only gives the same capacities as the step table of the GCD page (and as Q_dis of a capacity test)."""
    t = np.asarray(t, float)
    i = np.asarray(current, float)
    v = np.asarray(voltage, float)
    thr = thr_frac * np.nanmax(np.abs(i)) if len(i) and np.nanmax(np.abs(i)) > 0 else 0.0
    cls = np.where(i > thr, 1, np.where(i < -thr, -1, 0))
    same = cls[1:] == cls[:-1]
    dt = np.diff(t)
    dq = np.where(same, 0.5 * (i[1:] + i[:-1]) * dt, 0.0)
    p = i * v
    de = np.where(same, 0.5 * (p[1:] + p[:-1]) * dt, 0.0)
    return np.r_[0.0, np.cumsum(dq)] / 3.6, np.r_[0.0, np.cumsum(de)] / 3.6   # A·s -> mAh, W·s -> mWh


def soc_soe(t, current, voltage, q_ref_mAh: float, e_ref_mWh: Optional[float] = None, soc0: float = 100.0,
            soe0: Optional[float] = None) -> pd.DataFrame:
    """SoC(t) = SoC(t0) + 100·∫I dt / Q_ref and SoE(t) = SoE(t0) + 100·∫V·I dt / E_ref (Ha et al., Eqs. 7–8, written
    with charge > 0). Without E_ref only the SoC is returned; SoE(t0) defaults to SoC(t0)."""
    q, e = throughput(t, current, voltage)
    out = pd.DataFrame({"time": np.asarray(t, float), "voltage": np.asarray(voltage, float),
                        "current": np.asarray(current, float), "Q (mAh)": q, "E (mWh)": e,
                        "SoC (%)": soc0 + q / q_ref_mAh * 100.0})
    if e_ref_mWh and e_ref_mWh > 0:
        out["SoE (%)"] = (soc0 if soe0 is None else soe0) + e / e_ref_mWh * 100.0
    return out


def soe_from_soc(soc, ref: Dict) -> np.ndarray:
    """SoE from the SoC on a reference curve (energy left at each SoC of a slow discharge or of the OCV). Unlike energy
    counting, it does not drift when the cell is charged and discharged many times: counting at the terminals adds the
    energy lost on every charge (1 − energy efficiency per cycle)."""
    s, se = np.asarray(ref["soc"], float), np.asarray(ref["soe"], float)
    order = np.argsort(s)
    s_u, idx = np.unique(s[order], return_index=True)
    return np.interp(np.asarray(soc, float), s_u, se[order][idx])


def initial_state_from_steps(state: np.ndarray) -> float:
    """Initial SoC of a laboratory test that starts from a full or an empty cell: 0 % if the first active step is a
    charge, 100 % if it is a discharge (and 100 % when there is no active step)."""
    act = np.asarray(state)[np.asarray(state) != 0]
    return 0.0 if len(act) and act[0] > 0 else 100.0


# --------------------------------------------------------------------------------------
# OCV reference
# --------------------------------------------------------------------------------------
def ocv_reference(q_mAh, voltage) -> Dict:
    """Pseudo-OCV of a slow discharge (Ha et al., Module 3, method 2). q_mAh: capacity discharged since the start of the
    discharge (increasing), voltage: the voltage at those points. Returns the SoC and SoE of each point (100 % at the
    start, 0 % at the end), the total capacity Q (mAh) and energy E (mWh) of the discharge."""
    from scipy.integrate import cumulative_trapezoid
    q = np.asarray(q_mAh, float)
    v = np.asarray(voltage, float)
    ok = np.isfinite(q) & np.isfinite(v)
    q, v = q[ok], v[ok]
    e = cumulative_trapezoid(v, q, initial=0)                 # mAh·V = mWh
    Q, E = float(q[-1] - q[0]), float(e[-1])
    return {"soc": (1 - (q - q[0]) / Q) * 100.0, "soe": (1 - e / E) * 100.0, "v": v, "Q": Q, "E": E}


def ocv_points(soc, voltage) -> Dict:
    """OCV reference from relaxed points (Ha et al., Module 3, method 1): SoC (%) and voltage of each point. The SoE of
    the points follows from the energy of the OCV curve between them, 100 % at SoC 100 % and 0 % at SoC 0 %."""
    from scipy.integrate import cumulative_trapezoid
    s = np.asarray(soc, float)
    v = np.asarray(voltage, float)
    order = np.argsort(s)
    s, v = s[order], v[order]
    if s[0] > 0:
        s, v = np.r_[0.0, s], np.r_[v[0], v]
    if s[-1] < 100:
        s, v = np.r_[s, 100.0], np.r_[v, v[-1]]
    e = cumulative_trapezoid(v, s, initial=0)
    return {"soc": s, "soe": e / e[-1] * 100.0, "v": v, "Q": None, "E": None}


def state_from_ocv(v0: float, ref: Dict) -> Tuple[float, float, bool]:
    """SoC and SoE (%) at the rest voltage v0 on an OCV reference. The voltage must rise with the SoC; on a flat OCV (LFP)
    the result is poorly defined. Returns (SoC, SoE, inside) where inside is False when v0 lies outside the reference."""
    v, s, se = np.asarray(ref["v"], float), np.asarray(ref["soc"], float), np.asarray(ref["soe"], float)
    order = np.argsort(v)
    v, s, se = v[order], s[order], se[order]
    v_u, idx = np.unique(v, return_index=True)  # interp needs increasing x
    inside = bool(v_u[0] <= v0 <= v_u[-1])
    return float(np.interp(v0, v_u, s[idx])), float(np.interp(v0, v_u, se[idx])), inside


# --------------------------------------------------------------------------------------
# SoH over cycles
# --------------------------------------------------------------------------------------
def soh_table(cycles, q, e=None, r=None, q_ref: Optional[float] = None, e_ref: Optional[float] = None,
              r_ref: Optional[float] = None, r_eol_factor: float = 2.0) -> pd.DataFrame:
    """SoH of every cycle. q, e: discharge capacity and energy; r: DC resistance (Ω) or None. The references default to
    the first cycle. SoH_Q = Q/Q_ref, SoH_E = E/E_ref (Ha et al., Eqs. 5–6 give the fades 100 − SoH); the resistance
    gives R/R_ref − 1 (Eq. 11) and SoH_R = (R_EOL − R)/(R_EOL − R_ref) with R_EOL = r_eol_factor·R_ref."""
    out = pd.DataFrame({"cycle": np.asarray(cycles, int), "Q": np.asarray(q, float)})
    qr = q_ref if q_ref else out["Q"].iloc[0]
    out["SoH_Q (%)"] = out["Q"] / qr * 100.0
    out["Q fade (%)"] = 100.0 - out["SoH_Q (%)"]
    if e is not None:
        out["E"] = np.asarray(e, float)
        er = e_ref if e_ref else out["E"].iloc[0]
        out["SoH_E (%)"] = out["E"] / er * 100.0
        out["E fade (%)"] = 100.0 - out["SoH_E (%)"]
    if r is not None:
        rr = np.asarray(r, float)
        out["R (Ω)"] = rr
        ok = np.isfinite(rr) & (rr > 0)
        base = r_ref if r_ref else (rr[ok][0] if ok.any() else np.nan)
        out["R increase (%)"] = (rr / base - 1) * 100.0
        r_eol = r_eol_factor * base
        out["SoH_R (%)"] = (r_eol - rr) / (r_eol - base) * 100.0
    return out


def eol_cycle(cycles, soh, threshold: float = 80.0, n_fit: int = 20) -> Tuple[Optional[float], bool]:
    """Cycle at which the SoH first falls to the threshold, interpolated between the two cycles around the crossing
    (reached = True). If it has not been reached, a straight line through the last n_fit cycles is extrapolated to the
    threshold (reached = False); None when the trend does not fall."""
    c = np.asarray(cycles, float)
    s = np.asarray(soh, float)
    ok = np.isfinite(c) & np.isfinite(s)
    c, s = c[ok], s[ok]
    if len(c) == 0:
        return None, False
    below = np.flatnonzero(s <= threshold)
    if len(below):
        k = below[0]
        if k == 0:
            return float(c[0]), True
        c0, c1, s0, s1 = c[k - 1], c[k], s[k - 1], s[k]
        return float(c0 + (s0 - threshold) / (s0 - s1) * (c1 - c0)) if s0 != s1 else float(c1), True
    if len(c) < 3:
        return None, False
    m = slice(max(0, len(c) - n_fit), len(c))
    slope, icpt = np.polyfit(c[m], s[m], 1)
    if slope >= 0:
        return None, False
    return float((threshold - icpt) / slope), False


# --------------------------------------------------------------------------------------
# HPPC pulses
# --------------------------------------------------------------------------------------
def current_steps(current, thr_frac: float = 0.02, min_points: int = 2) -> List[Tuple[int, int, int]]:
    """Runs of points with a current of one sign above thr_frac·max|I|: [(first index, last index, sign)]."""
    i = np.asarray(current, float)
    thr = thr_frac * np.nanmax(np.abs(i)) if len(i) and np.nanmax(np.abs(i)) > 0 else 0.0
    sg = np.where(i > thr, 1, np.where(i < -thr, -1, 0))
    out, k, n = [], 0, len(sg)
    while k < n:
        if sg[k] == 0:
            k += 1
            continue
        j = k
        while j + 1 < n and sg[j + 1] == sg[k]:
            j += 1
        if j - k + 1 >= min_points:
            out.append((k, j, int(sg[k])))
        k = j + 1
    return out


def hppc_analysis(t, current, voltage, q_ref_mAh: float, soc0: float = 100.0, max_pulse_s: float = 60.0,
                  t_r: float = 10.0, v_min: Optional[float] = None, v_max: Optional[float] = None,
                  min_rest_s: float = 600.0, thr_frac: float = 0.02) -> pd.DataFrame:
    """Every current pulse of an HPPC test (steps no longer than max_pulse_s; longer steps only move the SoC).

    For each pulse: SoC before it (Coulomb counting), V0 and I0 at the last point before the step, V1 and I1 at its
    first point, R0 = |V1 − V0| / |I1 − I0| (Ha et al., Eq. 10), the resistance after t_r seconds
    R_t = |V(t_r) − V0| / |I| (or at the end of a shorter pulse), the power the cell can give within the voltage limits
    with R0: P_dis = V_min (V0 − V_min) / R0 for a discharge pulse (Eq. 12) and P_ch = V_max (V_max − V0) / R0 for a
    charge pulse, the rest before the pulse and the sampling interval at the step (R0 needs ≤ 0.1 s)."""
    t = np.asarray(t, float)
    i = np.asarray(current, float)
    v = np.asarray(voltage, float)
    q, _ = throughput(t, i, v)
    soc = soc0 + q / q_ref_mAh * 100.0
    v_min = float(np.nanmin(v)) if v_min is None else v_min
    v_max = float(np.nanmax(v)) if v_max is None else v_max
    rows, prev_end = [], None
    for k, (a, b, sg) in enumerate(current_steps(i, thr_frac)):
        dur = t[b] - t[a]
        if a == 0:
            prev_end = t[b]
            continue
        rest = t[a - 1] - prev_end if prev_end is not None else t[a - 1] - t[0]
        prev_end = t[b]
        if dur > max_pulse_s:
            continue
        v0, i0, v1, i1 = v[a - 1], i[a - 1], v[a], i[a]
        r0 = abs(v1 - v0) / abs(i1 - i0) if i1 != i0 else np.nan
        i_mean = float(np.mean(i[a:b + 1]))
        tt = min(t[a] + t_r, t[b])
        vt = float(np.interp(tt, t[a:b + 1], v[a:b + 1]))
        rt = abs(vt - v0) / abs(i_mean) if i_mean else np.nan
        if sg < 0:
            p = v_min * (v0 - v_min) / r0 if r0 and r0 > 0 else np.nan
        else:
            p = v_max * (v_max - v0) / r0 if r0 and r0 > 0 else np.nan
        rows.append({"pulse": len(rows) + 1, "sign": sg, "t (s)": t[a], "duration (s)": dur, "SoC (%)": soc[a - 1],
                     "V0 (V)": v0, "I (A)": i_mean, "R0 (Ω)": r0, "t_R (s)": tt - t[a], "R_t (Ω)": rt, "P (W)": p,
                     "rest before (s)": rest, "Δt at step (s)": t[a] - t[a - 1],
                     "OCV point": bool(rest >= min_rest_s)})
    return pd.DataFrame(rows)
