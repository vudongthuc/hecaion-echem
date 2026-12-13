"""Runs every tool page in memory (no browser) and checks what it draws.

- several files of a method: every one of them is in the figures of the page;
- files added on a tool page with an empty workspace: the analysis starts at once;
- datasets added later join the figures; English is the language of a new visitor.

Run:  .venv/bin/python tests/test_pages.py
"""
import json
import logging
import os
import sys
import warnings

warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.pop("ECHEM_LANG", None)

import numpy as np  # noqa: E402
import streamlit  # noqa: E402
from streamlit.testing.v1 import AppTest, element_tree  # noqa: E402

import ui.i18n as i18n  # noqa: E402
from echem import samples, synthetic  # noqa: E402
from echem.io import Dataset  # noqa: E402
from ui import common  # noqa: E402

fails = []
DEMO = {d["name"]: d for d in samples.all_demo()}


def _button_group_indices(self):
    """AppTest cannot send back a single-choice segmented control (its value is a string, not a list)."""
    v = self.value
    vals = v if isinstance(v, (list, tuple)) else [] if v is None else [v]
    names = [str(getattr(o, "content", o)) for o in self.options]
    out = []
    for x in vals:
        try:
            txt = str(self.format_func(x))
        except Exception:
            txt = str(x)
        out += [i for i, n in enumerate(names) if n == txt][:1]
    return out


element_tree.ButtonGroup.indices = property(_button_group_indices)


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(name)


def page(name):
    """A script that opens one tool page."""
    return AppTest.from_string(f"""
from ui import common, i18n, page_{name}
i18n.init_lang()
common.init_state()
page_{name}.render()
""", default_timeout=180)


def ds(name, kind, df, **meta):
    return Dataset(name, kind, df.copy(), meta)


def figures(at):
    """{chart key: [(trace name, number of points)]} of the figures on the page."""
    out = {}
    for el in at.get("plotly_chart"):
        spec = json.loads(el.proto.spec or el.proto.figure.spec)
        out[el.proto.id.rsplit("-", 1)[-1]] = [str(t.get("name") or "") for t in spec.get("data", [])]
    return out


def errors(at):
    return [e.message for e in at.exception]


