"""Incremental capacity (dQ/dV) and differential voltage (dV/dQ) analysis."""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def _cut_cv(q: np.ndarray, v: np.ndarray, state: int, tol: float = 5e-4):
    """Drop the constant-voltage tail (vertical dQ at fixed V)."""
    if state > 0:
        k = np.flatnonzero(v >= np.max(v) - tol)
    else:
        k = np.flatnonzero(v <= np.min(v) + tol)
    if len(k):
        return q[: k[0] + 1], v[: k[0] + 1]
    return q, v


def dqdv(q: np.ndarray, v: np.ndarray, state: int, dv: float = 0.005, smooth: int = 7, polyorder: int = 2,
         cut_cv: bool = True, skip_points: int = 0, sign_discharge: bool = True) -> Dict:
    """dQ/dV by voltage binning (robust to noise) + Savitzky-Golay smoothing.

    q, v : capacity (any unit) and voltage of ONE charge (state=+1) or discharge (state=-1) curve.
    Returns dict(V, dqdv, Q) where V is the bin centre.
    """
    from scipy.signal import savgol_filter
    q = np.asarray(q, float)
    v = np.asarray(v, float)
    m = np.isfinite(q) & np.isfinite(v)
    q, v = q[m], v[m]
    if skip_points:
        q, v = q[skip_points:], v[skip_points:]
    if cut_cv and len(v) > 5:
        q, v = _cut_cv(q, v, state)
    if len(v) < 5:
        return {"V": np.array([]), "dqdv": np.array([]), "Q": np.array([])}
    edges = np.arange(np.min(v), np.max(v) + dv, dv)
    if len(edges) < 4:
        return {"V": np.array([]), "dqdv": np.array([]), "Q": np.array([])}
    idx = np.digitize(v, edges) - 1
    nb = len(edges) - 1
    idx = np.clip(idx, 0, nb - 1)
    cnt = np.bincount(idx, minlength=nb)
    qs = np.bincount(idx, weights=q, minlength=nb)
    vs = np.bincount(idx, weights=v, minlength=nb)
    ok = cnt > 0
    vb = vs[ok] / cnt[ok]
    qb = qs[ok] / cnt[ok]
    # Q must be monotonic in V for a single half-cycle
    order = np.argsort(vb)
    vb, qb = vb[order], qb[order]
    if state > 0:
        qb = np.maximum.accumulate(qb)
    else:
        qb = np.maximum.accumulate(qb[::-1])[::-1]
    # resample on a uniform grid (needed for SG smoothing)
    grid = np.arange(vb[0], vb[-1] + dv / 2, dv)
    if len(grid) < 5:
        return {"V": np.array([]), "dqdv": np.array([]), "Q": np.array([])}
    qg = np.interp(grid, vb, qb)
    dq = np.gradient(qg, grid)
    if smooth and smooth > polyorder + 1 and len(dq) > smooth:
        w = smooth if smooth % 2 == 1 else smooth + 1
        dq = savgol_filter(dq, w, polyorder)
    # discharge: Q grows while V falls -> dQ/dV is naturally negative (usual convention)
    if state < 0 and not sign_discharge:
        dq = -dq
    return {"V": grid, "dqdv": dq, "Q": qg}


def dvdq(q: np.ndarray, v: np.ndarray, dq_step: Optional[float] = None, smooth: int = 7, polyorder: int = 2) -> Dict:
    from scipy.signal import savgol_filter
    q = np.asarray(q, float)
    v = np.asarray(v, float)
    order = np.argsort(q)
    q, v = q[order], v[order]
    if dq_step is None:
        dq_step = (q.max() - q.min()) / 300 if q.max() > q.min() else 1
    grid = np.arange(q.min(), q.max(), dq_step)
    if len(grid) < 5:
        return {"Q": np.array([]), "dvdq": np.array([])}
    vg = np.interp(grid, q, v)
    d = np.gradient(vg, grid)
    if smooth and smooth > polyorder + 1 and len(d) > smooth:
        w = smooth if smooth % 2 == 1 else smooth + 1
        d = savgol_filter(d, w, polyorder)
    return {"Q": grid, "dvdq": d}


def dqdv_peaks(V: np.ndarray, y: np.ndarray, prominence: float = 0.05, v_min: Optional[float] = None,
               v_max: Optional[float] = None) -> pd.DataFrame:
    from scipy.signal import find_peaks
    V, y = np.asarray(V), np.asarray(y)
    if len(y) == 0:
        return pd.DataFrame(columns=["V đỉnh (V)", "dQ/dV"])
    a = np.abs(y)
    m = np.ones(len(V), bool)
    if v_min is not None:
        m &= V >= v_min
    if v_max is not None:
        m &= V <= v_max
    a2 = np.where(m, a, 0)
    pk, _ = find_peaks(a2, prominence=prominence * max(a2.max(), 1e-300))
    return pd.DataFrame({"V đỉnh (V)": V[pk], "dQ/dV": y[pk]})


def dqdv_map(curves: List[Dict], labels: List[float], dv: float) -> Dict:
    """Stack dQ/dV curves on a common voltage grid (NaN outside each curve's range)."""
    curves_ok = [(c, l) for c, l in zip(curves, labels) if len(c["V"])]
    if not curves_ok:
        return {"V": np.array([]), "y": np.array([]), "Z": np.zeros((0, 0))}
    vmin = min(c["V"].min() for c, _ in curves_ok)
    vmax = max(c["V"].max() for c, _ in curves_ok)
    grid = np.arange(vmin, vmax + dv / 2, dv)
    Z = np.full((len(curves_ok), len(grid)), np.nan)
    for k, (c, _) in enumerate(curves_ok):
        inside = (grid >= c["V"].min()) & (grid <= c["V"].max())
        Z[k, inside] = np.interp(grid[inside], c["V"], c["dqdv"])
    return {"V": grid, "y": np.array([l for _, l in curves_ok], float), "Z": Z}
