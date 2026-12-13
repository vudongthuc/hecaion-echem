"""Self-checks: every algorithm must recover the parameters used to build the synthetic data.

Run:  .venv/bin/python tests/test_algorithms.py
"""
import io as _io
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from echem import cv, dqdv, drt, eis, gcd, gitt, io, lsv, samples, state, synthetic, transference  # noqa: E402

RESULTS = []


def check(name, cond, info=""):
    RESULTS.append((name, bool(cond), info))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info else ""))


def test_eis_fit():
    s = synthetic.eis_soc_series()[5]
    df, true = s["df"], np.array(s["meta"]["true_params"])
    c = eis.Circuit(synthetic.EIS_SOC_CIRCUIT)
    z = df.z_re.values + 1j * df.z_im.values
    p0 = eis.initial_guess(c, df.freq.values, z)
    r = eis.fit_circuit(c, df.freq.values, z, p0)
    rel = np.abs(r["params"] - true) / true
    check("EIS circuit fit recovers R0,R1,R2", np.all(rel[[0, 1, 4]] < 0.08),
          "rel err " + ", ".join(f"{x:.3f}" for x in rel))
    kk = eis.lin_kk(df.freq.values, z)
    check("Lin-KK residuals small (<2%)", np.max(np.abs(kk["res_re_pct"])) < 2.0, f"M={kk['M']} mu={kk['mu']:.2f}")


def test_drt():
    # single R||C -> DRT peak at tau = RC, area = R
    R, C = 50.0, 1e-4
    f = np.geomspace(1e5, 1e-2, 71)
    w = 2 * np.pi * f
    z = 5 + R / (1 + 1j * w * R * C)
    t0 = time.time()
    r = drt.compute_drt(f, z.real, z.imag, lam=1e-4)
    dt = time.time() - t0
    pk = drt.find_drt_peaks(r["tau"], r["gamma"])
    tau_pk = pk["τ (s)"].iloc[int(np.argmax(pk["γ (Ω)"]))]
    check("DRT peak at τ = RC", abs(np.log10(tau_pk / (R * C))) < 0.1, f"τ={tau_pk:.3g} vs {R * C:.3g}")
    check("DRT R_pol ≈ R and R_inf ≈ 5", abs(r["R_pol"] - R) / R < 0.05 and abs(r["R_inf"] - 5) < 0.5,
          f"Rpol={r['R_pol']:.2f} Rinf={r['R_inf']:.2f} time={dt:.2f}s")
    scan = drt.lambda_reim_scan(f, z.real, z.imag, [1e-5, 1e-3, 1e-1])
    check("DRT λ scan runs", len(scan) == 3)
    s = synthetic.eis_soc_series()
    tau, G, tab = drt.drt_map([{"freq": d["df"].freq.values, "z_re": d["df"].z_re.values,
                                "z_im": d["df"].z_im.values, "label": d["meta"]["label_value"]} for d in s], 1e-3)
    check("DRT map shape", G.shape == (len(s), len(tau)), str(G.shape))


def test_cv():
    curves = []
    ips = []
    for v in synthetic.CV_RATES:
        df = synthetic.cv_curve(v, seed=1)
        g = df[df.cycle == 2]
        curves.append({"v": v * 1e-3, "E": g.potential.values, "I": g.current.values})
        tab = cv.cycle_table(df)
        ips.append(tab.loc[tab["Chu kỳ"] == 2, "ipa (A)"].iloc[0])
    # auto cycle detection
    df = synthetic.cv_curve(0.5)
    auto = cv.assign_cycles(df.potential.values)
    check("CV auto cycle count = 3", auto.max() == 3, str(auto.max()))
    res = cv.dunn_analysis(curves)
    k1_med = np.median(res["anodic"]["k1"])
    check("Dunn k1 recovered", abs(k1_med - synthetic.CV_K1) / synthetic.CV_K1 < 0.15, f"k1={k1_med:.4f}")
    bv = cv.b_value(np.array(synthetic.CV_RATES) * 1e-3, ips)
    check("b-value between 0.5 and 0.6", 0.5 <= bv["b"] <= 0.62, f"b={bv['b']:.3f}")
    rs = cv.randles_sevcik(np.array(synthetic.CV_RATES) * 1e-3, ips, 1, 1.13, 0.02)
    check("Randles-Sevcik D finite", np.isfinite(rs["D (cm²/s)"]) and rs["R²"] > 0.98, f"{rs['D (cm²/s)']:.3e}")