# ---- sample files of each method, two or three "cells" ----
eis = [d for d in DEMO.values() if d["kind"] == "EIS"]
cv = [d for d in DEMO.values() if d["kind"] == "CV"]
gcd = DEMO["GCD_40cycles"]
gitt = DEMO["GITT"]
lsv = [d for d in DEMO.values() if d["kind"] == "LSV"]
small = gcd["df"][gcd["df"]["cycle"] <= 6]
half = gitt["df"].iloc[: len(gitt["df"]) // 2]
hppc = DEMO["HPPC_2.5Ah"]


def scaled(df, col, k):
    out = df.copy()
    out[col] = out[col] * k
    return out


SETS = {
    "eis": [ds(f"cell{k}", "EIS", eis[k]["df"]) for k in (1, 2, 3)],
    "cv": [ds(f"cell{k}", "CV", cv[k]["df"], scan_rate_mVs=cv[k]["meta"]["scan_rate_mVs"]) for k in (0, 1, 2)],
    "lsv": [ds(f"cell{k}", "LSV", scaled(lsv[1]["df"], "current", 1 + 0.2 * k)) for k in (1, 2)],
    "tafel": [ds(f"cell{k}", "LSV", scaled(lsv[0]["df"], "current", 1 + 0.2 * k)) for k in (1, 2)],
    "gcd": [ds(f"cell{k}", "GCD", scaled(small, "current", 1 - 0.1 * k), mass_mg=10.0, area_cm2=1.13) for k in (1, 2)],
    "gitt": [ds(f"cell{k}", "GITT", d, mass_mg=10.0, L_um=5.0) for k, d in ((1, gitt["df"]), (2, half))],
    "state": [ds(f"cell{k}", "GCD", scaled(small, "current", 1 - 0.1 * k), mass_mg=10.0) for k in (1, 2)]
    + [ds(f"hppc{k}", "HPPC", scaled(hppc["df"], "current", 1 - 0.1 * k), q_nom_mAh=2500.0 * (1 - 0.1 * k))
       for k in (1, 2)],
    "tplus": [ds("CA cellA", "CA", synthetic.chrono_tplus(seed=8), dV_mV=10.0),
              ds("CA cellB", "CA", scaled(synthetic.chrono_tplus(seed=3), "current", 0.8), dV_mV=10.0),
              ds("EIS cellA before", "EIS", synthetic.eis_symmetric(300.0, seed=9)),
              ds("EIS cellA after", "EIS", synthetic.eis_symmetric(330.0, seed=10)),
              ds("EIS cellB before", "EIS", synthetic.eis_symmetric(250.0, seed=11)),
              ds("EIS cellB after", "EIS", synthetic.eis_symmetric(290.0, seed=12))],
}
# figures that show one detail of a single sample, or a fit parameter instead of the samples
OTHER = {"fitbatch_fig", "drt_scan_fig", "cvr_rs", "cvr_b", "cvr_dunn_fig", "cvr_dunn_bar", "cvr_fig", "drtmap_fig",
         "drtmap_r", "tpm_bar",
         # battery states: the SoH tab shows the GCD files, the HPPC tab the HPPC files (checked below)
         "soh_fig", "soh_r", "hppc_ov", "hppc_r0_fig", "hppc_rt_fig", "hppc_power_fig", "hppc_ocv_fig"}


def run(name, sets, **state):
    at = page(name)
    at.session_state["datasets"] = {d.name: d for d in sets}
    for k, v in state.items():
        at.session_state[k] = v
    return at.run()


for lang in ("en", "vi"):
    for name, sets in SETS.items():
        at = run(name, sets, lang=lang)
        check(f"{name} ({lang}): {len(sets)} files, the page runs", not errors(at), str(errors(at)))
        figs = figures(at)
        check(f"{name} ({lang}): draws figures", len(figs) >= 1, str(list(figs)))
        want = [d.name for d in sets if d.kind != "EIS"] if name == "tplus" else [d.name for d in sets]
        for key, traces in figs.items():
            if key in OTHER:
                continue
            check(f"{name} ({lang}): figure {key} shows every sample",
                  all(any(w in t for t in traces) for w in (["cellA", "cellB"] if name == "tplus" else want)),
                  str(traces))
        one = run(name, sets[:1] if name != "tplus" else [sets[0], *sets[2:4]], lang=lang)
        check(f"{name} ({lang}): one file, the page runs", not errors(one) and len(figures(one)) >= 1,
              str(errors(one)))
        if lang == "en":
            left = [x.value for x in list(at.markdown) + list(at.caption) + list(at.warning) + list(at.info)
                    if i18n.VI_CHARS.search(str(x.value))]
            check(f"{name} (en): no Vietnamese left", not left, str(left[:3]))

# ---- battery states: each tab shows the files of its own kind ----
at = run("state", SETS["state"], lang="en")
figs = figures(at)
for key, want in (("soc_fig", ["cell1", "cell2", "hppc1", "hppc2"]), ("soh_fig", ["cell1", "cell2"]),
                  ("soh_r", ["cell1", "cell2"]), ("hppc_r0_fig", ["hppc1", "hppc2"]), ("hppc_power_fig", ["hppc1", "hppc2"]),
                  ("hppc_ocv_fig", ["hppc1", "hppc2"])):
    check(f"state: {key} shows {want}", key in figs and all(any(w in t for t in figs[key]) for w in want),
          str(figs.get(key)))
check("state: no SoC outside 0–100 % for the example cells", not [w.value for w in at.warning if "0–100" in w.value],
      str([w.value for w in at.warning]))

# ---- example workspace: every page still opens ----
for name in SETS:
    at = page(name)
    at.run()
    check(f"{name}: empty workspace", not errors(at), str(errors(at)))
    at.session_state["datasets"] = {}
    for d in DEMO.values():
        at.session_state["datasets"][d["name"]] = Dataset(d["name"], d["kind"], d["df"], dict(d["meta"], demo=True))
    at.run()
    check(f"{name}: example data", not errors(at) and len(figures(at)) >= 1, str(errors(at)))

# ---- files added on the tool page itself ----
FILES = {"eis": ["EIS trước.txt", "EIS sau.txt"], "cv": ["CV_0.1mVs.csv", "CV_0.2mVs.csv"], "lsv": ["LSV.mpt"],
         "tafel": ["Tafel_Li-Li.xlsx"], "gcd": ["GCD_40cycles.xlsx"], "gitt": ["GITT.mpt"],
         "state": ["GCD_40cycles.xlsx"]}


class Upload:
    def __init__(self, fn):
        self.name = fn
        self.raw = open(os.path.join(ROOT, "sample_data", fn), "rb").read()

    def getvalue(self):
        return self.raw


real = streamlit.file_uploader
for name, fns in FILES.items():
    ups = [Upload(f) for f in fns]
    streamlit.file_uploader = lambda *a, key="", **kw: ups if key.startswith("imp_files") and key.endswith("_0") else []
    try:
        at = page(name).run()
        btn = [b for b in at.button if b.label.startswith("Add ") and "workspace" in b.label]
        check(f"{name}: the files are read", len(btn) == 1 and not errors(at), f"{[b.label for b in at.button]} {errors(at)}")
        if not btn:
            continue
        before = [k for k in figures(at) if k != "imp_preview"]
        btn[0].click().run()
        figs = [k for k in figures(at) if k != "imp_preview"]
        check(f"{name}: adding files on the page starts the analysis at once", not before and len(figs) >= 1
              and not errors(at) and len(at.session_state["datasets"]) == len(fns), f"{before} {figs} {errors(at)}")
        check(f"{name}: the form is empty again, the files are confirmed", "imp_preview" not in figures(at)
              and any("Added" in x.value for x in at.success), str([x.value for x in at.success]))
    finally:
        streamlit.file_uploader = real

# ---- t+: current first, then the spectra, all added on the page itself ----
try:
    at = page("tplus").run()
    for kind, fns, want in (("CA", ["CA.txt"], {"tp_ca_fig"}), ("EIS", ["EIS trước.txt", "EIS sau.txt"],
                                                             {"tp_ca_fig", "tp_nyq"})):
        check(f"tplus: the form asks for {kind} next", at.selectbox(key="imp_kind_CA_EIS").value == kind)
        ups, n = [Upload(f) for f in fns], at.session_state["imp_ver"]
        streamlit.file_uploader = lambda *a, key="", **kw: ups if key == f"imp_files_CA_EIS_{n}" else []
        at.run()
        [b for b in at.button if b.label.startswith("Add ")][0].click().run()
        check(f"tplus: adding {kind} files draws them at once", want <= set(figures(at)) and not errors(at),
              f"{list(figures(at))} {errors(at)}")
    check("tplus: the spectra are recognised by their names", (at.selectbox(key="tp_e0").value,
                                                              at.selectbox(key="tp_e1").value) == ("EIS trước", "EIS sau"))
finally:
    streamlit.file_uploader = real

# ---- datasets that arrive or leave while a page is open ----
at = run("eis", SETS["eis"][:1])
at.session_state["datasets"][SETS["eis"][1].name] = SETS["eis"][1]
at.run()
check("a dataset added later joins the figure", figures(at)["nyq_fig"] == ["cell1", "cell2"], str(figures(at).get("nyq_fig")))
at.multiselect(key="pickN_EIS_nyq").set_value(["cell2"]).run()
check("the user's own choice is kept", figures(at)["nyq_fig"] == ["cell2"])
at.session_state["datasets"][SETS["eis"][2].name] = SETS["eis"][2]
at.run()
check("... and later data still join it", figures(at)["nyq_fig"] == ["cell2", "cell3"], str(figures(at).get("nyq_fig")))
del at.session_state["datasets"]["cell2"]
at.run()
check("removed data leave it", figures(at)["nyq_fig"] == ["cell3"] and not errors(at), str(errors(at)))
at.multiselect(key="pickN_EIS_nyq").set_value([]).run()
check("an empty choice is respected", "nyq_fig" not in figures(at) and not errors(at))
demo = {d["name"]: Dataset(d["name"], d["kind"], d["df"], dict(d["meta"], demo=True)) for d in DEMO.values()}
at = page("eis")
at.session_state["datasets"] = dict(demo)
at.run()
at.session_state["datasets"]["mine"] = SETS["eis"][0]
SETS["eis"][0].name = "mine"
at.run()
check("own files replace the example curves", figures(at)["nyq_fig"] == ["mine"], str(figures(at).get("nyq_fig")))

# ---- pairing of the spectra of several samples (t+) ----
from ui.page_tplus import pair_spectra  # noqa: E402

p = pair_spectra(["CA_A", "CA_B"], ["EIS_B_truoc", "EIS_A_sau", "EIS_A_trước", "EIS_B_sau"], False)
check("t+: spectra matched by their names", p == {"CA_A": ("EIS_A_trước", "EIS_A_sau"),
                                                  "CA_B": ("EIS_B_truoc", "EIS_B_sau")}, str(p))
p = pair_spectra(["1", "2"], ["e1", "e2", "e3", "e4"], True)
check("t+: otherwise two by two in their order", p == {"1": ("e1", "e2"), "2": ("e3", "e4")}, str(p))
check("t+: nothing is guessed from unrelated spectra", pair_spectra(["CA"], ["SOC50"], False) == {"CA": (None, None)})

check("English by default", i18n.DEFAULT_LANG == "en" and list(i18n.LANGS) == ["vi", "en"])

print(f"\n{'ALL PASSED' if not fails else f'{len(fails)} FAILED'}")
sys.exit(1 if fails else 0)
