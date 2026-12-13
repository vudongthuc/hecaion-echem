"""Hecaion – analysis and plotting of electrochemical measurements.

Web app: every visitor has their own workspace in the memory of their session; nothing is written to the server's disk.
Run:  .venv/bin/streamlit run app.py
Optional environment variables: APP_PASSWORD=..., ECHEM_LANG=vi
"""
import os

import streamlit as st

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
st.set_page_config(
    page_title="Hecaion", page_icon=os.path.join(ASSETS, "hecaion_icon.svg"), layout="wide",
    menu_items={"About": "**Hecaion** – electrochemical data analysis and plotting.\n\n"
                         "Developed by **Dr. Vu Dong Thuc**."})

from ui import common, layout, tools  # noqa: E402
from ui import (page_about, page_cv, page_data, page_eis, page_gcd, page_gitt, page_home, page_lsv,  # noqa: E402
                page_state, page_tafel, page_tplus)
from ui.i18n import L, init_lang, language_selector, sync_lang_url  # noqa: E402

init_lang()  # before any text: English unless the link carries ?lang=vi
common.brand()
if not common.check_password():
    language_selector()
    sync_lang_url()
    st.stop()
common.init_state()


def _tool(render, tid, url_path):
    t = tools.tool(tid)
    return st.Page(render, title=t["title"], icon=t["icon"], url_path=url_path)


# Top navigation: overview (with every tool) and data, one menu per field, then the developer. Streamlit puts single
# pages before the menus; "about" goes to the end in the styles of ui/layout.py
P = {
    "home": st.Page(page_home.render, title=L("Tổng quan", "Overview"), icon=":material/home:", url_path="home",
                    default=True),
    "data": st.Page(page_data.render, title=L("Dữ liệu", "Data"), icon=":material/upload_file:", url_path="data"),
    "about": st.Page(page_about.render, title=L("Giới thiệu", "About"), icon=":material/person:", url_path="about"),
    "eis": _tool(page_eis.render, "eis", url_path="eis"),
    "tplus": _tool(page_tplus.render, "tplus", url_path="tplus"),
    "cv": _tool(page_cv.render, "cv", url_path="cv"),
    "lsv": _tool(page_lsv.render, "lsv", url_path="lsv"),
    "tafel": _tool(page_tafel.render, "tafel", url_path="tafel"),
    "gcd": _tool(page_gcd.render, "gcd", url_path="gcd"),
    "gitt": _tool(page_gitt.render, "gitt", url_path="gitt"),
    "state": _tool(page_state.render, "state", url_path="state"),
}
tools.PAGES.clear()
tools.PAGES.update(P)
pages = {"": [P["home"], P["data"], P["about"]]}
for cat in tools.by_category():
    pages[cat["nav"]] = [P[t["id"]] for t in cat["tools"]]
pg = st.navigation(pages, position="top")
sync_lang_url()

ws_slot = layout.top_bar()  # before the page: the plot style and the language apply to this run
hidden = st.container(key="hecaion_hidden")  # page scripts, filled after the page (fixed place, see hidden_tail)
pg.run()
if pg.url_path in tools.SKETCHES:
    layout.method_section(pg.url_path)
layout.footer()
layout.workspace_button(ws_slot)  # after the page so the dataset counter is up to date
common.hidden_tail(hidden)