def test_lsv():
    df = synthetic.lsv_esw()
    j = df.current.values / 1.13 * 1e3
    e = lsv.onset_threshold(df.potential.values, j, 0.01)
    check("LSV onset (0.01 mA/cm²) ≈ 4.8 V", abs(e - 4.8) < 0.02, f"{e:.3f}")
    d = synthetic.lsv_bv()
    r = lsv.butler_volmer_fit(d.potential.values, d.current.values, 0.0, R_u=synthetic.BV_TRUE["Ru"])
    check("BV fit i0", abs(r["i0 (A)"] - 5e-4) / 5e-4 < 0.05, f"i0={r['i0 (A)']:.3e} αa={r['αa']:.3f}")
    r2 = lsv.butler_volmer_fit(d.potential.values, d.current.values, 0.0, fit_Ru=True)
    check("BV fit with R_u free", abs(r2["R_u (Ω)"] - 2) < 0.3, f"Ru={r2['R_u (Ω)']:.2f}")


def test_gcd_dqdv():
    df = synthetic.gcd_cycling(n_cycles=10)
    d = gcd.segment_gcd(df, use_cycle_col=False)
    seg = gcd.segments_table(d, mass_mg=10)
    summ = gcd.cycle_summary(seg, mass_mg=10, d=d)
    check("GCD cycle detection = 10", len(summ) == 10, str(len(summ)))
    q1 = summ["Q xả (mAh/g)"].iloc[0]
    check("GCD Q1 ≈ 192 mAh/g", abs(q1 - 0.96 * 200) < 3, f"{q1:.1f}")
    check("GCD CE ≈ 100 %", abs(summ["CE (%)"].iloc[1] - 100) < 1, f"{summ['CE (%)'].iloc[1]:.2f}")
    q, v = gcd.get_curve(d, 1, 1, mass_mg=10, norm="mass")
    r = dqdv.dqdv(q, v, 1, dv=0.005)
    pk = dqdv.dqdv_peaks(r["V"], r["dqdv"], prominence=0.1)
    check("dQ/dV charge peaks found (≥3)", len(pk) >= 3, ", ".join(f"{x:.3f}" for x in pk["V đỉnh (V)"]))
    qd, vd = gcd.get_curve(d, 1, -1, mass_mg=10, norm="mass")
    rd = dqdv.dqdv(qd, vd, -1, dv=0.005)
    check("dQ/dV discharge negative", np.nanmean(rd["dqdv"]) < 0)
    m = dqdv.dqdv_map([r, rd], [1, 2], 0.005)
    check("dQ/dV map", m["Z"].shape[0] == 2)


def test_gitt():
    df = synthetic.gitt_data()
    d = gitt.detect_pulses(df)
    res = gitt.analyze_gitt(d, synthetic.GITT_L_CM)
    ok = res[res["Hướng"].str.startswith("Sạc")]
    s_mid = synthetic.ocv  # noqa
    # compare with true D at each pulse mid-point
    ds = 0.2 * 600 / 3600 / 2.0
    s_mid = 0.03 + ds * (np.arange(len(ok)) + 0.5)
    Dtrue = synthetic.gitt_D_true(s_mid)
    err = np.abs(np.log10(ok["D (cm²/s)"].values / Dtrue))
    check("GITT D recovered (|log err|<0.05)", np.max(err) < 0.05, f"n={len(ok)} max={np.max(err):.3f}")
    res2 = gitt.analyze_gitt(d, synthetic.GITT_L_CM, method="sqrt")
    err2 = np.abs(np.log10(res2[res2["Hướng"].str.startswith("Sạc")]["D (cm²/s)"].values / Dtrue))
    check("GITT √t method", np.median(err2) < 0.1, f"median={np.median(err2):.3f}")


