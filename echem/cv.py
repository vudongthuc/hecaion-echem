"""Cyclic voltammetry: cycle splitting, peak analysis, scan-rate studies."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

F = 96485.332
R_GAS = 8.314462
_trapz = getattr(np, "trapezoid", None) or np.trapz


def sweep_direction(E: np.ndarray, min_run: int = 5) -> Tuple[np.ndarray, np.ndarray]:
    """Return (direction per point (+1 anodic / -1 cathodic), segment id per point)."""
    E = np.asarray(E, float)
    n = len(E)
    if n < 3:
        return np.ones(n, int), np.zeros(n, int)
    d = np.sign(np.diff(E))
    # forward/backward fill zeros (staircase potentials)
    nz = np.flatnonzero(d)
    if len(nz) == 0:
        return np.ones(n, int), np.zeros(n, int)
    idx = np.maximum.accumulate(np.where(d != 0, np.arange(len(d)), 0))
    d = d[idx]
    d[: nz[0]] = d[nz[0]]
    # merge short runs (noise)
    changes = np.flatnonzero(np.diff(d)) + 1
    starts = np.r_[0, changes]
    ends = np.r_[changes, len(d)]
    for s, e in zip(starts, ends):
        if e - s < min_run and s > 0:
            d[s:e] = d[s - 1]
    direction = np.r_[d, d[-1]].astype(int)
    seg = np.r_[0, np.cumsum(np.diff(direction) != 0)]
    return direction, seg


def assign_cycles(E: np.ndarray, min_run: int = 5) -> np.ndarray:
    """Cycle number from sweep segments: (segment // 2) + 1, starting from the first sweep direction."""
    _, seg = sweep_direction(E, min_run)
    return seg // 2 + 1


def peaks_for_cycle(E: np.ndarray, I: np.ndarray, direction: np.ndarray,
                    win_a: Optional[Tuple[float, float]] = None,
                    win_c: Optional[Tuple[float, float]] = None) -> Dict:
    E, I = np.asarray(E, float), np.asarray(I, float)
    out = {"Epa (V)": np.nan, "ipa (A)": np.nan, "Epc (V)": np.nan, "ipc (A)": np.nan}
    ma = direction > 0
    if win_a:
        ma &= (E >= win_a[0]) & (E <= win_a[1])
    if ma.any():
        k = np.flatnonzero(ma)[np.argmax(I[ma])]
        out["Epa (V)"], out["ipa (A)"] = E[k], I[k]
    mc = direction < 0
    if win_c:
        mc &= (E >= win_c[0]) & (E <= win_c[1])
    if mc.any():
        k = np.flatnonzero(mc)[np.argmin(I[mc])]
        out["Epc (V)"], out["ipc (A)"] = E[k], I[k]
    out["ΔEp (mV)"] = (out["Epa (V)"] - out["Epc (V)"]) * 1000
    out["E1/2 (V)"] = (out["Epa (V)"] + out["Epc (V)"]) / 2
    ipc = out["ipc (A)"]
    out["|ipa/ipc|"] = abs(out["ipa (A)"] / ipc) if np.isfinite(ipc) and ipc != 0 else np.nan
    return out


def cycle_table(df: pd.DataFrame, win_a=None, win_c=None) -> pd.DataFrame:
    rows = []
    for cyc, g in df.groupby("cycle"):
        dirn, _ = sweep_direction(g["potential"].to_numpy())
        r = peaks_for_cycle(g["potential"].to_numpy(), g["current"].to_numpy(), dirn, win_a, win_c)
        # integrated anodic / cathodic charge if time is available
        if "time" in g and g["time"].notna().all():
            t = g["time"].to_numpy()
            i = g["current"].to_numpy()
            r["Q anot (mC)"] = _trapz(np.clip(i, 0, None), t) * 1e3
            r["Q catot (mC)"] = -_trapz(np.clip(i, None, 0), t) * 1e3
        rows.append({"Chu kỳ": int(cyc), **r})
    return pd.DataFrame(rows)


def randles_sevcik(v_Vs: np.ndarray, ip_A: np.ndarray, n: float, area_cm2: float, conc_mol_cm3: float,
                   T: float = 298.15, through_origin: bool = False) -> Dict:
    """D from ip = 0.4463 n F A C sqrt(n F v D / RT)  (reversible, planar diffusion)."""
    x = np.sqrt(np.asarray(v_Vs, float))
    y = np.abs(np.asarray(ip_A, float))
    if through_origin:
        slope = float(np.sum(x * y) / np.sum(x * x))
        intercept = 0.0
    else:
        slope, intercept = np.polyfit(x, y, 1)
    yhat = slope * x + intercept
    r2 = 1 - np.sum((y - yhat) ** 2) / max(np.sum((y - y.mean()) ** 2), 1e-300)
    D = (slope / (0.4463 * n * F * area_cm2 * conc_mol_cm3)) ** 2 * R_GAS * T / (n * F)
    return {"slope (A·(V/s)^-0.5)": slope, "intercept (A)": intercept, "R²": r2, "D (cm²/s)": D}


def b_value(v_Vs: np.ndarray, ip_A: np.ndarray) -> Dict:
    x = np.log10(np.asarray(v_Vs, float))
    y = np.log10(np.abs(np.asarray(ip_A, float)))
    b, loga = np.polyfit(x, y, 1)
    yhat = b * x + loga
    r2 = 1 - np.sum((y - yhat) ** 2) / max(np.sum((y - y.mean()) ** 2), 1e-300)
    return {"b": b, "log a": loga, "R²": r2}


def _branch(E, I, direction, sign):
    m = direction == sign
    e, i = E[m], I[m]
    if len(e) < 3:
        return None
    order = np.argsort(e)
    e, i = e[order], i[order]
    # average duplicates
    ue, inv = np.unique(np.round(e, 6), return_inverse=True)
    ui = np.bincount(inv, weights=i) / np.bincount(inv)
    return ue, ui


def dunn_analysis(curves: List[Dict], n_grid: int = 300) -> Dict:
    """Dunn's method i(V) = k1 v + k2 v^0.5 on a common potential grid.

    curves: [{'v': scan rate (V/s), 'E': array, 'I': array}] (one cycle each)
    """
    res = {}
    for name, sign in (("anodic", 1), ("cathodic", -1)):
        branches = []
        for c in curves:
            dirn, _ = sweep_direction(c["E"])
            b = _branch(np.asarray(c["E"], float), np.asarray(c["I"], float), dirn, sign)
            if b is None:
                return {"error": f"Không tách được nhánh {name} cho v = {c['v']}"}
            branches.append(b)
        lo = max(b[0][0] for b in branches)
        hi = min(b[0][-1] for b in branches)
        if hi <= lo:
            return {"error": "Các đường CV không có vùng điện thế chung."}
        grid = np.linspace(lo, hi, n_grid)
        Imat = np.array([np.interp(grid, b[0], b[1]) for b in branches])  # n_v x n_grid
        v = np.array([c["v"] for c in curves], float)
        sv = np.sqrt(v)
        # i / sqrt(v) = k1 sqrt(v) + k2   -> linear regression for every potential
        X = np.column_stack([sv, np.ones_like(sv)])
        coef, *_ = np.linalg.lstsq(X, Imat / sv[:, None], rcond=None)
        res[name] = {"E": grid, "k1": coef[0], "k2": coef[1], "I": Imat}
    v = np.array([c["v"] for c in curves], float)
    frac = []
    for j, vv in enumerate(v):
        num = den = 0.0
        for name in ("anodic", "cathodic"):
            r = res[name]
            icap = r["k1"] * vv
            itot = r["I"][j]
            num += _trapz(np.minimum(np.abs(icap), np.abs(itot)), r["E"])
            den += _trapz(np.abs(itot), r["E"])
        frac.append(num / den * 100 if den > 0 else np.nan)
    res["v"] = v
    res["capacitive_pct"] = np.array(frac)
    return res
