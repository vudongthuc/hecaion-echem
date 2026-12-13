"""Synthetic but physically consistent demo data (known parameters -> used in tests too)."""
from __future__ import annotations

import os
from typing import Dict, List

import numpy as np
import pandas as pd

from .eis import Circuit

RNG = np.random.default_rng(7)


# --------------------------------------------------------------------------------------
# EIS
# --------------------------------------------------------------------------------------
def eis_spectrum(circuit: str, params, fmax=1e5, fmin=1e-2, ppd=10, noise=0.005, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = int(round(np.log10(fmax / fmin) * ppd)) + 1
    f = np.geomspace(fmax, fmin, n)
    z = Circuit(circuit).impedance(params, f)
    z = z + noise * np.abs(z) * (rng.standard_normal(n) + 1j * rng.standard_normal(n)) / np.sqrt(2)
    return pd.DataFrame({"freq": f, "z_re": z.real, "z_im": z.imag})


EIS_SOC_CIRCUIT = "R0-p(R1,CPE1)-p(R2,CPE2)-W1"


def eis_soc_series() -> List[Dict]:
    out = []
    for k, soc in enumerate(range(0, 101, 10)):
        R2 = 18 + 45 * ((soc - 55) / 55) ** 2
        R1 = 12 + 0.04 * soc
        p = [4.5, R1, 2e-5, 0.92, R2, 2e-3, 0.82, 6.0 + 0.05 * abs(soc - 50)]
        df = eis_spectrum(EIS_SOC_CIRCUIT, p, seed=100 + k)
        out.append({"name": f"EIS_SOC{soc}", "df": df, "meta": {"label": "SOC (%)", "label_value": soc,
                                                                  "true_params": p}})
    return out


# --------------------------------------------------------------------------------------
# CV
# --------------------------------------------------------------------------------------
CV_K1 = 0.15   # A/(V/s)      capacitive
CV_K2 = 0.05   # A/(V/s)^0.5  diffusion


def cv_curve(v_mVs: float, E_lo=2.8, E_hi=4.0, E0=3.43, n_cycles=3, dE=0.001, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    v = v_mVs * 1e-3
    up = np.arange(E_lo, E_hi, dE)
    down = np.arange(E_hi, E_lo, -dE)
    shift = 0.025 + 0.035 * np.log10(v_mVs / 0.1 + 1)
    Epa, Epc = E0 + shift, E0 - shift
    w = 0.035 + 0.01 * np.log10(v_mVs / 0.1 + 1)
    Es, Is, cyc = [], [], []
    for c in range(1, n_cycles + 1):
        fade = 1.0 if c > 1 else 1.08
        ia = CV_K2 * np.sqrt(v) * fade / np.cosh((up - Epa) / w) ** 2 + CV_K1 * v
        ic = -CV_K2 * np.sqrt(v) * fade * 0.95 / np.cosh((down - Epc) / w) ** 2 - CV_K1 * v
        Es += [up, down]
        Is += [ia, ic]
        cyc += [np.full(len(up), c), np.full(len(down), c)]
    E = np.concatenate(Es)
    I = np.concatenate(Is)
    I = I + rng.normal(0, 0.003 * np.max(np.abs(I)), len(I))
    t = np.arange(len(E)) * dE / v
    return pd.DataFrame({"potential": E, "current": I, "time": t, "cycle": np.concatenate(cyc)})


CV_RATES = [0.1, 0.2, 0.5, 1.0, 2.0]


# --------------------------------------------------------------------------------------
# LSV
# --------------------------------------------------------------------------------------
def lsv_esw(area=1.13, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    E = np.arange(3.0, 6.0, 0.002)
    j = 2e-4 + 0.01 * np.exp((E - 4.8) / 0.08)  # mA/cm2
    j = np.minimum(j, 5.0) + rng.normal(0, 3e-5, len(E))
    I = j * area * 1e-3
    return pd.DataFrame({"potential": E, "current": I, "time": (E - E[0]) / 1e-3})


BV_TRUE = {"i0": 5e-4, "aa": 0.5, "ac": 0.5, "Ru": 2.0}


def lsv_bv(seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    f = 96485.332 / (8.314462 * 298.15)
    eta = np.linspace(-0.15, 0.15, 301)
    i = BV_TRUE["i0"] * (np.exp(BV_TRUE["aa"] * f * eta) - np.exp(-BV_TRUE["ac"] * f * eta))
    E = eta + i * BV_TRUE["Ru"]
    i = i * (1 + rng.normal(0, 0.005, len(i)))
    return pd.DataFrame({"potential": E, "current": i, "time": np.arange(len(E)) * 1.0})


# --------------------------------------------------------------------------------------
# OCV model used for GCD and GITT
# --------------------------------------------------------------------------------------
def ocv(s):
    s = np.clip(s, 0, 1)
    return (3.52 + 0.30 * s + 0.07 * np.tanh((s - 0.25) / 0.035) + 0.06 * np.tanh((s - 0.58) / 0.04)
            + 0.08 * np.tanh((s - 0.85) / 0.03) - 0.35 * np.exp(-s / 0.025) + 0.25 * np.exp((s - 1) / 0.02))


GCD_MASS_MG = 10.0


def gcd_cycling(n_cycles=40, Q0=2.0, I_mA=0.4, R0=25.0, pts=300, rest_s=600, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t0 = 0.0
    T, V, I, C = [], [], [], []
    for n in range(1, n_cycles + 1):
        Qn = Q0 * (1 - 0.003 * (n - 1) - 1.5e-5 * (n - 1) ** 2)
        Rn = R0 * (1 + 0.025 * (n - 1))
        s_lo, s_hi = 0.02, 0.98
        dur = (s_hi - s_lo) * Qn / I_mA * 3600
        tt = np.linspace(0, dur, pts)
        # charge
        s = s_lo + (s_hi - s_lo) * tt / dur
        T.append(t0 + tt); V.append(ocv(s) + I_mA * 1e-3 * Rn * (1 + 0.5 * (1 - np.exp(-tt / 600))))
        I.append(np.full(pts, I_mA * 1e-3)); C.append(np.full(pts, n))
        t0 += dur
        tr = np.linspace(0, rest_s, 20)[1:]
        T.append(t0 + tr); V.append(ocv(s_hi) + 0.01 * np.exp(-tr / 120)); I.append(np.zeros(len(tr)))
        C.append(np.full(len(tr), n)); t0 += rest_s
        # discharge
        s = s_hi - (s_hi - s_lo) * tt / dur
        T.append(t0 + tt); V.append(ocv(s) - I_mA * 1e-3 * Rn * (1 + 0.5 * (1 - np.exp(-tt / 600))))
        I.append(np.full(pts, -I_mA * 1e-3)); C.append(np.full(pts, n))
        t0 += dur
        T.append(t0 + tr); V.append(ocv(s_lo) - 0.01 * np.exp(-tr / 120)); I.append(np.zeros(len(tr)))
        C.append(np.full(len(tr), n)); t0 += rest_s
    V = np.concatenate(V)
    V = V + rng.normal(0, 4e-4, len(V))
    return pd.DataFrame({"time": np.concatenate(T), "voltage": V, "current": np.concatenate(I),
                         "cycle": np.concatenate(C).astype(int)})


# --------------------------------------------------------------------------------------
# GITT
# --------------------------------------------------------------------------------------
GITT_L_CM = 1e-3
GITT_TAU = 600.0


def gitt_D_true(s):
    return 1e-10 * (1 - 0.85 * np.exp(-((s - 0.25) / 0.05) ** 2) - 0.8 * np.exp(-((s - 0.58) / 0.05) ** 2)
                    - 0.85 * np.exp(-((s - 0.85) / 0.04) ** 2))


def gitt_data(Q0=2.0, I_mA=0.2, tau=GITT_TAU, rest=3600.0, R_ohm=30.0, L=GITT_L_CM, s_start=0.03,
              s_end=0.97, both=True, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    ds = I_mA * tau / 3600 / Q0
    T, V, I = [], [], []
    t0 = 0.0
    s = s_start
    tp = np.linspace(0, tau, 61)
    tr = np.linspace(0, rest, 61)[1:]
    # initial rest
    T.append(np.linspace(0, 600, 11)); V.append(np.full(11, ocv(s))); I.append(np.zeros(11)); t0 = 600.0
    directions = [1] + ([-1] if both else [])
    for sign in directions:
        while (sign > 0 and s + ds <= s_end) or (sign < 0 and s - ds >= s_start):
            s0, s1 = s, s + sign * ds
            dEs = ocv(s1) - ocv(s0)
            D = gitt_D_true(0.5 * (s0 + s1))
            dEt = dEs * np.sqrt(4 * L ** 2 / (np.pi * tau * D))
            beta = dEt / np.sqrt(tau)
            Vp = ocv(s0) + sign * I_mA * 1e-3 * R_ohm + beta * np.sqrt(tp)
            T.append(t0 + tp + 1e-3); V.append(Vp); I.append(np.full(len(tp), sign * I_mA * 1e-3))
            t0 += tau
            Vr = ocv(s1) + (ocv(s0) + dEt - ocv(s1)) * np.exp(-tr / 350)
            T.append(t0 + tr); V.append(Vr); I.append(np.zeros(len(tr)))
            t0 += rest
            s = s1
    V = np.concatenate(V) + rng.normal(0, 5e-5, sum(len(v) for v in V))
    return pd.DataFrame({"time": np.concatenate(T), "voltage": V, "current": np.concatenate(I)})


# --------------------------------------------------------------------------------------
# HPPC (hybrid pulse power characterisation) of a 2.5 Ah cell: R0(SoC) + R1||C1 equivalent circuit
# --------------------------------------------------------------------------------------
HPPC_Q_MAH = 2500.0
HPPC_R1, HPPC_TAU1 = 0.012, 24.0          # Ω, s
HPPC_V_MIN, HPPC_V_MAX = 2.5, 4.2


def hppc_r0(s):
    """Ohmic resistance (Ω) of the simulated cell versus SoC (0–1): higher when the cell is nearly empty."""
    s = np.asarray(s, float)
    return 0.028 + 0.020 * np.exp(-s / 0.10) + 0.004 * np.exp((s - 1) / 0.08)


def hppc_ocv(s):
    """OCV of the simulated cell, 4.20 V when full."""
    return ocv(s) - 0.08


def hppc_test(Q_mAh=HPPC_Q_MAH, pulse_s=10.0, seed=None) -> pd.DataFrame:
    """HPPC test after Ha et al. (2024): from a full cell at rest, nine times: discharge 10 % of the capacity at 1C,
    rest 1 h, discharge pulse at 1C, rest 40 s, charge pulse at 0.75C, rest 40 s. Exact solution of the circuit for a
    piecewise-constant current; 0.1 s sampling around the pulses. Columns time (s), voltage (V), current (A, charge > 0),
    plus the true SoC (0–1) in column soc_true."""
    rng = np.random.default_rng(seed)
    i1c = Q_mAh / 1000.0
    plan = [(600.0, 0.0, 10.0)]
    for _ in range(9):
        plan += [(360.0, -i1c, 1.0), (3600.0, 0.0, 10.0), (pulse_s, -i1c, 0.1), (40.0, 0.0, 0.1),
                 (pulse_s, 0.75 * i1c, 0.1), (40.0, 0.0, 0.1)]
    plan.append((600.0, 0.0, 10.0))
    t, s, v1 = 0.0, 1.0, 0.0
    T, V, I, SOC = [0.0], [hppc_ocv(1.0)], [0.0], [1.0]
    for dur, cur, dt in plan:
        # fine steps first after every change of current, then the step size of the segment
        grid = np.unique(np.r_[np.arange(0.1, min(5.0, dur) + 1e-9, 0.1), np.arange(dt, dur + 1e-9, dt), dur])
        last = 0.0
        for g in grid:
            h = g - last
            last = g
            s += cur * h / (Q_mAh * 3.6)
            a = np.exp(-h / HPPC_TAU1)
            v1 = v1 * a + cur * HPPC_R1 * (1 - a)
            T.append(t + g)
            V.append(hppc_ocv(s) + cur * hppc_r0(s) + v1)
            I.append(cur)
            SOC.append(s)
        t += dur
    V = np.asarray(V) + rng.normal(0, 1e-4, len(V))
    return pd.DataFrame({"time": T, "voltage": V, "current": I, "soc_true": SOC})


# --------------------------------------------------------------------------------------
# Transference number (symmetric Li|electrolyte|Li cell)
# --------------------------------------------------------------------------------------
TPLUS_TRUE = {"t+": 0.40, "Rb": 25.0, "R0": 300.0, "Rss": 330.0, "T": 298.15}


def tplus_currents(dV: float, Rb: float, R0: float, Rss: float, t_plus: float):
    """I0 and Iss of an ideal symmetric cell with linear (ohmic) interfaces.

    t = 0:      ΔV = I0 (R_b + R_0)
    steady:     ΔV = Iss (R_b / t+ + R_ss)    (concentration polarisation adds R_b (1 − t+)/t+)
    The Bruce–Vincent equation returns exactly t+ for these currents.
    """
    return dV / (Rb + R0), dV / (Rb / t_plus + Rss)


def chrono_tplus(dV=0.010, seed=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    p = TPLUS_TRUE
    I0, Iss = tplus_currents(dV, p["Rb"], p["R0"], p["Rss"], p["t+"])
    t = np.arange(0, 4 * 3600 + 1, 5.0)
    I = Iss + (I0 - Iss) * (0.55 * np.exp(-t / 250) + 0.45 * np.exp(-t / 2500))
    I = I + rng.normal(0, 0.003 * Iss, len(t))
    return pd.DataFrame({"time": t, "current": I})


def eis_symmetric(R_int: float, seed=None) -> pd.DataFrame:
    return eis_spectrum("R0-p(R1,CPE1)", [TPLUS_TRUE["Rb"], R_int, 4e-6, 0.9], fmax=1e6, fmin=0.1, seed=seed,
                        noise=0.003)


# --------------------------------------------------------------------------------------
# Collect everything for the app & write sample files
# --------------------------------------------------------------------------------------
def all_demo() -> List[Dict]:
    """The simulated part of the example workspace (the other methods use measured files: echem/samples.py).
    List of {'name','kind','df','meta'} ready to become Dataset objects."""
    items = []
    for k, v in enumerate(CV_RATES):
        items.append({"name": f"CV_{v}mVs", "kind": "CV", "df": cv_curve(v, seed=200 + k),
                      "meta": {"scan_rate_mVs": v, "label": "v (mV/s)", "label_value": v, "area_cm2": 1.13}})
    items.append({"name": "GCD_40cycles", "kind": "GCD", "df": gcd_cycling(seed=5),
                  "meta": {"mass_mg": GCD_MASS_MG, "area_cm2": 1.13, "default_for": ["state", "soh"]}})
    h = hppc_test(seed=11)
    items.append({"name": "HPPC_2.5Ah", "kind": "HPPC", "df": h[["time", "voltage", "current"]],
                  "meta": {"q_nom_mAh": HPPC_Q_MAH, "v_min": HPPC_V_MIN, "v_max": HPPC_V_MAX,
                           "default_for": ["hppc", "state"]}})
    return items


def write_sample_files(folder: str, extra: bool = False) -> List[str]:
    """Raw files that look like instrument exports (to practise the importer): the simulated files of sample_data/.
    extra=True also writes files only the tests use (EIS vs SOC in an EC-Lab-like format, GITT, CA and EIS of a
    symmetric cell, LSV), with other separators and units."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for d in (eis_soc_series() if extra else []):
        df = d["df"]
        raw = pd.DataFrame({"freq/Hz": df["freq"], "Re(Z)/Ohm": df["z_re"], "-Im(Z)/Ohm": -df["z_im"],
                            "|Z|/Ohm": np.hypot(df["z_re"], df["z_im"])})
        p = os.path.join(folder, f"{d['name']}.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("EC-Lab ASCII FILE (demo)\nNb header lines : 4\nSOC = %s %%\n" % d["meta"]["label_value"])
            raw.to_csv(fh, sep="\t", index=False, float_format="%.6e")
        paths.append(p)
    for k, v in enumerate(CV_RATES):
        df = cv_curve(v, seed=200 + k)
        raw = pd.DataFrame({"time/s": df["time"], "Ewe/V": df["potential"], "<I>/mA": df["current"] * 1e3,
                            "cycle number": df["cycle"]})
        p = os.path.join(folder, f"CV_{v}mVs.csv")
        raw.to_csv(p, index=False, float_format="%.6g")
        paths.append(p)
    g = gcd_cycling(seed=5)
    raw = pd.DataFrame({"Cycle Index": g["cycle"], "Test Time(s)": g["time"], "Current(mA)": g["current"] * 1e3,
                        "Voltage(V)": g["voltage"]})
    p = os.path.join(folder, "GCD_40cycles.xlsx")
    raw.to_excel(p, index=False, sheet_name="record")
    paths.append(p)
    h = hppc_test(seed=11)
    p = os.path.join(folder, "HPPC_2.5Ah.csv")
    pd.DataFrame({"Test Time(s)": h["time"], "Current(A)": h["current"], "Voltage(V)": h["voltage"]}).to_csv(
        p, index=False, float_format="%.6f")
    paths.append(p)
    if not extra:
        return paths
    gt = gitt_data(seed=6)
    p = os.path.join(folder, "GITT.csv")
    pd.DataFrame({"time/s": gt["time"], "Ewe/V": gt["voltage"], "I/mA": gt["current"] * 1e3}).to_csv(
        p, index=False, float_format="%.7g")
    paths.append(p)
    ca = chrono_tplus(seed=8)
    p = os.path.join(folder, "CA_tplus_10mV.csv")
    pd.DataFrame({"time/s": ca["time"], "I/uA": ca["current"] * 1e6}).to_csv(p, index=False, float_format="%.6g")
    paths.append(p)
    for nm, R in (("EIS_LiLi_truoc", TPLUS_TRUE["R0"]), ("EIS_LiLi_sau", TPLUS_TRUE["Rss"])):
        df = eis_symmetric(R, seed=9 if "truoc" in nm else 10)
        p = os.path.join(folder, f"{nm}.csv")
        pd.DataFrame({"Freq (Hz)": df["freq"], "Zreal (ohm)": df["z_re"], "Zimag (ohm)": df["z_im"]}).to_csv(
            p, index=False, float_format="%.6e", sep=";")
        paths.append(p)
    lsv = lsv_esw(seed=3)
    p = os.path.join(folder, "LSV_ESW.txt")
    pd.DataFrame({"Ewe/V": lsv["potential"], "<I>/mA": lsv["current"] * 1e3}).to_csv(
        p, sep="\t", index=False, float_format="%.6e")
    paths.append(p)
    return paths