def test_tplus():
    p = synthetic.TPLUS_TRUE
    check("I0 = ΔV/(Rb+R0)", abs(transference.i0_from_ohm(0.01, p["Rb"], p["R0"]) - 0.01 / 325) < 1e-15)
    check("Bruce-Vincent formula (hand value)",
          abs(transference.bruce_vincent(0.010, 30e-6, 12e-6, 100.0, 120.0) - 12 * 7 / (30 * 8.56)) < 1e-12)
    I0, Iss = synthetic.tplus_currents(0.010, p["Rb"], p["R0"], p["Rss"], p["t+"])
    r = transference.compute_all(0.010, I0, Iss, p["R0"], p["Rss"])
    check("Bruce-Vincent recovers t+, the Evans ratio does not", abs(r["t+ (Bruce-Vincent)"] - p["t+"]) < 1e-9
          and abs(r["Iss/I0 (Evans)"] - p["t+"]) > 0.02, f"{r['t+ (Bruce-Vincent)']:.3f} {r['Iss/I0 (Evans)']:.3f}")
    ca = synthetic.chrono_tplus()
    ex = transference.extract_currents(ca.time.values, ca.current.values)
    check("CA Iss extraction", abs(ex["Iss (fit hàm mũ)"] / Iss - 1) < 0.02,
          f"{ex['Iss (fit hàm mũ)'] * 1e6:.3f} µA")
    # EIS of symmetric cell -> R_int
    e = synthetic.eis_symmetric(300.0, seed=1)
    c = eis.Circuit("R0-p(R1,CPE1)")
    z = e.z_re.values + 1j * e.z_im.values
    r = eis.fit_circuit(c, e.freq.values, z, eis.initial_guess(c, e.freq.values, z))
    check("Symmetric cell EIS R_int", abs(r["params"][1] - 300) < 6, f"{r['params'][1]:.1f}")


def test_io(tmpdir):
    paths = synthetic.write_sample_files(tmpdir, extra=True)
    for p in paths:
        with open(p, "rb") as fh:
            raw = fh.read()
        df, info = io.read_any(os.path.basename(p), raw)
        name = os.path.basename(p)
        kind = ("EIS" if name.startswith("EIS") else "CV" if name.startswith("CV") else "GCD" if name.startswith("GCD")
                else "GITT" if name.startswith("GITT") else "CA" if name.startswith("CA")
                else "HPPC" if name.startswith("HPPC") else "LSV")
        mp = io.guess_mapping(list(df.columns), kind)
        missing = [f for f, _, req in io.FIELDS[kind] if req and not mp.get(f)]
        units = {f: io.guess_unit(mp.get(f), f) for f, _, _ in io.FIELDS[kind]}
        ok = not missing
        if ok and kind == "EIS":
            neg = io.guess_neg_imag(mp["z_im"], df[mp["z_im"]].values)
            st = io.standardize(df, kind, mp, units, neg_imag=neg)
            ok = (st.z_im < 0).mean() > 0.6
        elif ok:
            st = io.standardize(df, kind, mp, units)
            if kind in ("CV", "LSV", "GCD", "GITT", "CA"):
                ok = st["current"].abs().max() < 0.1  # converted to A
            elif kind == "HPPC":
                ok = 2.4 < st["current"].abs().max() < 2.6 and 4.1 < st["voltage"].max() < 4.3  # a 2.5 Ah cell, in A
        check(f"IO {name}", ok, f"{info['delimiter']} map={mp} units={units}")


