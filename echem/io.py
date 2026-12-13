"""Reading instrument export files and mapping columns to a standard schema.

Supported inputs
----------------
* Text tables: .csv .txt .tsv .dat .mpt (BioLogic EC-Lab) .dta (Gamry) .z ...
  The delimiter, decimal comma, header line and units line are detected
  automatically. Several tables with the same header in one file (e.g. Gamry
  CURVE1, CURVE2 ...) are concatenated and get a ``_block`` column.
* Excel: .xlsx .xls .xlsm (any sheet; header row detected automatically). Sheets written cycle by cycle (Neware:
  "第1循环 | 第2循环 | …" or "Cycle 1 | Cycle 2 | …" above repeated capacity / voltage columns) are stacked into one
  long table.

Standard schema (SI-like units used everywhere in the package)
--------------------------------------------------------------
EIS  : freq [Hz], z_re [Ohm], z_im [Ohm]  (z_im is the true imaginary part,
       negative for capacitive behaviour)
CV   : potential [V], current [A], (time [s], cycle)
LSV  : potential [V], current [A], (time [s])
GCD  : time [s], voltage [V], current [A], (capacity [mAh], cycle, step)
       A file with capacity and voltage only is accepted too: see ``_from_capacity``.
GITT : time [s], voltage [V], current [A]
CA   : time [s], current [A]   (chronoamperometry for transference number)
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

TEXT_EXT = {".csv", ".txt", ".tsv", ".dat", ".mpt", ".mpr.txt", ".dta", ".z", ".idf", ".asc"}
EXCEL_EXT = {".xlsx", ".xls", ".xlsm"}

KINDS = {
    "EIS": "Phổ tổng trở (EIS)",
    "CV": "Quét thế vòng (CV)",
    "LSV": "Quét thế tuyến tính (LSV / Tafel)",
    "GCD": "Sạc-xả dòng không đổi (GCD)",
    "GITT": "GITT",
    "HPPC": "Xung dòng HPPC",
    "CA": "Dòng theo thời gian (CA) – dùng cho t+",
}

# Standard fields for each kind: (field, label, required)
FIELDS: Dict[str, List[Tuple[str, str, bool]]] = {
    "EIS": [("freq", "Tần số", True), ("z_re", "Z' (phần thực)", True), ("z_im", "Z'' (phần ảo)", True)],
    "CV": [("potential", "Điện thế E", True), ("current", "Dòng I", True), ("time", "Thời gian", False),
           ("cycle", "Số chu kỳ", False)],
    "LSV": [("potential", "Điện thế E", True), ("current", "Dòng I", True), ("time", "Thời gian", False)],
    "GCD": [("time", "Thời gian", True), ("voltage", "Điện áp", True), ("current", "Dòng I", True),
            ("capacity", "Dung lượng", False), ("cycle", "Số chu kỳ", False), ("step", "Bước (step)", False)],
    "GITT": [("time", "Thời gian", True), ("voltage", "Điện áp", True), ("current", "Dòng I", True)],
    "HPPC": [("time", "Thời gian", True), ("voltage", "Điện áp", True), ("current", "Dòng I", True)],
    "CA": [("time", "Thời gian", True), ("current", "Dòng I", True)],
}

# Unit options -> multiplication factor to the standard unit
UNITS = {
    "current": {"A": 1.0, "mA": 1e-3, "µA": 1e-6, "nA": 1e-9},
    "potential": {"V": 1.0, "mV": 1e-3},
    "voltage": {"V": 1.0, "mV": 1e-3},
    "time": {"s": 1.0, "min": 60.0, "h": 3600.0},
    "capacity": {"mAh": 1.0, "Ah": 1e3, "µAh": 1e-3, "C (coulomb)": 1 / 3.6, "mAh/g (đã chuẩn hoá)": 1.0},
    "freq": {"Hz": 1.0, "kHz": 1e3, "mHz": 1e-3},
    "z_re": {"Ω": 1.0, "mΩ": 1e-3, "kΩ": 1e3},
    "z_im": {"Ω": 1.0, "mΩ": 1e-3, "kΩ": 1e3},
}

# Regex patterns (priority order) used to guess which raw column is which field
_PATTERNS = {
    "freq": [r"^freq", r"frequen", r"^f\s*[/(\[]", r"^f$"],
    "z_im": [r"im\s*\(\s*z\s*\)", r"z\s*''", r"z\s*\"", r"zimag", r"z_?im\b", r"^-?\s*zi\b", r"imag",
             r"z\s*im"],
    "z_re": [r"re\s*\(\s*z\s*\)", r"z\s*'(?!')", r"zreal", r"z_?re\b", r"^zr\b", r"real", r"z\s*re"],
    "potential": [r"^<?ewe", r"^ewe", r"^<?e\s*[/(\[]", r"potential", r"^vf\b", r"voltage", r"^v\s*[/(\[]",
                  r"^e$", r"^v$", r"volt"],
    "voltage": [r"^<?ewe", r"^ecell", r"voltage", r"^v\s*[/(\[]", r"^u\s*[/(\[]", r"potential", r"^vf\b",
                r"^e\s*[/(\[]", r"^v$", r"volt"],
    "current": [r"^<i>", r"^i\s*[/(\[]", r"current", r"^im\s*[/(\[]", r"^im$", r"^i$", r"^cur"],
    "time": [r"^time\s*[/(\[]", r"^time$", r"total\s*time", r"test\s*time", r"^t\s*[/(\[]", r"^t$",
             r"elapsed", r"time"],
    "capacity": [r"^capacity", r"\(q-qo\)", r"^q\s*charge", r"^q\s*[/(\[]", r"capacity", r"^cap"],
    "cycle": [r"cycle\s*number", r"cycle\s*index", r"^cycle", r"cycle", r"^_block$"],
    "step": [r"^ns$", r"step\s*index", r"^step", r"half\s*cycle", r"step"],
}
_EXCLUDE = {
    "potential": [r"control", r"ece", r"q\s*charge"],
    "voltage": [r"control", r"ece"],
    "current": [r"control", r"im\s*\(", r"density"],
    "z_re": [r"im\s*\("],
    "time": [r"step\s*time", r"date", r"real\s*time", r"relative"],
    "capacity": [r"specific", r"retention"],
}


# --------------------------------------------------------------------------------------
# Dataset container
# --------------------------------------------------------------------------------------
@dataclass
class Dataset:
    name: str
    kind: str
    df: pd.DataFrame
    meta: dict = field(default_factory=dict)

    @property
    def label_value(self) -> Optional[float]:
        v = self.meta.get("label_value")
        try:
            return None if v is None or (isinstance(v, float) and np.isnan(v)) else float(v)
        except (TypeError, ValueError):
            return None


# --------------------------------------------------------------------------------------
# Text decoding & table detection
# --------------------------------------------------------------------------------------
def decode_bytes(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _is_num(tok: str) -> bool:
    if tok == "":
        return False
    try:
        float(tok.replace(",", "."))
        return True
    except ValueError:
        return False


def _split(line: str, delim: Optional[str]) -> List[str]:
    s = line.strip()
    if delim is None:
        return s.split()
    return [t.strip() for t in s.split(delim)]


_UNIT_TOKEN = re.compile(r"^(#|s|ms|min|h|v|mv|a|ma|µa|ua|na|hz|ohm|Ω|°|deg|w|c|mah|ah|%|-|k|f|"
                         r"ohm\*cm|bits|[a-zµΩ°/%]{1,6})$", re.IGNORECASE)


def _looks_like_units(tokens: List[str]) -> bool:
    toks = [t for t in tokens if t]
    if not toks:
        return False
    return sum(bool(_UNIT_TOKEN.match(t)) for t in toks) >= 0.7 * len(toks) and not any(_is_num(t) for t in toks)


def _dedupe(names: List[str]) -> List[str]:
    out, seen = [], {}
    for n in names:
        n = n if n else "col"
        if n in seen:
            seen[n] += 1
            out.append(f"{n}_{seen[n]}")
        else:
            seen[n] = 0
            out.append(n)
    return out


def parse_text_table(text: str) -> Tuple[pd.DataFrame, dict]:
    """Detect delimiter/header automatically and return a numeric DataFrame."""
    lines = text.splitlines()
    if not lines:
        raise ValueError("File rỗng.")
    # Detection on a sample (head + middle) for speed on very large files
    n = len(lines)
    sample_idx = list(range(min(n, 3000)))
    if n > 3000:
        mid = n // 2
        sample_idx += list(range(mid, min(n, mid + 500)))

    best = None
    for delim in ["\t", ",", ";", None]:
        counts, isdata = {}, {}
        for i in sample_idx:
            ln = lines[i]
            if not ln.strip():
                continue
            toks = _split(ln, delim)
            nnum = sum(_is_num(t) for t in toks)
            counts[i] = len(toks)
            isdata[i] = len(toks) >= 2 and nnum >= max(2, 0.5 * len(toks))
        data_counts = [counts[i] for i in counts if isdata[i]]
        if not data_counts:
            continue
        vals, freqs = np.unique(data_counts, return_counts=True)
        ncol = int(vals[np.argmax(freqs)])
        rows = [i for i in counts if isdata[i] and counts[i] == ncol]
        score = len(rows) + 0.01 * ncol
        if best is None or score > best[0] + 1e-9:
            best = (score, delim, ncol, rows)
    if best is None:
        raise ValueError("Không tìm thấy bảng số liệu trong file.")
    _, delim, ncol, rows = best
    first = rows[0]

    # Header (and optional units line) above the first data row
    names = None
    j = first - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    if j >= 0:
        toks = _split(lines[j], delim)
        if len(toks) == ncol and not all(_is_num(t) for t in toks if t):
            if _looks_like_units(toks) and j - 1 >= 0:
                prev = _split(lines[j - 1], delim)
                if len(prev) == ncol:
                    names = [f"{a} ({b})" if b and b != "#" else a for a, b in zip(prev, toks)]
            if names is None:
                names = toks
        elif len(toks) == ncol + 1 and toks[-1] == "":
            names = toks[:-1]
    if names is None:
        names = [f"Col{k + 1}" for k in range(ncol)]
    names = _dedupe([str(x).strip() for x in names])

    # Decimal comma?
    sample_tok = []
    for i in rows[:50]:
        sample_tok += _split(lines[i], delim)
    decimal_comma = delim != "," and any(re.match(r"^-?\d+,\d+([eE][-+]?\d+)?$", t) for t in sample_tok)

    body = "\n".join(ln.strip() for ln in lines[first:])
    sep = r"\s+" if delim is None else delim
    raw = pd.read_csv(io.StringIO(body), sep=sep, header=None, names=names, dtype=str,
                      engine="python" if delim is None else "c", on_bad_lines="skip",
                      skip_blank_lines=False, index_col=False)
    df = pd.DataFrame(index=raw.index)
    for c in raw.columns:
        s = raw[c].astype(str).str.strip()
        if decimal_comma:
            s = s.str.replace(",", ".", regex=False)
        df[c] = pd.to_numeric(s, errors="coerce")
    allnan = df.isna().all(axis=1).to_numpy()
    # blocks separated by non-numeric lines (Gamry CURVE tables, repeated headers ...)
    block = np.cumsum(allnan & ~np.r_[False, allnan[:-1]])
    df = df.loc[~allnan].copy()
    df = df.dropna(axis=1, how="all")
    nblock = len(np.unique(block[~allnan]))
    if nblock > 1:
        df["_block"] = block[~allnan] - block[~allnan].min() + 1
    df = df.reset_index(drop=True)
    info = {"delimiter": {"\t": "Tab", ",": "Dấu phẩy", ";": "Chấm phẩy", None: "Khoảng trắng"}[delim],
            "decimal_comma": decimal_comma, "header_line": max(first - 1, 0) + 1, "n_rows": len(df),
            "n_blocks": nblock}
    return df, info


_CYCLE_HEAD = re.compile(r"^\s*(?:第\s*(\d+)\s*(?:循环|圈|周)|(?:cycle|cyc|chu\s*k\w)[\s._#-]*(\d+))\s*$", re.IGNORECASE)
_CAP_HEAD = re.compile(r"容量|capacity|^cap|^q\s*[/(\[]|ah\s*/\s*k?g|mah", re.IGNORECASE)
_VOLT_HEAD = re.compile(r"电压|电位|voltage|potential|^ewe|^ecell|^[uve]\s*[/(\[]|^[uve]$", re.IGNORECASE)


def _cycle_blocks(raw: pd.DataFrame) -> Optional[pd.DataFrame]:
    """A sheet written cycle by cycle (one block of columns per cycle, the cycle number above it) as one long table
    with the columns Cycle, Capacity and Voltage. None if the sheet does not look like that."""
    for i in range(min(len(raw) - 2, 10)):
        head = [(k, _CYCLE_HEAD.match(str(v))) for k, v in enumerate(raw.iloc[i]) if pd.notna(v)]
        marks = [(k, int(m.group(1) or m.group(2))) for k, m in head if m]
        if len(marks) < 2 or len(marks) < 0.8 * len(head) or len({c for _, c in marks}) < len(marks):
            continue
        names = [str(v).strip() if pd.notna(v) else "" for v in raw.iloc[i + 1]]
        body = raw.iloc[i + 2:]
        parts, cap_name = [], ""
        for (k, cyc), end in zip(marks, [k for k, _ in marks[1:]] + [raw.shape[1]]):
            caps = [j for j in range(k, end) if _CAP_HEAD.search(names[j]) and not _VOLT_HEAD.search(names[j])]
            volts = [j for j in range(k, end) if _VOLT_HEAD.search(names[j])]
            if not caps or not volts:
                continue
            cap_name = cap_name or names[caps[0]]
            for a, b in zip(caps, volts * len(caps) if len(volts) == 1 else volts):  # charge and discharge side by side
                q = pd.to_numeric(body.iloc[:, a], errors="coerce").to_numpy(float)
                v = pd.to_numeric(body.iloc[:, b], errors="coerce").to_numpy(float)
                ok = np.isfinite(q) & np.isfinite(v)
                parts.append((np.full(int(ok.sum()), cyc), q[ok], v[ok]))
        if parts:
            unit = "mAh/g" if re.search(r"比容量|ah\s*/\s*k?g|ah\s*[·.]?\s*k?g|specific", cap_name, re.IGNORECASE) else \
                "Ah" if re.search(r"(?<!m)ah", cap_name, re.IGNORECASE) else "mAh"
            cyc, q, v = (np.concatenate(x) for x in zip(*parts))
            return pd.DataFrame({"Cycle": cyc, f"Capacity ({unit})": q, "Voltage (V)": v})
    return None


def _excel_to_df(raw: pd.DataFrame) -> pd.DataFrame:
    """Find header row in a header=None Excel sheet and return numeric columns."""
    blocks = _cycle_blocks(raw)
    if blocks is not None:
        return blocks
    num = raw.apply(lambda col: pd.to_numeric(col, errors="coerce"))
    frac = num.notna().sum(axis=1) / max(raw.shape[1], 1)
    nonempty = raw.notna().sum(axis=1)
    first = None
    for i in range(min(len(raw), 500)):
        if nonempty.iloc[i] >= 2 and frac.iloc[i] >= 0.5 * nonempty.iloc[i] / max(raw.shape[1], 1) \
                and num.iloc[i].notna().sum() >= 2:
            nxt = num.iloc[i:i + 5].notna().sum(axis=1)
            if (nxt >= 2).all():
                first = i
                break
    if first is None:
        raise ValueError("Không tìm thấy vùng số liệu trong sheet.")
    if first > 0:
        hdr = raw.iloc[first - 1].tolist()
        names = [str(h).strip() if pd.notna(h) else f"Col{k + 1}" for k, h in enumerate(hdr)]
    else:
        names = [f"Col{k + 1}" for k in range(raw.shape[1])]
    df = num.iloc[first:].copy()
    df.columns = _dedupe(names)
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all").reset_index(drop=True)
    return df


def excel_sheets(raw_bytes: bytes) -> List[str]:
    xl = pd.ExcelFile(io.BytesIO(raw_bytes))
    return list(xl.sheet_names)


def read_any(filename: str, raw_bytes: bytes, sheet: Optional[str] = None) -> Tuple[pd.DataFrame, dict]:
    """Read an uploaded file (bytes) into a numeric DataFrame."""
    low = filename.lower()
    ext = "." + low.rsplit(".", 1)[-1] if "." in low else ""
    if ext in EXCEL_EXT:
        raw = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=sheet if sheet is not None else 0, header=None)
        df = _excel_to_df(raw)
        return df, {"delimiter": "Excel", "sheet": sheet, "n_rows": len(df), "decimal_comma": False,
                    "header_line": None, "n_blocks": 1}
    return parse_text_table(decode_bytes(raw_bytes))


# --------------------------------------------------------------------------------------
# Column guessing & standardisation
# --------------------------------------------------------------------------------------
def guess_column(columns: List[str], fld: str, used: Optional[set] = None) -> Optional[str]:
    used = used or set()
    pats = _PATTERNS.get(fld, [])
    excl = _EXCLUDE.get(fld, [])
    for p in pats:
        for c in columns:
            if c in used:
                continue
            lc = c.lower().strip()
            if re.search(p, lc) and not any(re.search(e, lc) for e in excl):
                return c
    return None


def first_time(raw: pd.DataFrame) -> Optional[float]:
    """First value of the raw time column, i.e. when the measurement started (keeps a series in measurement order,
    e.g. EIS taken at each step of a charge and then a discharge). None if the file has no time column."""
    names = [str(c) for c in raw.columns]
    col = guess_column(names, "time")
    if not col:
        return None
    v = pd.to_numeric(raw.iloc[:, names.index(col)], errors="coerce").dropna()
    return float(v.iloc[0]) if len(v) else None


def guess_mapping(columns: List[str], kind: str) -> Dict[str, Optional[str]]:
    mapping, used = {}, set()
    order = [f for f, _, _ in FIELDS[kind]]
    if kind == "EIS":  # imaginary first so that "z''" is not taken as z'
        order = ["freq", "z_im", "z_re"]
    for fld in order:
        c = guess_column(columns, fld, used)
        mapping[fld] = c
        if c:
            used.add(c)
    return mapping


def guess_unit(colname: Optional[str], fld: str) -> str:
    opts = list(UNITS.get(fld, {"": 1}).keys())
    if not colname:
        return opts[0]
    c = colname.lower().replace(" ", "")
    if fld == "current":
        if re.search(r"(µ|μ|u)a\b|\((µ|μ|u)a\)|/(µ|μ|u)a", c):
            return "µA"
        if re.search(r"ma\)|/ma|\[ma\]|\(ma|ma$", c):
            return "mA"
        if re.search(r"/na|\(na\)", c):
            return "nA"
        return "A"
    if fld in ("potential", "voltage"):
        return "mV" if re.search(r"mv", c) else "V"
    if fld == "time":
        if re.search(r"/h\b|\(h\)|\[h\]|hour", c):
            return "h"
        if re.search(r"min", c):
            return "min"
        return "s"
    if fld == "capacity":
        if re.search(r"mah/g", c):
            return "mAh/g (đã chuẩn hoá)"
        if re.search(r"(µ|μ|u)ah", c):
            return "µAh"
        if re.search(r"mah", c):
            return "mAh"
        if re.search(r"ah", c):
            return "Ah"
        if re.search(r"/c\b|\(c\)", c):
            return "C (coulomb)"
        return "mAh"
    if fld in ("z_re", "z_im"):
        if re.search(r"mohm|mω", c):
            return "mΩ"
        if re.search(r"kohm|kω", c):
            return "kΩ"
        return "Ω"
    if fld == "freq":
        if re.search(r"khz", c):
            return "kHz"
        if re.search(r"mhz", c):
            return "mHz"
        return "Hz"
    return opts[0]


def guess_neg_imag(colname: Optional[str], values: Optional[np.ndarray] = None) -> bool:
    """True if the column holds -Z'' (positive for capacitive arcs)."""
    if colname and re.match(r"^\s*-", colname):
        return True
    if values is not None:
        v = np.asarray(values, float)
        v = v[np.isfinite(v)]
        if len(v):
            return np.mean(v > 0) > 0.6
    return False


def standardize(raw: pd.DataFrame, kind: str, mapping: Dict[str, Optional[str]], units: Dict[str, str],
                neg_imag: bool = False, current_sign: float = 1.0) -> pd.DataFrame:
    """Build the standard DataFrame for ``kind`` from a raw table."""
    if kind in ("CV", "LSV") and "mode" in raw.columns:
        mode = raw["mode"].to_numpy(float)
        if set(np.unique(mode[np.isfinite(mode)])) <= {1.0, 2.0, 3.0}:
            raw = raw[mode != 3]  # EC-Lab: 3 = open circuit (the rest before the scan)
    out = pd.DataFrame()
    cap_only = kind == "GCD" and not (mapping.get("time") and mapping.get("current")) and bool(
        mapping.get("capacity") and mapping.get("voltage"))
    for fld, label, required in FIELDS[kind]:
        col = mapping.get(fld)
        if not col or (cap_only and fld in ("time", "current")):
            if required and not cap_only:
                raise ValueError(f"Chưa chọn cột cho '{label}'.")
            continue
        vals = pd.to_numeric(raw[col], errors="coerce").to_numpy(dtype=float)
        if fld in UNITS:
            vals = vals * UNITS[fld].get(units.get(fld, ""), 1.0)
        out[fld] = vals
    if cap_only:
        out = _from_capacity(out)
    if kind == "EIS":
        if neg_imag:
            out["z_im"] = -out["z_im"]
        out = out.dropna(subset=["freq", "z_re", "z_im"])
        out = out[out["freq"] > 0].sort_values("freq", ascending=False).reset_index(drop=True)
    else:
        if "current" in out:
            out["current"] = out["current"] * current_sign
        req = [f for f, _, r in FIELDS[kind] if r]
        out = out.dropna(subset=req).reset_index(drop=True)
    for c in ("cycle", "step"):
        if c in out:
            out[c] = out[c].round().astype("Int64")
    if "capacity" in out and units.get("capacity", "").startswith("mAh/g"):
        out.attrs["capacity_specific"] = True
    if cap_only:
        out.attrs["capacity_only"] = True
    return out


NOMINAL_A = 1e-3  # current written into a GCD table that has none


def _from_capacity(d: pd.DataFrame) -> pd.DataFrame:
    """GCD data with capacity and voltage only (no time, no current). A new half-cycle starts where the cycle or step
    number changes or where the capacity drops back to its start; it is a charge when the voltage rises. A nominal
    current of ±1 mA and the time that goes with it are added, so that integrating them gives the capacity of the file
    back (in mAh, or per gram for a mass of 1 g). They are not measured values: the pages hide them."""
    d = d.dropna(subset=["capacity", "voltage"]).reset_index(drop=True)
    if not len(d):
        raise ValueError("Không tìm thấy bảng số liệu trong file.")
    q, v = d["capacity"].to_numpy(float), d["voltage"].to_numpy(float)
    new = np.zeros(len(d), dtype=bool)
    for c in ("cycle", "step"):
        if c in d:
            new[1:] |= np.diff(d[c].ffill().bfill().to_numpy(float)) != 0
    top = float(np.nanmax(np.abs(q))) or 1.0
    start = np.r_[0, np.flatnonzero(new), len(q)]
    for a, b in zip(start[:-1], start[1:]):
        x = np.abs(q[a:b])
        reached = 0.0
        for k in range(1, len(x)) if (np.diff(x) < -0.02 * top).any() else ():
            reached = max(reached, x[k - 1])
            if x[k] < 0.5 * reached and reached - x[k] > 0.02 * top:
                new[a + k], reached = True, x[k]
    start = np.r_[0, np.flatnonzero(new), len(q)]
    I, dt = np.full(len(q), NOMINAL_A), np.zeros(len(q))
    for a, b in zip(start[:-1], start[1:]):
        n = max((b - a) // 4, 1)
        if b - a > 1 and np.mean(v[b - n:b]) < np.mean(v[a:a + n]):
            I[a:b] = -NOMINAL_A
        dt[a + 1:b] = np.abs(np.diff(q[a:b]))
    d["current"] = I
    d["time"] = np.cumsum(dt) * 1e-3 * 3600 / NOMINAL_A
    return d[[c for c in ("time", "voltage", "current", "capacity", "cycle", "step") if c in d]]


def number_from_filename(name: str) -> Optional[float]:
    """Pick a number out of a file name (e.g. 'EIS_SOC50.txt' -> 50, 'DRT1-Segment45-2.8V.txt' -> 2.8). A '-' is a
    minus sign only when it does not follow a letter, digit or bracket ('T_-10C' -> -10), otherwise a separator."""
    stem = name.rsplit(".", 1)[0]
    nums = re.findall(r"(?:(?<![^\W_])(?<![)\]])-)?\d+(?:[.,]\d+)?", stem)
    if not nums:
        return None
    try:
        return float(nums[-1].replace(",", "."))
    except ValueError:
        return None


# --------------------------------------------------------------------------------------
# Workspace (zip of CSV + JSON) save / load
# --------------------------------------------------------------------------------------
def _json_safe(obj):
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return str(obj)


def export_workspace(datasets: Dict[str, Dataset]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        index = []
        for k, (key, ds) in enumerate(datasets.items()):
            fname = f"data_{k:03d}.csv"
            zf.writestr(fname, ds.df.to_csv(index=False))
            index.append({"key": key, "name": ds.name, "kind": ds.kind, "file": fname, "meta": ds.meta})
        zf.writestr("workspace.json", json.dumps(index, ensure_ascii=False, indent=1, default=_json_safe))
    return buf.getvalue()


def import_workspace(raw: bytes) -> Dict[str, Dataset]:
    out = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        index = json.loads(zf.read("workspace.json").decode("utf-8"))
        for item in index:
            df = pd.read_csv(io.BytesIO(zf.read(item["file"])))
            for c in ("cycle", "step"):
                if c in df:
                    df[c] = df[c].round().astype("Int64")
            out[item["key"]] = Dataset(item["name"], item["kind"], df, item.get("meta", {}))
    return out
