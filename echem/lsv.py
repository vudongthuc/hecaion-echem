"""Linear sweep voltammetry: stability window, Tafel analysis, Butler-Volmer fit."""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np

F = 96485.332
R_GAS = 8.314462


def onset_threshold(E: np.ndarray, j: np.ndarray, threshold: float, direction: str = "anodic") -> float:
    """First potential (in scan order) where |j| exceeds the threshold, linearly interpolated."""
    E, j = np.asarray(E, float), np.asarray(j, float)
    s = j if direction == "anodic" else -j
    above = np.flatnonzero(s >= threshold)
    if len(above) == 0:
        return np.nan
    k = above[0]
    if k == 0:
        return float(E[0])
    t = (threshold - s[k - 1]) / (s[k] - s[k - 1]) if s[k] != s[k - 1] else 0
    return float(E[k - 1] + t * (E[k] - E[k - 1]))


def _linfit(x, y):
    a, b = np.polyfit(x, y, 1)
    return a, b


def onset_tangent(E: np.ndarray, j: np.ndarray, base_range: Tuple[float, float],
                  rise_range: Tuple[float, float]) -> Dict:
    """Intersection of the baseline tangent and the steep-rise tangent."""
    E, j = np.asarray(E, float), np.asarray(j, float)
    mb = (E >= min(base_range)) & (E <= max(base_range))
    mr = (E >= min(rise_range)) & (E <= max(rise_range))
    if mb.sum() < 2 or mr.sum() < 2:
        return {"E_onset": np.nan}
    a1, b1 = _linfit(E[mb], j[mb])
    a2, b2 = _linfit(E[mr], j[mr])
    Eon = (b1 - b2) / (a2 - a1) if a2 != a1 else np.nan
    return {"E_onset": float(Eon), "base": (a1, b1), "rise": (a2, b2)}


def tafel_fit(E: np.ndarray, i: np.ndarray, E_range: Tuple[float, float], E_eq: float, n: float = 1,
              T: float = 298.15) -> Dict:
    E, i = np.asarray(E, float), np.asarray(i, float)
    m = (E >= min(E_range)) & (E <= max(E_range)) & (np.abs(i) > 0)
    if m.sum() < 3:
        return {"error": "Vùng Tafel có quá ít điểm."}
    x, y = E[m], np.log10(np.abs(i[m]))
    slope, icpt = np.polyfit(x, y, 1)
    yhat = slope * x + icpt
    r2 = 1 - np.sum((y - yhat) ** 2) / max(np.sum((y - y.mean()) ** 2), 1e-300)
    b = 1 / slope  # V/dec (sign tells anodic/cathodic)
    log_i0 = slope * E_eq + icpt
    alpha = 2.303 * R_GAS * T / (n * F * abs(b))
    return {"Tafel slope (mV/dec)": b * 1000, "i0 (A)": 10 ** log_i0, "α": alpha, "R²": r2,
            "line": (slope, icpt), "mask": m}


def butler_volmer_current(eta: np.ndarray, i0: float, alpha_a: float, alpha_c: float, n: float = 1,
                          T: float = 298.15) -> np.ndarray:
    f = n * F / (R_GAS * T)
    return i0 * (np.exp(alpha_a * f * eta) - np.exp(-alpha_c * f * eta))


def butler_volmer_fit(E: np.ndarray, i: np.ndarray, E_eq: float, R_u: float = 0.0, n: float = 1,
                      T: float = 298.15, symmetric: bool = False, E_range: Optional[Tuple[float, float]] = None,
                      fit_Ru: bool = False) -> Dict:
    """Fit i = i0[exp(αa f η) − exp(−αc f η)], η = E − E_eq − i·R_u (asinh-scaled residuals)."""
    from scipy.optimize import least_squares
    E, i = np.asarray(E, float), np.asarray(i, float)
    m = np.isfinite(E) & np.isfinite(i)
    if E_range:
        m &= (E >= min(E_range)) & (E <= max(E_range))
    E, i = E[m], i[m]
    scale = max(np.median(np.abs(i)), 1e-15)

    def model(p):
        li0, aa = p[0], p[1]
        ac = 1 - aa if symmetric else p[2]
        Ru = p[-1] if fit_Ru else R_u
        eta = E - E_eq - i * Ru
        return butler_volmer_current(eta, np.exp(li0), aa, ac, n, T)

    def resid(p):
        return np.arcsinh(model(p) / scale) - np.arcsinh(i / scale)

    p0 = [np.log(scale), 0.5] + ([] if symmetric else [0.5]) + ([max(R_u, 1e-3)] if fit_Ru else [])
    lo = [-80, 0.01] + ([] if symmetric else [0.01]) + ([0] if fit_Ru else [])
    hi = [20, 0.99] + ([] if symmetric else [0.99]) + ([np.inf] if fit_Ru else [])
    r = least_squares(resid, p0, bounds=(lo, hi), max_nfev=5000)
    p = r.x
    out = {"i0 (A)": float(np.exp(p[0])), "αa": float(p[1]),
           "αc": float(1 - p[1] if symmetric else p[2]), "success": r.success}
    if fit_Ru:
        out["R_u (Ω)"] = float(p[-1])
    out["E_fit"] = E
    out["i_fit"] = model(p)
    return out