def test_cycle_blocks():
    """Excel sheets written cycle by cycle, with capacity and voltage only."""
    q, up, dn = np.linspace(0, 1, 30), np.linspace(3.0, 4.3, 30), np.linspace(4.25, 2.8, 30)
    for head, caps, unit, k in (("第{}循环", ("比容量(mAh/g)", "电压(V)"), "mAh/g", 200), ("Cycle {}", ("Capacity (mAh)",
                                "Voltage (V)"), "mAh", 2.0), ("Chu kỳ {}", ("Capacity/Ah", "Ecell/V"), "Ah", 0.002)):
        cols = []
        for c in (1, 2, 3):
            fade = k * (1 - 0.1 * c)
            x, y = np.r_[q * fade * 1.02, q * fade], np.r_[up, dn]
            cols += [[head.format(c), caps[0], *x], [None, caps[1], *y]]
        buf = _io.BytesIO()
        pd.DataFrame(cols).T.to_excel(buf, header=False, index=False)
        raw, _ = io.read_any("x.xlsx", buf.getvalue())
        mp = io.guess_mapping(list(raw.columns), "GCD")
        units = {f: io.guess_unit(c, f) for f, c in mp.items() if c}
        df = io.standardize(raw, "GCD", mp, units)
        d = gcd.segment_gcd(df)
        st = gcd.segments_table(d)
        f = {"mAh/g": 1, "mAh": 1, "Ah": 1000}[unit]
        want = [k * f * (1 - 0.1 * c) * m for c in (1, 2, 3) for m in (1.02, 1)]
        check(f"Cycle-wise Excel sheet ({head.format('N')}, {unit})", list(st["state"]) == [1, -1] * 3
              and list(st["cycle"]) == [1, 1, 2, 2, 3, 3] and np.allclose(st["Q (mAh)"], want)
              and df.attrs.get("capacity_only") and bool(df.attrs.get("capacity_specific")) == (unit == "mAh/g"),
              f"{list(raw.columns)} {st['Q (mAh)'].round(3).tolist()}")
    # no cycle column: the capacity going back to zero starts the next half-cycle
    df = io.standardize(pd.DataFrame({"Q": np.r_[q, q * 0.9, q * 0.5, q * 0.4], "V": np.r_[up, dn, up, dn]}), "GCD",
                        {"capacity": "Q", "voltage": "V"}, {"capacity": "mAh", "voltage": "V"})
    st = gcd.segments_table(gcd.segment_gcd(df))
    check("Capacity and voltage only, no cycle column", list(st["state"]) == [1, -1, 1, -1]
          and np.allclose(st["Q (mAh)"], [1, 0.9, 0.5, 0.4]), str(st["Q (mAh)"].tolist()))


