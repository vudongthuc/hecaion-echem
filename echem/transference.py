"""Cation (Li+/Na+ ...) transference number by the Bruce–Vincent method.

A symmetric cell (e.g. Li | electrolyte | Li) is polarised by a small constant voltage ΔV (typically 10 mV).
The current decays from its initial value I0 to a steady state Iss, when only the cation carries current.
Impedance spectra before and after the polarisation give the interfacial resistances R0 and Rss (the sum of
BOTH electrode/electrolyte interfaces). The passivation-layer correction of Bruce & Vincent (1987):

    t+ = Iss (ΔV − I0 R0) / [I0 (ΔV − Iss Rss)]

Without interfacial correction (ideal non-blocking electrodes) this reduces to Evans' ratio t+ = Iss / I0.
Because the double layer charges at t → 0, I0 is best calculated from the impedance: I0 = ΔV / (Rb + R0).
The method assumes a dilute, ideal electrolyte and a small ΔV (linear current–overpotential response).
"""
from __future__ import annotations

from typing import Dict

import numpy as np


def bruce_vincent(dV: float, I0: float, Iss: float, R0: float, Rss: float) -> float:
    return Iss * (dV - I0 * R0) / (I0 * (dV - Iss * Rss))


def compute_all(dV: float, I0: float, Iss: float, R0: float, Rss: float) -> Dict:
    """All quantities of one measurement (SI units in, the units in the keys out)."""
    return {"ΔV (mV)": dV * 1e3, "I0 (µA)": I0 * 1e6, "Iss (µA)": Iss * 1e6, "R0 (Ω)": R0, "Rss (Ω)": Rss,
            "I0·R0 (mV)": I0 * R0 * 1e3, "Iss·Rss (mV)": Iss * Rss * 1e3,
            "ΔR bề mặt (%)": (Rss - R0) / R0 * 100 if R0 else np.nan,
            "t+ (Bruce-Vincent)": bruce_vincent(dV, I0, Iss, R0, Rss),
            "Iss/I0 (Evans)": Iss / I0}


def extract_currents(t: np.ndarray, I: np.ndarray, ss_fraction: float = 0.1, fit_exp: bool = True) -> Dict:
    """I0 and Iss from a chronoamperogram.

    I0: first point, largest |I| among the first points, or a bi-exponential fit extrapolated to t = 0.
    Iss: mean of the last ss_fraction of the data, or the asymptote of the bi-exponential fit.
    """
    from scipy.optimize import curve_fit
    t = np.asarray(t, float)
    I = np.asarray(I, float)
    sgn = np.sign(np.nanmean(I)) or 1.0
    Ia = I * sgn
    n = len(Ia)
    tail = max(int(n * ss_fraction), 3)
    Iss_mean = float(np.mean(Ia[-tail:]))
    out = {"Iss (trung bình đuôi)": Iss_mean, "I0 (điểm đầu)": float(Ia[0]),
           "I0 (cực đại)": float(np.max(Ia[: max(n // 20, 5)]))}
    if fit_exp and n > 10:
        tt = t - t[0]

        def model(x, a, b, c, d, e):
            return a + b * np.exp(-x / c) + d * np.exp(-x / e)

        try:
            p0 = [Iss_mean, (Ia[0] - Iss_mean) * 0.6, max(tt[-1] / 20, 1e-3), (Ia[0] - Iss_mean) * 0.4,
                  max(tt[-1] / 3, 1e-3)]
            p, _ = curve_fit(model, tt, Ia, p0=p0, maxfev=20000,
                             bounds=([0, -np.inf, 1e-6, -np.inf, 1e-6], [np.inf, np.inf, np.inf, np.inf, np.inf]))
            out["Iss (fit hàm mũ)"] = float(p[0])
            out["I0 (ngoại suy t=0)"] = float(model(0, *p))
            out["fit"] = model(tt, *p) * sgn
        except Exception:
            pass
    out["sign"] = sgn
    return out


def i0_from_ohm(dV: float, Rb: float, R0: float) -> float:
    """Initial current from the impedance spectrum before polarisation: I0 = ΔV / (R_b + R_0)."""
    return dV / (Rb + R0)
