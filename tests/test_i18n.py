"""Checks for the Vietnamese ⇄ English UI.

Run:  .venv/bin/python tests/test_i18n.py
"""
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import logging  # noqa: E402

logging.disable(logging.WARNING)  # streamlit "bare mode" warnings

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402

import ui.i18n as i18n  # noqa: E402
from extract_vi_strings import extract  # noqa: E402
from ui.i18n_en import EN, EN_TEMPLATES  # noqa: E402

VI = i18n.VI_CHARS
fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(name)


consts, templates = extract()
missing_c = [(s, w) for s, w in consts.items() if s not in EN]
missing_t = [(s, w) for s, w in templates.items() if s not in EN_TEMPLATES]
check(f"every Vietnamese string has an English entry ({len(consts)})", not missing_c,
      "; ".join(f"{w}: {s[:60]!r}" for s, w in missing_c[:8]))
check(f"every Vietnamese f-string has an English template ({len(templates)})", not missing_t,
      "; ".join(f"{w}: {s[:60]!r}" for s, w in missing_t[:8]))
bad_en = [k for k, v in list(EN.items()) + list(EN_TEMPLATES.items()) if VI.search(v)]
check("no Vietnamese left in the English texts", not bad_en, str(bad_en[:5]))


def n_slots(t):
    return len(re.findall(r"\{\d*\}", t.replace("{{", "").replace("}}", "")))


bad_n = [k for k, v in EN_TEMPLATES.items() if n_slots(k) != n_slots(v)]
check("templates keep the number of placeholders", not bad_n, str(bad_n[:5]))

# ---- run the translator in English mode ----
i18n.lang = lambda: "en"
tr = i18n.tr
check("exact phrase", tr("Chu kỳ") == "Cycle")
check("whitespace around a phrase is kept", tr(" Chu kỳ ") == " Cycle ")
check("f-string template", tr("Phát hiện **12** chu kỳ, 12 bước sạc, 12 bước xả, 24 bước nghỉ.")
      == "Detected **12** cycles, 12 charge steps, 12 discharge steps, 24 rest steps.")
check("template with a translated part",
      tr("Chưa có dữ liệu loại **Quét thế vòng (CV)** trong workspace. Hãy vào trang **Nhập & quản lý dữ liệu** "
         "để tải file đo, hoặc nạp bộ dữ liệu mẫu để thử.").startswith("No **Cyclic voltammetry (CV)** data"))
check("nested template (unit inside)", tr("Dung lượng (mAh/g (đã chuẩn hoá))") == "Capacity (mAh/g (normalized))")
check("error message inside a template", tr("Fit lỗi: Tất cả tham số đều bị cố định.")
      == "Fit error: All parameters are fixed.")
check("legend 'CK n'", tr("CK 5") == "Cycle 5")
check("legend 'name – CK n'", tr("EIS_SOC50 – CK 2") == "EIS_SOC50 – cycle 2")
check("CSV column Q_CK", tr("Q_CK3_sac") == "Q_cyc3_chg")
check("phrase inside a runtime string", tr("Quasi-OCV Sạc (I>0)") == "Quasi-OCV Charge (I>0)")
check("label = value legend", tr("Chu kỳ = 5") == "Cycle = 5")
check("ascii phrase", tr("Fit Anot") == "Fit Anodic")
check("required-field star", tr("Tần số *") == "Frequency *")
check("delimiter caption pieces",
      tr("File đầu: **a.csv** — 10 dòng, 3 cột; phân cách: Dấu phẩy; dấu thập phân ','")
      == "First file: **a.csv** — 10 rows, 3 columns; delimiter: comma; decimal comma ','")
check("unknown text is left alone", tr("EIS_SOC50") == "EIS_SOC50" and tr("12.5") == "12.5")
check("non-strings untouched", tr(5) == 5 and tr(None) is None)

df = pd.DataFrame({"Chu kỳ": [1, 2], "Nhánh": ["Sạc", "Xả"], "Q sạc (mAh)": [1.0, 2.0]})
t = i18n.tr_df(df)
check("table headers translated", list(t.columns) == ["Cycle", "Branch", "Q charge (mAh)"])
check("table text cells translated", list(t["Branch"]) == ["Charge", "Discharge"])
check("original table untouched", list(df.columns) == ["Chu kỳ", "Nhánh", "Q sạc (mAh)"])
cc = i18n.tr_column_config({"Giá trị": {"label": None, "help": "Để 0 nếu không dùng."}})
check("column_config keys/help", cc == {"Value": {"label": None, "help": "Leave 0 if not used."}})

seen = {}


def fake_editor(data, **kw):
    seen["cols"], seen["kw"] = list(data.columns), kw
    out = data.copy()
    out.iloc[0, 0] = "EIS mới"  # user edits a name
    return out


ws = pd.DataFrame({"Tên": ["a", "b"], "Nhãn": ["Chu kỳ", "SOC (%)"], "Giá trị nhãn": [1.0, 2.0]})
back = i18n._data_editor(fake_editor, [ws], {"disabled": ["Nhãn"], "column_config": {"Tên": {"help": "Tên"}}})
check("data_editor shows English headers/cells", seen["cols"] == ["Name", "Label", "Label value"]
      and seen["kw"]["disabled"] == ["Label"] and "Name" in seen["kw"]["column_config"])
check("data_editor returns Vietnamese headers/cells", list(back.columns) == ["Tên", "Nhãn", "Giá trị nhãn"]
      and list(back["Nhãn"]) == ["Chu kỳ", "SOC (%)"] and back.iloc[0, 0] == "EIS mới")

fig = go.Figure(go.Scatter(x=[1], y=[1], name="CK 1"))
fig.update_layout(xaxis_title="Số chu kỳ", yaxis_title="Dung lượng (mAh g⁻¹)", legend_title_text="Chu kỳ")
fig.add_annotation(text="Đỉnh", x=1, y=1)
i18n.tr_fig(fig)
check("plot axis titles", fig.layout.xaxis.title.text == "Cycle number"
      and fig.layout.yaxis.title.text == "Capacity (mAh g⁻¹)")
check("plot legend title/trace name/annotation", fig.layout.legend.title.text == "Cycle"
      and fig.data[0].name == "Cycle 1" and fig.layout.annotations[0].text == "Peaks")

import ui.common as common  # noqa: E402

app_paths = re.findall(r'url_path="([a-z_]+)"', open(os.path.join(ROOT, "app.py"), encoding="utf-8").read())
check("theme switch knows every page path", sorted(app_paths) == sorted(common.PAGE_PATHS), str(app_paths))

i18n.lang = lambda: "vi"
check("Vietnamese mode is a no-op", tr("Chu kỳ") == "Chu kỳ" and i18n.tr_df(df) is df)

print(f"\n{'ALL PASSED' if not fails else f'{len(fails)} FAILED'}")
sys.exit(1 if fails else 0)