def test_samples():
    # numbers in file names: a '-' after a letter, digit or bracket is a separator, not a minus sign
    cases = {"EIS_SOC50.txt": 50, "DRT1-Segment45(控制电位EIS)-2.8V.txt": 2.8, "DRT1-Segment81-4V.txt": 4,
             "T_-10C.csv": -10, "CV_0.1mVs.csv": 0.1, "EIS 3,5V.txt": 3.5, "abc.txt": None}
    got = {k: io.number_from_filename(k) for k in cases}
    check("Number from file name", got == cases, str(got))
    # direction of a charge-then-discharge series and its turn
    up_down = [2.8, 3.6, 4.0, 4.7, 4.2, 3.6, 2.8]
    d, turns = drt.sweep_turns(up_down)
    check("Sweep: charge then discharge", list(d) == [1, 1, 1, 1, -1, -1, -1] and turns == [3], f"{list(d)} {turns}")
    d, turns = drt.sweep_turns([0, 10, 10, 20])
    check("Sweep: one way, repeated value", list(d) == [1, 1, 1, 1] and turns == [], f"{list(d)} {turns}")
    # the example workspace: measured EIS, DRT series and Tafel files
    items = samples.measured_demo()
    names = [x["name"] for x in items]
    check("Sample EIS Li//NCM811", names[0] == samples.EIS_NAME and items[0]["meta"]["default_for"] == ["eis"]
          and len(items[0]["df"]) > 60 and (items[0]["df"]["z_im"].tail(20) < 0).all(), names[0])
    series = [x for x in items if x["meta"].get("default_for") == ["drt"]]
    labels = [x["meta"]["label_value"] for x in series]
    t0 = [x["meta"]["t_start"] for x in series]
    check("Sample DRT1: 18 spectra, charge 2.8 → 4.7 V then discharge to 2.8 V",
          len(series) == 18 and labels[0] == 2.8 and labels[8] == 4.7 and labels[-1] == 2.8
          and drt.sweep_turns(labels)[1] == [8] and all(a < b for a, b in zip(t0, t0[1:])), str(labels))
    by_name = {x["name"]: x for x in items}
    taf = by_name[samples.TAFEL_NAME]
    E, i = taf["df"]["potential"].to_numpy(), taf["df"]["current"].to_numpy()
    check("Sample Tafel Li//Li", taf["name"] == samples.TAFEL_NAME and len(E) > 250 and E.min() < -0.1 < 0.1 < E.max()
          and abs(i).max() < 0.01, f"{len(E)} pts, E {E.min():.3f}…{E.max():.3f} V")
    r = lsv.tafel_fit(E, i, (0.06, 0.15), float(E[np.argmin(abs(i))]))
    check("Sample Tafel fit runs", "error" not in r and r["R²"] > 0.9, str({k: r.get(k) for k in ("α", "R²")}))
    L = by_name[samples.LSV_NAME]
    E, i = L["df"]["potential"].to_numpy(), L["df"]["current"].to_numpy()
    check("Sample LSV: 2.65 → 6.0 V at 0.1 mV/s, the rest before the scan left out, current in A",
          len(E) == 1678 and abs(E[0] - 2.649) < 0.001 and abs(E[-1] - 6.0) < 0.003
          and L["meta"]["scan_rate_mVs"] == 0.1 and 8e-4 < i.max() < 1e-3 and L["meta"]["default_for"] == ["lsv"],
          f"{len(E)} pts, {E[0]:.4f} … {E[-1]:.4f} V, {L['meta']}")
    on = lsv.onset_threshold(E, i * 1e3, 0.01)
    check("Sample LSV onset at 0.01 mA", abs(on - 4.70) < 0.02, f"{on:.3f} V")
    G = by_name[samples.GCD_NAME]
    d = gcd.segment_gcd(G["df"])
    cs = gcd.cycle_summary(gcd.segments_table(d, 1000.0), 1000.0, None, 1, d)
    check("Sample GCD-NCM811: cycle-wise Excel file, 736 charge-discharge cycles, capacity per gram",
          len(cs) == 736 and G["meta"].get("capacity_only") and G["meta"].get("capacity_specific")
          and np.allclose(cs.loc[[0, 1, 100, 735], "Q xả (mAh/g)"], [215.067, 215.1755, 151.2319, 34.1413], atol=1e-3)
          and abs(cs.loc[0, "Q sạc (mAh/g)"] - 233.909) < 1e-3 and (cs["Q sạc (mAh/g)"] > 0).all()
          and list(np.unique(d["state"])) == [-1, 1], str(cs.iloc[0].to_dict()))
    q, v = gcd.get_curve(d, 2, -1, 1000.0, None, "mass")
    check("Sample GCD-NCM811: discharge of cycle 2 runs from 4.3 to 2.8 V", v[0] > 4.28 and abs(v[-1] - 2.8) < 0.01
          and q[0] == 0 and (np.diff(q) >= 0).all(), f"{v[0]:.3f} … {v[-1]:.3f} V, {q[-1]:.2f} mAh/g")
    T = by_name[samples.GITT_NAME]["df"]
    res = gitt.analyze_gitt(gitt.detect_pulses(T), 5e-4)
    nch = int(res["Hướng"].str.startswith("Sạc").sum())
    check("Sample GITT: 47 charge and 25 discharge pulses of 20 min, 2.7 … 4.5 V", (nch, len(res) - nch) == (47, 25)
          and abs(res["τ (s)"].median() - 1200) < 1 and T["voltage"].min() > 2.69 and T["voltage"].max() < 4.51
          and res["D (cm²/s)"].median() > 0, f"{nch} + {len(res) - nch}, D {res['D (cm²/s)'].median():.2e}")
    tp = {x["meta"]["default_for"][0]: x for x in items if x["meta"]["default_for"][0].startswith("tplus")}
    check("Sample t+: EIS before, EIS after, CA", sorted(tp) == ["tplus", "tplus_after", "tplus_before"]
          and tp["tplus"]["kind"] == "CA" and abs(tp["tplus"]["meta"]["dV_mV"] - 9.52) < 0.01, str(sorted(tp)))
    R = {}
    for k in ("tplus_before", "tplus_after"):
        d = tp[k]["df"]
        f, z = d["freq"].to_numpy(), d["z_re"].to_numpy() + 1j * d["z_im"].to_numpy()
        keep = eis.capacitive_points(z)
        c = eis.Circuit("R0-p(R1,CPE1)")
        fit_all = eis.fit_circuit(c, f, z, eis.initial_guess(c, f, z))
        f, z = f[keep], z[keep]
        fit = eis.fit_circuit(c, f, z, eis.initial_guess(c, f, z))
        R[k] = fit["params"][:2]
        check(f"Sample t+ {k}: 3 inductive points left out, better fit", (~keep).sum() == 3
              and fit["chi2"] < fit_all["chi2"] / 5, f"χ² {fit_all['chi2']:.4f} → {fit['chi2']:.4f}")
    ca = tp["tplus"]["df"]
    ex = transference.extract_currents(ca["time"].to_numpy(), ca["current"].to_numpy())
    t = transference.bruce_vincent(tp["tplus"]["meta"]["dV_mV"] * 1e-3, ex["I0 (cực đại)"],
                                   ex["Iss (trung bình đuôi)"], R["tplus_before"][1], R["tplus_after"][1])
    check("All points kept when nearly all are inductive",
          eis.capacitive_points(np.array([1 + 1j] * 8 + [1 - 1j] * 4)).all())
    check("Sample t+: R_0 ≈ 437 Ω < R_ss ≈ 461 Ω, I_0 ≈ 21 µA > I_ss ≈ 17.6 µA, t+ ≈ 0.21",
          abs(R["tplus_before"][1] - 437.4) < 3 and abs(R["tplus_after"][1] - 461.2) < 3
          and abs(ex["I0 (cực đại)"] * 1e6 - 20.98) < 0.1 and abs(ex["Iss (trung bình đuôi)"] * 1e6 - 17.6) < 0.1
          and abs(t - 0.207) < 0.02, f"t+ = {t:.3f}")
    demo = samples.all_demo()
    check("Example workspace: old t+ and LSV sets gone",
          not {"LSV_ESW", "Mẫu LSV", "CA_tplus_10mV", "EIS_LiLi_truoc", "EIS_LiLi_sau"} & {x["name"] for x in demo}
          and all(os.path.exists(os.path.join(samples.SAMPLE_DIR, x["meta"]["source"])) for x in items
                  if x["meta"].get("default_for") != ["drt"]))
    check("Example workspace: unique names", len({x["name"] for x in demo}) == len(demo), str(len(demo)))
    # DRT of the measured spectra: the inductive points at 1 MHz (Z'' > 0, real part falling with frequency) pull
    # R_inf to 0; without them R_inf lies between 0 and the measured intercept and R_pol barely moves
    ok, info = True, []
    for it in (series[0], series[8], series[-1]):
        d = it["df"]
        f, a, b = d["freq"].to_numpy(), d["z_re"].to_numpy(), d["z_im"].to_numpy()
        rs = eis.hf_intercept(f, a + 1j * b)
        r0 = drt.compute_drt(f, a, b, lam=1e-3)
        r1 = drt.compute_drt(f, a, b, lam=1e-3, drop_inductive=True)
        ok &= (r1["n_dropped"] > 0 and 0.5 < r1["R_inf"] <= rs and abs(r1["R_pol"] / r0["R_pol"] - 1) < 0.02)
        info.append(f"R_inf {r0['R_inf']:.2f}→{r1['R_inf']:.2f} (R_s {rs:.2f}), dropped {r1['n_dropped']}")
    check("DRT: dropping Z'' > 0 points gives 0 < R_inf ≤ R_s", ok, "; ".join(info))
    data = [{"freq": x["df"]["freq"].to_numpy(), "z_re": x["df"]["z_re"].to_numpy(),
             "z_im": x["df"]["z_im"].to_numpy(), "label": x["meta"]["label_value"]} for x in series[:3]]
    _, _, tab = drt.drt_map(data, 1e-3, drop_inductive=True)
    one = [drt.compute_drt(d["freq"], d["z_re"], d["z_im"], lam=1e-3, drop_inductive=True)["R_inf"] for d in data]
    check("DRT map gives the same R_inf as a single DRT", np.allclose(tab["R_inf (Ω)"].to_numpy(), one, atol=1e-6),
          f"{np.round(tab['R_inf (Ω)'].to_numpy(), 3)} vs {np.round(one, 3)}")
    e = synthetic.eis_soc_series()[5]["df"]
    r0 = drt.compute_drt(e.freq, e.z_re, e.z_im, lam=1e-3)
    r1 = drt.compute_drt(e.freq, e.z_re, e.z_im, lam=1e-3, drop_inductive=True)
    check("DRT: no Z'' > 0 points → nothing dropped, same result", r1["n_dropped"] == 0
          and abs(r1["R_inf"] - r0["R_inf"]) < 1e-9, f"{r0['R_inf']:.3f}")


