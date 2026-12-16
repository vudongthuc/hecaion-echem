"""Distribution of relaxation times (DRT) from impedance data.

Model:  Z(ω) = R_inf + jωL + ∫ γ(ln τ) / (1 + jωτ) d ln τ
γ(ln τ) is expanded on Gaussian radial basis functions (as in DRTtools,
Wan et al., Electrochim. Acta 184 (2015) 483) and solved by Tikhonov
regularisation with a non-negativity constraint (NNLS).

γ is returned in Ω (per unit ln τ), so the area under a peak in a γ vs ln τ
plot is the polarisation resistance of that process.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

_trapz = getattr(np, "trapezoid", None) or np.trapz


def _rbf_eps(dy: float, fwhm_coeff: float) -> float:
    # FWHM of exp(-(eps x)^2) is 2 sqrt(ln2)/eps; DRTtools convention eps = coeff*2sqrt(ln2)/Δ
    return fwhm_coeff * 2 * np.sqrt(np.log(2)) / dy


def build_matrices(freq: np.ndarray, tau_m: np.ndarray, eps: float):
    """Real/imag discretisation matrices A_re, A_im (N x M) for Gaussian RBF."""
    w = 2 * np.pi * np.asarray(freq, float)
    y_m = np.log(tau_m)
    half = 6.0 / eps
    x = np.linspace(-half, half, 401)
    phi = np.exp(-(eps * x) ** 2)
    A_re = np.empty((len(w), len(tau_m)))
    A_im = np.empty((len(w), len(tau_m)))
    for m, ym in enumerate(y_m):
        wt = np.outer(w, np.exp(ym + x))  # N x K
        den = 1 + wt ** 2
        A_re[:, m] = _trapz(phi / den, x, axis=1)
        A_im[:, m] = -_trapz(phi * wt / den, x, axis=1)
    return A_re, A_im


def derivative_matrix(tau_m: np.ndarray, eps: float, order: int = 2, oversample: int = 3):
    """Rows: d^k γ/dy^k evaluated on a fine grid (scaled by sqrt(Δy)) -> ∫(γ^(k))² dy ≈ ||D x||²."""
    y_m = np.log(tau_m)
    y = np.linspace(y_m[0], y_m[-1], oversample * len(y_m))
    dy = y[1] - y[0]
    d = y[:, None] - y_m[None, :]
    phi = np.exp(-(eps * d) ** 2)
    if order == 0:
        D = phi
    elif order == 1:
        D = -2 * eps ** 2 * d * phi
    else:
        D = (4 * eps ** 4 * d ** 2 - 2 * eps ** 2) * phi
    return D * np.sqrt(dy)


def tau_grid(freq: Sequence[float], ppd: int = 10, extend_dec: float = 0.5,
             tau_min: Optional[float] = None, tau_max: Optional[float] = None) -> np.ndarray:
    freq = np.asarray(freq, float)
    tmin = tau_min if tau_min else 1 / (2 * np.pi * freq.max()) / 10 ** extend_dec
    tmax = tau_max if tau_max else 1 / (2 * np.pi * freq.min()) * 10 ** extend_dec
    n = max(int(np.ceil(np.log10(tmax / tmin) * ppd)) + 1, 10)
    return np.geomspace(tmin, tmax, n)


def compute_drt(freq, z_re, z_im, lam: float = 1e-3, tau_m: Optional[np.ndarray] = None, ppd: int = 10,
                fwhm_coeff: float = 0.5, deriv_order: int = 2, data_used: str = "both",
                include_L: bool = True, weighting: str = "none", n_out: Optional[int] = None,
                drop_inductive: bool = False) -> Dict:
    """Return dict with tau, gamma (fine grid), R_inf, L, z_fit, residuals, peaks.

    drop_inductive: leave out the points with Z'' > 0 (as "Discard inductive data" in DRTtools). At very high
    frequency these come from the cables and the instrument; their real part often falls as the frequency rises,
    which R_inf + jωL + γ cannot reproduce, and fitting them pushes R_inf down to 0. include_L still corrects the
    smaller inductive shift of the points that are kept. n_dropped in the result says how many were left out."""
    from scipy.optimize import nnls
    freq = np.asarray(freq, float)
    z = np.asarray(z_re, float) + 1j * np.asarray(z_im, float)
    order = np.argsort(freq)[::-1]
    freq, z = freq[order], z[order]
    n_dropped = 0
    if drop_inductive:
        keep = z.imag <= 0
        if keep.sum() >= 5:  # a spectrum that is almost all inductive is left as it is
            n_dropped = int((~keep).sum())
            freq, z = freq[keep], z[keep]
    if tau_m is None:
        tau_m = tau_grid(freq, ppd=ppd)
    y_m = np.log(tau_m)
    dy = np.mean(np.diff(y_m))
    eps = _rbf_eps(dy, fwhm_coeff)
    A_re, A_im = build_matrices(freq, tau_m, eps)
    w = 2 * np.pi * freq
    N, M = A_re.shape
    # columns: [R_inf, L, x_1..x_M]
    col_R = np.ones((N, 1))
    col_L = (w if include_L else np.zeros(N))[:, None]
    Fre = np.hstack([col_R, np.zeros((N, 1)), A_re])
    Fim = np.hstack([np.zeros((N, 1)), col_L, A_im])
    wts = 1 / np.abs(z) if weighting == "modulus" else np.ones(N)
    D = derivative_matrix(tau_m, eps, deriv_order)
    Dfull = np.hstack([np.zeros((D.shape[0], 2)), D])
    blocks, rhs = [], []
    if data_used in ("both", "re"):
        blocks.append(Fre * wts[:, None])
        rhs.append(z.real * wts)
    if data_used in ("both", "im"):
        blocks.append(Fim * wts[:, None])
        rhs.append(z.imag * wts)
    # scale regularisation so that λ is roughly independent of the data size
    blocks.append(np.sqrt(lam * N) * Dfull)
    rhs.append(np.zeros(Dfull.shape[0]))
    A = np.vstack(blocks)
    b = np.concatenate(rhs)
    if data_used == "im":  # R_inf undetermined -> drop column
        A[:, 0] = 0
    if data_used == "re":
        A[:, 1] = 0
    x, _ = nnls(A, b, maxiter=50 * A.shape[1])
    R_inf, L, coef = x[0], x[1], x[2:]
    if data_used == "im":
        R_inf = float(np.mean(z.real - A_re @ coef))
    z_fit = R_inf + 1j * w * (L if include_L else 0) + A_re @ coef + 1j * (A_im @ coef)
    # fine output grid
    n_out = n_out or max(5 * M, 400)
    tau_out = np.geomspace(tau_m[0], tau_m[-1], n_out)
    phi = np.exp(-(eps * (np.log(tau_out)[:, None] - y_m[None, :])) ** 2)
    gamma = phi @ coef
    absz = np.abs(z)
    return {
        "freq": freq, "z": z, "tau": tau_out, "gamma": gamma, "coef": coef, "tau_m": tau_m, "eps": eps,
        "R_inf": float(R_inf), "L": float(L), "z_fit": z_fit,
        "res_re_pct": (z.real - z_fit.real) / absz * 100, "res_im_pct": (z.imag - z_fit.imag) / absz * 100,
        "R_pol": float(_trapz(gamma, np.log(tau_out))), "lam": lam, "n_dropped": n_dropped,
    }


def find_drt_peaks(tau: np.ndarray, gamma: np.ndarray, prominence: float = 0.03) -> pd.DataFrame:
    """Peaks of γ with resistance from integration between neighbouring minima."""
    from scipy.signal import find_peaks
    y = np.log(tau)
    gmax = np.max(gamma) if len(gamma) else 0
    if gmax <= 0:
        return pd.DataFrame(columns=["τ (s)", "f (Hz)", "γ (Ω)", "R (Ω)", "Tỉ lệ (%)"])
    pk, _ = find_peaks(gamma, prominence=prominence * gmax)
    mins, _ = find_peaks(-gamma)
    bounds = np.r_[0, mins, len(gamma) - 1]
    total = _trapz(gamma, y)
    rows = []
    for p in pk:
        left = bounds[bounds <= p].max()
        right = bounds[bounds >= p].min()
        if right <= left:
            right = min(left + 1, len(gamma) - 1)
        R = _trapz(gamma[left:right + 1], y[left:right + 1])
        rows.append({"τ (s)": tau[p], "f (Hz)": 1 / (2 * np.pi * tau[p]), "γ (Ω)": gamma[p], "R (Ω)": R,
                     "Tỉ lệ (%)": R / total * 100 if total > 0 else np.nan})
    return pd.DataFrame(rows)


def lambda_reim_scan(freq, z_re, z_im, lambdas: Sequence[float], **kw) -> pd.DataFrame:
    """Re-Im cross-validation (Saccoccio et al. 2014): choose λ minimising ||x_re - x_im||²."""
    rows = []
    for lam in lambdas:
        r_re = compute_drt(freq, z_re, z_im, lam=lam, data_used="re", **kw)
        r_im = compute_drt(freq, z_re, z_im, lam=lam, data_used="im", **kw)
        r_both = compute_drt(freq, z_re, z_im, lam=lam, data_used="both", **kw)
        disc = float(np.sum((r_re["coef"] - r_im["coef"]) ** 2))
        resid = float(np.sqrt(np.mean(r_both["res_re_pct"] ** 2 + r_both["res_im_pct"] ** 2)))
        rows.append({"lambda": lam, "Re-Im discrepancy": disc, "RMS residual (%)": resid})
    return pd.DataFrame(rows)


def drt_map(datasets: List[Dict], lam: float, ppd: int = 10, fwhm_coeff: float = 0.5, deriv_order: int = 2,
            weighting: str = "none", include_L: bool = True, normalize: bool = False,
            drop_inductive: bool = False):
    """DRT for a series of spectra on a shared τ grid. datasets: [{'freq','z_re','z_im','label'}]."""

    def used_freq(d):  # the grid follows the points that are fitted (same result as compute_drt on its own)
        f = np.asarray(d["freq"], float)
        keep = np.asarray(d["z_im"], float) <= 0
        return f[keep] if drop_inductive and keep.sum() >= 5 else f

    fmin = min(np.min(used_freq(d)) for d in datasets)
    fmax = max(np.max(used_freq(d)) for d in datasets)
    tau_m = tau_grid([fmin, fmax], ppd=ppd)
    gammas, rows = [], []
    for d in datasets:
        r = compute_drt(d["freq"], d["z_re"], d["z_im"], lam=lam, tau_m=tau_m, fwhm_coeff=fwhm_coeff,
                        deriv_order=deriv_order, weighting=weighting, include_L=include_L,
                        drop_inductive=drop_inductive)
        g = r["gamma"] / np.max(r["gamma"]) if normalize and np.max(r["gamma"]) > 0 else r["gamma"]
        gammas.append(g)
        rows.append({"Nhãn": d["label"], "R_inf (Ω)": r["R_inf"], "R_pol (Ω)": r["R_pol"]})
        tau = r["tau"]
    return tau, np.array(gammas), pd.DataFrame(rows)


def sweep_turns(values: Sequence[float]) -> Tuple[np.ndarray, List[int]]:
    """Direction of a label series in measurement order and where it turns.

    For EIS taken while charging 2.8 → 4.7 V and then discharging back to 2.8 V, the labels go up and then down: the
    direction is +1 for every point of the charge (the 4.7 V point included) and −1 for the discharge, and the 4.7 V
    point is the turn. A point that repeats the previous value keeps the previous direction; the first point takes
    the direction of the first move. Returns (direction per point, indices of the turning points)."""
    v = np.asarray(values, float)
    n = len(v)
    d = np.zeros(n, int)
    for i in range(1, n):
        dv = v[i] - v[i - 1]
        d[i] = 1 if dv > 0 else -1 if dv < 0 else d[i - 1]
    nz = np.flatnonzero(d)
    first = int(d[nz[0]]) if len(nz) else 1
    for i in range(n):
        if d[i] != 0:
            break
        d[i] = first
    turns = [i for i in range(n - 1) if d[i] != d[i + 1]]
    return d, turns
