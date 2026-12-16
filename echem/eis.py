"""Electrochemical impedance spectroscopy: equivalent circuits, fitting, Lin-KK test.

Circuit string syntax (same idea as impedance.py)
-------------------------------------------------
* series      : A-B-C
* parallel    : p(A,B)        (nesting allowed: p(R1,CPE1)-p(R2-W2,CPE2))
* elements    : R (resistor), C (capacitor), L (inductor),
                CPE (Q, n)          Z = 1 / (Q (jω)^n)
                W   (Aw)            semi-infinite Warburg, Z = Aw (1-j)/sqrt(ω)
                Wo  (R, T)          finite-space (open/reflective):  Z = R coth(sqrt(jωT))/sqrt(jωT)
                Ws  (R, T)          finite-length (short/transmissive): Z = R tanh(sqrt(jωT))/sqrt(jωT)
  each element needs a unique suffix: R0, R1, CPE1, Wo1 ...
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ELEMENT_RE = re.compile(r"^(CPE|Wo|Ws|W|R|C|L)(\w*)$")
ELEMENT_PARAMS = {"R": ["R"], "C": ["C"], "L": ["L"], "CPE": ["Q", "n"], "W": ["Aw"], "Wo": ["R", "T"],
                  "Ws": ["R", "T"]}
PARAM_UNITS = {"R": "Ω", "C": "F", "L": "H", "Q": "F·s^(n-1)", "n": "", "Aw": "Ω·s^-0.5", "T": "s"}

PRESET_CIRCUITS = {
    "R0-p(R1,CPE1)": "Bán cung đơn (dung dịch + chuyển điện tích)",
    "R0-p(R1,CPE1)-W1": "Randles với Warburg bán vô hạn",
    "R0-p(R1-W1,CPE1)": "Randles đầy đủ (Warburg nối tiếp R_ct)",
    "R0-p(R1,CPE1)-p(R2,CPE2)": "Hai bán cung (SEI/CEI + chuyển điện tích)",
    "R0-p(R1,CPE1)-p(R2,CPE2)-W1": "Hai bán cung + Warburg",
    "R0-p(R1,CPE1)-p(R2,CPE2)-CPE3": "Hai bán cung + CPE khuếch tán",
    "L0-R0-p(R1,CPE1)-p(R2,CPE2)-Wo1": "Cảm kháng + hai bán cung + Warburg hữu hạn",
    "R0-p(R1,CPE1)-Ws1": "Bán cung + Warburg hữu hạn (transmissive)",
    "R0-CPE1": "Điện cực chặn (blocking) – độ dẫn ion",
    "R0-p(R1,CPE1)-CPE2": "Điện giải rắn: khối + biên hạt/điện cực chặn",
}


def _split_top(s: str, sep: str) -> List[str]:
    parts, depth, cur = [], 0, []
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def _elem_z(etype: str, p: np.ndarray, w: np.ndarray) -> np.ndarray:
    jw = 1j * w
    if etype == "R":
        return np.full(w.shape, p[0], dtype=complex)
    if etype == "C":
        return 1.0 / (jw * p[0])
    if etype == "L":
        return jw * p[0]
    if etype == "CPE":
        return 1.0 / (p[0] * jw ** p[1])
    if etype == "W":
        return p[0] * (1 - 1j) / np.sqrt(w)
    if etype == "Wo":
        s = np.sqrt(jw * p[1])
        return p[0] / (s * np.tanh(s))
    if etype == "Ws":
        s = np.sqrt(jw * p[1])
        return p[0] * np.tanh(s) / s
    raise ValueError(etype)


class Circuit:
    """Parsed equivalent circuit."""

    def __init__(self, expr: str):
        self.expr = expr.replace(" ", "")
        self.param_names: List[str] = []
        self.param_kinds: List[str] = []
        self.elements: List[Tuple[str, str, int]] = []  # (name, type, first param index)
        self._tree = self._parse(self.expr)

    def _parse(self, s: str):
        if not s:
            raise ValueError("Biểu thức mạch bị rỗng ở một vị trí (kiểm tra dấu '-' hoặc ',').")
        if s.count("(") != s.count(")"):
            raise ValueError("Số dấu ngoặc mở/đóng không khớp.")
        parts = _split_top(s, "-")
        if len(parts) > 1:
            return ("s", [self._parse(p) for p in parts])
        if s.startswith("p(") and s.endswith(")"):
            inner = _split_top(s[2:-1], ",")
            if len(inner) < 2:
                raise ValueError("p(...) cần ít nhất hai nhánh, ví dụ p(R1,CPE1).")
            return ("p", [self._parse(p) for p in inner])
        m = ELEMENT_RE.match(s)
        if not m:
            raise ValueError(f"Phần tử không hợp lệ: '{s}'. Dùng R, C, L, CPE, W, Wo, Ws kèm chỉ số (vd. R1).")
        if any(e[0] == s for e in self.elements):
            raise ValueError(f"Tên phần tử bị trùng: '{s}'.")
        etype = m.group(1)
        idx = len(self.param_names)
        for pn in ELEMENT_PARAMS[etype]:
            self.param_names.append(s if len(ELEMENT_PARAMS[etype]) == 1 else f"{s}_{pn}")
            self.param_kinds.append(pn)
        self.elements.append((s, etype, idx))
        return ("e", etype, idx, s)

    def _eval(self, node, p, w):
        if node[0] == "s":
            return sum(self._eval(c, p, w) for c in node[1])
        if node[0] == "p":
            return 1.0 / sum(1.0 / self._eval(c, p, w) for c in node[1])
        _, etype, idx, _ = node
        k = len(ELEMENT_PARAMS[etype])
        return _elem_z(etype, p[idx:idx + k], w)

    def impedance(self, params, freq) -> np.ndarray:
        w = 2 * np.pi * np.asarray(freq, float)
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            return self._eval(self._tree, np.asarray(params, float), w)

    def rc_pairs(self) -> List[Tuple[str, str]]:
        """(R name, CPE/C name) for every parallel node made of exactly one R and one CPE/C."""
        out = []

        def walk(node):
            if node[0] in ("s", "p"):
                if node[0] == "p" and len(node[1]) == 2 and all(c[0] == "e" for c in node[1]):
                    types = {c[1]: c[3] for c in node[1]}
                    if "R" in types and ("CPE" in types or "C" in types):
                        out.append((types["R"], types.get("CPE", types.get("C"))))
                for c in node[1]:
                    walk(c)

        walk(self._tree)
        return out


def _arc_estimates(freq: np.ndarray, z: np.ndarray, n_arcs: int):
    """(frequency, resistance) of up to n_arcs arcs, ordered from high to low frequency."""
    from scipy.signal import find_peaks

    order = np.argsort(freq)[::-1]
    f, zz = freq[order], z[order]
    mzim = -zz.imag
    if len(mzim) >= 5:
        k = np.ones(3) / 3
        mzs = np.convolve(mzim, k, mode="same")
    else:
        mzs = mzim
    pk, prop = find_peaks(mzs, prominence=0.02 * max(np.max(np.abs(mzs)), 1e-12))
    arcs = [(f[p], 2.2 * max(mzs[p], 1e-9)) for p in pk]
    # remaining arcs: also look at shoulders using the curvature of -Z'' vs log f
    if len(arcs) < n_arcs:
        span = max(np.max(zz.real) - np.min(zz.real), 1e-6)
        fmax_, fmin_ = f[0], f[-1]
        used = [a[0] for a in arcs]
        cand = np.geomspace(fmax_ / 10, fmin_ * 10, max(n_arcs * 3, 3))
        for c in cand:
            if len(arcs) >= n_arcs:
                break
            if all(abs(np.log10(c / u)) > 1.0 for u in used):
                arcs.append((c, span / (n_arcs + 1)))
                used.append(c)
    arcs = sorted(arcs, key=lambda a: -a[0])[:n_arcs]
    return arcs


def initial_guess(circuit: Circuit, freq: np.ndarray, z: np.ndarray) -> np.ndarray:
    freq = np.asarray(freq, float)
    z = np.asarray(z, complex)
    w = 2 * np.pi * freq
    zre, mzim = z.real, -z.imag
    r_hf = max(hf_intercept(freq, z), 1e-6)
    r_lf = float(np.max(zre))
    span = max(r_lf - r_hf, 1e-3 * max(abs(r_lf), 1))
    pairs = circuit.rc_pairs()
    arcs = _arc_estimates(freq, z, max(len(pairs), 1))
    pair_of = {}
    for k, (rn, cn) in enumerate(pairs):
        if k < len(arcs):
            pair_of[rn] = arcs[k]
            pair_of[cn] = arcs[k]
    p0 = np.zeros(len(circuit.param_names))
    series_r_seen = False
    for (name, etype, idx) in circuit.elements:
        if etype == "R":
            if name in pair_of:
                p0[idx] = pair_of[name][1]
            elif not series_r_seen:  # first stand-alone R = ohmic/bulk resistance
                p0[idx] = r_hf
                series_r_seen = True
            else:
                p0[idx] = span / 2
        elif etype == "L":
            hf = np.argmax(freq)
            p0[idx] = max(z.imag[hf] / w[hf], 1e-9) if z.imag[hf] > 0 else 1e-8
        elif etype in ("C", "CPE"):
            if name in pair_of:
                fk, Rk = pair_of[name]
                p0[idx] = 1.0 / (2 * np.pi * fk * Rk)
            else:  # series capacitor / CPE (blocking or diffusion): from the lowest frequencies
                lf = np.argmin(freq)
                p0[idx] = 1.0 / (w[lf] * max(mzim[lf], 1e-9))
            if etype == "CPE":
                p0[idx + 1] = 0.9 if name in pair_of else 0.8
        elif etype == "W":
            lf = np.argmin(freq)
            p0[idx] = max(mzim[lf] * 0.5, 1e-3 * span) * np.sqrt(w[lf])
        elif etype in ("Wo", "Ws"):
            p0[idx] = span / 2
            p0[idx + 1] = 1.0 / max(w.min(), 1e-6)
    return p0


def fit_circuit(circuit: Circuit, freq, z, p0, fixed: Optional[np.ndarray] = None,
                weighting: str = "modulus", fmin: Optional[float] = None, fmax: Optional[float] = None,
                multistart: bool = True) -> Dict:
    """Complex non-linear least squares in log-parameter space."""
    from scipy.optimize import least_squares
    freq = np.asarray(freq, float)
    z = np.asarray(z, complex)
    sel = np.ones(len(freq), bool)
    if fmin is not None:
        sel &= freq >= fmin
    if fmax is not None:
        sel &= freq <= fmax
    f, zz = freq[sel], z[sel]
    p0 = np.asarray(p0, float).copy()
    p0[p0 <= 0] = 1e-12
    nparam = len(p0)
    fixed = np.zeros(nparam, bool) if fixed is None else np.asarray(fixed, bool)
    free = ~fixed
    if not free.any():
        raise ValueError("Tất cả tham số đều bị cố định.")
    kinds = circuit.param_kinds
    zmax = float(np.max(np.abs(zz)))
    wmax = 2 * np.pi * float(np.max(f))
    bnd = {"R": (1e-9, 1e3 * zmax), "C": (1e-15, 1e4), "Q": (1e-15, 1e4), "L": (1e-15, 1.0),
           "Aw": (1e-9, 1e3 * zmax * np.sqrt(wmax)), "T": (1e-9, 1e8), "n": (0.2, 1.0)}
    lo = np.log([bnd[k][0] for k in kinds])
    hi = np.log([bnd[k][1] for k in kinds])
    p0 = np.clip(p0, np.exp(lo) * (1 + 1e-9), np.exp(hi) * (1 - 1e-9))
    wts = np.abs(zz) if weighting == "modulus" else np.ones(len(zz))
    base = p0.copy()

    def unpack(theta):
        p = base.copy()
        p[free] = np.exp(theta)
        return p

    def resid(theta):
        zf = circuit.impedance(unpack(theta), f)
        r = (zf - zz) / wts
        out = np.concatenate([r.real, r.imag])
        return np.where(np.isfinite(out), out, 1e6)

    def run(pstart):
        th = np.clip(np.log(pstart[free]), lo[free] + 1e-9, hi[free] - 1e-9)
        return least_squares(resid, th, bounds=(lo[free], hi[free]), method="trf", max_nfev=5000,
                             x_scale="jac", ftol=1e-12, xtol=1e-12, gtol=1e-12)

    starts = [p0]
    if multistart:
        is_cap = np.array([k in ("C", "Q") for k in kinds])
        is_r = np.array([k == "R" for k in kinds])
        for fc, fr in ((0.1, 1.0), (10.0, 1.0), (1.0, 0.5), (1.0, 2.0), (0.3, 0.7), (3.0, 1.5)):
            ps = p0.copy()
            ps[is_cap & free] *= fc
            ps[is_r & free] *= fr
            starts.append(np.clip(ps, np.exp(lo) * (1 + 1e-9), np.exp(hi) * (1 - 1e-9)))
    res = None
    for ps in starts:
        try:
            r_ = run(ps)
        except Exception:  # pragma: no cover
            continue
        if res is None or r_.cost < res.cost:
            res = r_
    if res is None:
        raise RuntimeError("Fit thất bại.")
    p = unpack(res.x)
    dof = max(2 * len(f) - free.sum(), 1)
    chi2 = 2 * res.cost / dof
    rel_err = np.full(nparam, np.nan)
    try:
        J = res.jac
        cov = np.linalg.pinv(J.T @ J) * chi2
        rel_err[free] = np.sqrt(np.clip(np.diag(cov), 0, None)) * 100.0  # % (log-space -> relative)
    except Exception:  # pragma: no cover
        pass
    zfit_all = circuit.impedance(p, freq)
    # derived quantities for R||CPE pairs (Brug effective capacitance, characteristic frequency)
    derived = []
    pd_map = dict(zip(circuit.param_names, p))
    for rname, cname in circuit.rc_pairs():
        R = pd_map[rname]
        if cname.startswith("CPE"):
            Q, n = pd_map[cname + "_Q"], pd_map[cname + "_n"]
            C_eff = Q ** (1 / n) * R ** ((1 - n) / n)
            tau = (R * Q) ** (1 / n)
        else:
            C_eff = pd_map[cname]
            tau = R * C_eff
        derived.append({"Cặp": f"{rname} || {cname}", "R (Ω)": R, "C_eff (F)": C_eff, "τ (s)": tau,
                        "f đặc trưng (Hz)": 1 / (2 * np.pi * tau)})
    return {"params": p, "names": circuit.param_names, "rel_err_pct": rel_err, "chi2": chi2,
            "success": res.success, "message": res.message, "z_fit": zfit_all, "mask": sel,
            "derived": pd.DataFrame(derived)}


def params_table(circuit: Circuit, p, rel_err=None) -> pd.DataFrame:
    rows = []
    for i, (n, k) in enumerate(zip(circuit.param_names, circuit.param_kinds)):
        rows.append({"Tham số": n, "Giá trị": p[i], "Đơn vị": PARAM_UNITS.get(k, ""),
                     "Sai số (%)": None if rel_err is None else rel_err[i]})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------
# Lin-KK (Schönleber et al., Electrochim. Acta 131 (2014) 20)
# --------------------------------------------------------------------------------------
def lin_kk(freq, z, c: float = 0.85, max_M: int = 60, add_inductance: bool = True,
           add_capacitance: bool = True) -> Dict:
    freq = np.asarray(freq, float)
    z = np.asarray(z, complex)
    w = 2 * np.pi * freq
    tmin, tmax = 1 / w.max(), 1 / w.min()
    wts = 1 / np.abs(z)
    result = None
    for M in range(2, max_M + 1):
        taus = np.geomspace(tmin, tmax, M)
        cols = [np.ones_like(w, dtype=complex)] + [1 / (1 + 1j * w * t) for t in taus]
        if add_inductance:
            cols.append(1j * w)
        if add_capacitance:  # series capacitor (diffusion / blocking tail), coefficient = 1/C
            cols.append(1 / (1j * w))
        A = np.column_stack(cols)
        Aw = A * wts[:, None]
        Ab = np.vstack([Aw.real, Aw.imag])
        b = np.concatenate([(z * wts).real, (z * wts).imag])
        x, *_ = np.linalg.lstsq(Ab, b, rcond=None)
        Rk = x[1:M + 1]
        pos = np.sum(np.abs(Rk[Rk >= 0]))
        neg = np.sum(np.abs(Rk[Rk < 0]))
        mu = 1 - neg / pos if pos > 0 else 0
        result = (M, mu, A @ x)
        if mu <= c:
            break
    M, mu, zf = result
    absz = np.abs(z)
    return {"M": M, "mu": mu, "z_fit": zf, "res_re_pct": (z.real - zf.real) / absz * 100,
            "res_im_pct": (z.imag - zf.imag) / absz * 100}


def capacitive_points(z: np.ndarray) -> np.ndarray:
    """Mask of the points with Z'' ≤ 0. The points above the real axis at very high frequency come from the cables and
    the instrument and distort the fit of a circuit without L. All points are kept if fewer than 5 would be left."""
    keep = np.asarray(z).imag <= 0
    return keep if keep.sum() >= 5 else np.ones(len(keep), dtype=bool)


def hf_intercept(freq, z) -> float:
    """High-frequency real-axis intercept (R_s) by interpolating where Z'' crosses 0."""
    freq = np.asarray(freq, float)
    z = np.asarray(z, complex)
    order = np.argsort(freq)[::-1]
    zre, zim = z.real[order], z.imag[order]
    for i in range(len(zim) - 1):
        if zim[i] >= 0 > zim[i + 1] or zim[i] > 0 >= zim[i + 1]:
            t = zim[i] / (zim[i] - zim[i + 1])
            return float(zre[i] + t * (zre[i + 1] - zre[i]))
    return float(zre[0])