def test_state():
    """SoC, SoE, SoH and HPPC against the parameters of the simulated cells (echem/state.py)."""
    g = synthetic.gcd_cycling(seed=5)
    d = gcd.segment_gcd(g)
    seg = gcd.segments_table(d)
    sm = gcd.cycle_summary(seg, None, None, 1, d)
    q1, e1 = sm["Q xả (mAh)"].iloc[0], sm["E xả (mWh)"].iloc[0]
    soc0 = state.initial_state_from_steps(d["state"].to_numpy())
    out = state.soc_soe(g["time"], g["current"], g["voltage"], q1, e1, soc0)
    c1 = d["cycle_auto"].to_numpy() == 1
    end_ch = np.flatnonzero(c1 & (d["state"].to_numpy() == 1))[-1]
    end_dis = np.flatnonzero(c1 & (d["state"].to_numpy() == -1))[-1]
    soc, soe = out["SoC (%)"].to_numpy(), out["SoE (%)"].to_numpy()
    check("SoC by Coulomb counting: 0 → 100 → 0 % over the first cycle (Q_ref = Q_dis of cycle 1)",
          soc0 == 0 and abs(soc[end_ch] - 100) < 0.05 and abs(soc[end_dis]) < 0.05,
          f"SoC {soc[end_ch]:.3f} / {soc[end_dis]:.3f} %")
    q1c, v1c = gcd.get_curve(d, 1, -1)
    ref1 = state.ocv_reference(q1c, v1c)
    soe_ref = state.soe_from_soc(soc, ref1)
    drift = soe[-1] - soe_ref[-1]
    check("SoE: 100 → 0 % over the first discharge; energy counting drifts by the charge losses, the SoC-based SoE "
          "does not", abs(soe[end_ch] - sm["E sạc (mWh)"].iloc[0] / e1 * 100) < 0.05 and abs(soe_ref[end_dis]) < 0.05
          and drift > 10, f"counting {soe[-1]:.1f} % vs SoC-based {soe_ref[-1]:.1f} % after 40 cycles")
    n = sm["Chu kỳ"].to_numpy()
    q_true = 1 - 0.003 * (n - 1) - 1.5e-5 * (n - 1) ** 2
    r = sm["IR drop (mV)"].to_numpy() / sm["I xả (mA)"].abs().to_numpy()
    t = state.soh_table(n, sm["Q xả (mAh)"], sm["E xả (mWh)"], r)
    dev_q = np.max(np.abs(t["SoH_Q (%)"].to_numpy() / (q_true * 100) - 1))
    r_true = 25.0 * (1 + 0.025 * (n - 1))
    dev_r = abs(np.median(t["R (Ω)"].to_numpy() / r_true - 1))
    slope = np.polyfit(n, t["R (Ω)"].to_numpy(), 1)[0]
    check("SoH_Q recovers the simulated capacity fade (40 cycles)", dev_q < 1e-3, f"max dev {dev_q * 100:.3f} %")
    check("DC resistance from the IR drop recovers R(n) of the simulated cell (0.4 mV noise on a 10 mV jump)",
          dev_r < 0.02 and abs(slope / (25.0 * 0.025) - 1) < 0.05,
          f"median dev {dev_r * 100:.2f} %, slope {slope:.4f} Ω/cycle (true 0.625)")
    check("SoH_R = 0 % when R reaches 2 × R_ref", abs(state.soh_table([1, 2], [1, 1], r=[1.0, 2.0])["SoH_R (%)"].iloc[-1])
          < 1e-9)
    cyc, eol = np.arange(1, 51), state.eol_cycle(np.arange(1, 51), 100 - 0.5 * np.arange(1, 51), 80.0)
    ext = state.eol_cycle(cyc[:30], 100 - 0.5 * cyc[:30], 80.0)
    check("EOL cycle: interpolated when reached, extrapolated otherwise", eol == (40.0, True)
          and abs(ext[0] - 40.0) < 1e-6 and ext[1] is False, f"{eol} {ext}")
    h = synthetic.hppc_test(seed=11)
    res = state.hppc_analysis(h["time"], h["current"], h["voltage"], synthetic.HPPC_Q_MAH, 100.0,
                              v_min=synthetic.HPPC_V_MIN, v_max=synthetic.HPPC_V_MAX)
    s_at = np.interp(res["t (s)"].to_numpy() - 1e-6, h["time"].to_numpy(), h["soc_true"].to_numpy())
    r0_dev = np.max(np.abs(res["R0 (Ω)"].to_numpy() / synthetic.hppc_r0(s_at) - 1))
    dis = res["sign"].to_numpy() < 0   # after a 1 h rest: no polarisation left before the pulse
    i_d = res["I (A)"].to_numpy()[dis]
    s0 = s_at[dis]
    s1 = s0 + i_d * 9.9 / (synthetic.HPPC_Q_MAH * 3.6)      # 9.9 s from the first point of the pulse to its last
    v10 = (synthetic.hppc_ocv(s1) + i_d * synthetic.hppc_r0(s1)
           + i_d * synthetic.HPPC_R1 * (1 - np.exp(-10.0 / synthetic.HPPC_TAU1)))
    rt_true = np.abs(v10 - synthetic.hppc_ocv(s0)) / np.abs(i_d)
    rt_dev = np.max(np.abs(res["R_t (Ω)"].to_numpy()[dis] / rt_true - 1))
    soc_dev = np.max(np.abs(res["SoC (%)"] - s_at * 100))
    check("HPPC: 9 discharge + 9 charge pulses, SoC at the pulses within 0.05 % (0.1 s sampling at the steps)",
          (res["sign"] < 0).sum() == 9 and (res["sign"] > 0).sum() == 9 and soc_dev < 0.05, f"max dev {soc_dev:.3f} %")
    check("HPPC: R0 within 1 % of the simulated R0(SoC)", r0_dev < 0.01, f"max dev {r0_dev * 100:.2f} %")
    check("HPPC: R after 10 s (ohmic + RC + OCV change during the pulse) within 1 %", rt_dev < 0.01, f"max dev {rt_dev * 100:.2f} %")
    o = res[res["OCV point"]]
    ocv_dev = np.max(np.abs(o["V0 (V)"].to_numpy() - synthetic.hppc_ocv(s_at[res["OCV point"].to_numpy()])))
    check("HPPC: OCV points after 1 h rests within 1 mV of the simulated OCV", len(o) == 9 and ocv_dev < 1e-3,
          f"{len(o)} points, max dev {ocv_dev * 1e3:.2f} mV")
    p = res[res["sign"] < 0].iloc[0]
    check("HPPC: discharge power P = V_min (V0 − V_min) / R0", abs(p["P (W)"] - 2.5 * (p["V0 (V)"] - 2.5) / p["R0 (Ω)"])
          < 1e-9)
    q, v = gcd.get_curve(d, 1, -1)
    ref = state.ocv_reference(q, v)
    k = len(q) // 3
    s_back, _, inside = state.state_from_ocv(float(v[k]), ref)
    check("OCV look-up returns the SoC of a point of the reference curve", inside and abs(s_back - ref["soc"][k]) < 0.5,
          f"{s_back:.2f} vs {ref['soc'][k]:.2f} %")


if __name__ == "__main__":
    import tempfile

    test_io(tempfile.mkdtemp())
    test_cycle_blocks()
    test_samples()
    test_eis_fit()
    test_drt()
    test_cv()
    test_lsv()
    test_gcd_dqdv()
    test_gitt()
    test_tplus()
    test_state()
    n_fail = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n{len(RESULTS) - n_fail}/{len(RESULTS)} checks passed")
    sys.exit(1 if n_fail else 0)
