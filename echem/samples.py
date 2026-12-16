"""The example workspace: measured files in sample_data/ for EIS, DRT, LSV, Tafel, GCD, GITT and t+; CV, a second
GCD set and the HPPC test are simulated.

The measured files are read with the same column guessing as the import page, so they also show that a raw
instrument export loads without changes. meta["default_for"] tells a page which datasets to select first.
"""
from __future__ import annotations

import glob
import os
import sys
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from . import io as eio
from . import synthetic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_DIR = os.path.join(ROOT, "sample_data")
DRT_DIR = os.path.join(SAMPLE_DIR, "DRT1")
VOLTAGE_LABEL = "Điện thế (V)"   # same text as the label preset on the import page

EIS_FILE = "EIS_Li-NCM811.xlsx"
EIS_NAME = "Mẫu EIS-Li//NCM811"
TAFEL_FILE = "Tafel_Li-Li.xlsx"
TAFEL_NAME = "Mẫu Tafel-Li//Li"
LSV_FILE = "LSV.mpt"
LSV_NAME = "LSV"
GCD_FILE = "GCD-NCM811.xlsx"
GCD_NAME = "GCD-NCM811"
GITT_FILE = "GITT.mpt"
GITT_NAME = "GITT"
# transference number: (file, name, kind, role on the t+ page)
TPLUS_FILES = [("EIS trước.txt", "Mẫu EIS trước", "EIS", "tplus_before"),
               ("EIS sau.txt", "Mẫu EIS sau", "EIS", "tplus_after"),
               ("CA.txt", "Mẫu CA", "CA", "tplus")]


def _need_files():
    """The browser version of the app (folder web/) starts without the example files."""
    if sys.platform == "emscripten":
        import hecaion_web
        hecaion_web.need("samples")


def read_measured(path: str, kind: str) -> Tuple[pd.DataFrame, Optional[float]]:
    """Read an instrument file like the import page does. Returns (standard table, start time of the measurement)."""
    _need_files()
    with open(path, "rb") as fh:
        raw = fh.read()
    df, _ = eio.read_any(os.path.basename(path), raw)
    mp = eio.guess_mapping(list(df.columns), kind)
    units = {f: eio.guess_unit(c, f) for f, c in mp.items() if c}
    neg = kind == "EIS" and eio.guess_neg_imag(mp.get("z_im"), df[mp["z_im"]].values)
    return eio.standardize(df, kind, mp, units, neg_imag=neg), eio.first_time(df)


def drt_series() -> List[Dict]:
    """EIS of one cell at each voltage step of a charge 2.8 → 4.7 V and the discharge back to 2.8 V, in
    measurement order (labels 2.8 … 4.7 … 2.8 V)."""
    _need_files()
    out = []
    for p in glob.glob(os.path.join(DRT_DIR, "*.txt")):
        df, t0 = read_measured(p, "EIS")
        fn = os.path.basename(p)
        out.append({"name": fn.rsplit(".", 1)[0], "kind": "EIS", "df": df,
                    "meta": {"label": VOLTAGE_LABEL, "label_value": eio.number_from_filename(fn), "t_start": t0,
                             "source": fn, "default_for": ["drt"]}})
    return sorted(out, key=lambda d: (d["meta"]["t_start"] is None, d["meta"]["t_start"] or 0.0, d["name"]))


def lsv_demo() -> Dict:
    df, _ = read_measured(os.path.join(SAMPLE_DIR, LSV_FILE), "LSV")
    rate = np.median(np.diff(df["potential"]) / np.diff(df["time"]))
    return {"name": LSV_NAME, "kind": "LSV", "df": df,
            "meta": {"source": LSV_FILE, "scan_rate_mVs": float(f"{abs(float(rate)) * 1e3:.2g}"), "default_for": ["lsv"]}}


def gcd_demo() -> Dict:
    """736 cycles of an NCM811 cell. The file holds capacity (mAh/g) and voltage only, no time and no current."""
    df, _ = read_measured(os.path.join(SAMPLE_DIR, GCD_FILE), "GCD")
    return {"name": GCD_NAME, "kind": "GCD", "df": df,
            "meta": {"source": GCD_FILE, "default_for": ["gcd", "soh"],
                     **{k: True for k in ("capacity_only", "capacity_specific") if df.attrs.get(k)}}}


def gitt_demo() -> Dict:
    """GITT charge and discharge. Neither the mass nor the diffusion length is in the file: L starts at 5 µm."""
    df, _ = read_measured(os.path.join(SAMPLE_DIR, GITT_FILE), "GITT")
    return {"name": GITT_NAME, "kind": "GITT", "df": df,
            "meta": {"source": GITT_FILE, "L_um": 5.0, "default_for": ["gitt"]}}


def tplus_demo() -> List[Dict]:
    """One symmetric cell: impedance before and after the polarisation, and the current during it. ΔV is the potential
    recorded in the current file."""
    out = []
    for fn, name, kind, role in TPLUS_FILES:
        path = os.path.join(SAMPLE_DIR, fn)
        df, _ = read_measured(path, kind)
        meta = {"source": fn, "default_for": [role]}
        if kind == "CA":
            with open(path, "rb") as fh:
                raw, _ = eio.read_any(fn, fh.read())
            meta["dV_mV"] = round(float(raw["E(V)"].median()) * 1e3, 2)
        out.append({"name": name, "kind": kind, "df": df, "meta": meta})
    return out


def measured_demo() -> List[Dict]:
    eis, _ = read_measured(os.path.join(SAMPLE_DIR, EIS_FILE), "EIS")
    tafel, _ = read_measured(os.path.join(SAMPLE_DIR, TAFEL_FILE), "LSV")
    return ([{"name": EIS_NAME, "kind": "EIS", "df": eis, "meta": {"source": EIS_FILE, "default_for": ["eis"]}}]
            + drt_series()
            + [{"name": TAFEL_NAME, "kind": "LSV", "df": tafel,
                "meta": {"source": TAFEL_FILE, "default_for": ["tafel"]}}, lsv_demo(), gcd_demo(), gitt_demo()]
            + tplus_demo())


def all_demo() -> List[Dict]:
    """List of {'name','kind','df','meta'} ready to become Dataset objects."""
    return measured_demo() + synthetic.all_demo()
