"""Page layout of Hecaion: top bar, overview blocks, tool-page header and numbered steps, footer and their styles.

The layout follows a "scientific toolbox" pattern: a top navigation, an overview with every tool grouped by field
(each group with a two-letter code), and tool pages that read top to bottom as numbered steps (data → settings →
results), closed by the method, its assumptions and references.
"""
from __future__ import annotations

import html
import json
from typing import Optional

from echem.io import KINDS, export_workspace, import_workspace
from echem.plotting import LEGEND_PLACES, QUALITATIVE, SEQUENTIAL
from ui import common, tools
from ui.i18n import L, language_selector, st, tr

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"

CSS = f"""
:root {{
  --ele-accent: {tools.ACCENT};
  --ele-accent-2: {tools.ACCENT_2};
  --ele-line: rgba(128, 128, 128, .24);
  --ele-soft: rgba(128, 128, 128, .07);
}}
.ele-mono, .ele-mono * {{ font-family: {MONO} !important; }}
.ele-eyebrow {{ font-family: {MONO} !important; font-size: .72rem; letter-spacing: .18em; text-transform: uppercase;
  color: var(--ele-accent); margin: 0 0 .55rem 0; line-height: 1.5; }}
.ele-eyebrow b {{ font-weight: 600; }}
.ele-display {{ font-size: clamp(2.1rem, 3.9vw, 3.3rem) !important; line-height: 1.08 !important;
  letter-spacing: -.02em !important; margin: 0 0 1.1rem 0 !important; padding: 0 !important; }}
.ele-display span {{ opacity: .5; }}
.ele-lead {{ font-size: 1.08rem; line-height: 1.6; opacity: .78; max-width: 64ch; margin: 0 0 .4rem 0; }}
.ele-h2 {{ font-size: 1.65rem !important; margin: 0 0 .35rem 0 !important; padding: 0 !important; }}
.ele-muted {{ opacity: .68; }}
.ele-small {{ font-size: .86rem; }}
.ele-code {{ display: inline-flex; align-items: center; justify-content: center; min-width: 2.2rem; height: 1.55rem;
  padding: 0 .4rem; border-radius: 6px; font: 600 .72rem/1 {MONO} !important; letter-spacing: .08em;
  color: var(--ele-accent); border: 1px solid rgba(10, 132, 255, .45); background: rgba(10, 132, 255, .08); }}
.ele-num {{ font: 600 .78rem/1 {MONO} !important; letter-spacing: .1em; color: var(--ele-accent);
  margin-bottom: .9rem; }}
.ele-card-title {{ font-size: 1.08rem; font-weight: 500; margin: 0 0 .35rem 0; line-height: 1.3; }}
.ele-card-desc {{ font-size: .9rem; line-height: 1.55; opacity: .72; margin: 0; }}
.ele-head-row {{ display: flex; align-items: center; gap: .6rem; margin-bottom: .55rem; }}
.ele-thumb {{ border-radius: 9px; background: var(--ele-soft); border: 1px solid var(--ele-line); padding: .35rem .5rem;
  margin-bottom: .8rem; color: inherit; }}
.ele-circ {{ padding: .7rem .6rem; margin-bottom: .4rem; }}
[class*="st-key-ele_circ_"] .ele-circ {{ min-height: 7.6rem; display: flex; align-items: center; }}
.ele-sketch, .ele-hero-art {{ display: block; width: 100%; height: auto; }}
.ele-meta {{ font: .72rem/1.4 {MONO} !important; letter-spacing: .06em; opacity: .75; display: flex; gap: .5rem;
  align-items: center; }}
.ele-dot {{ flex: none; }}
.ele-dot {{ width: .5rem; height: .5rem; border-radius: 50%; display: inline-block; background: #2FB67C; }}
.ele-dot.off {{ background: transparent; border: 1px solid currentColor; opacity: .6; }}
.ele-caption {{ font: .74rem/1.4 {MONO} !important; letter-spacing: .06em; opacity: .6; text-align: center;
  margin-top: .35rem; }}
.ele-section {{ margin-top: 2.6rem; }}
.ele-step {{ display: flex; align-items: baseline; gap: .8rem; margin: 1.5rem 0 .2rem 0; padding-top: 1.1rem;
  border-top: 1px solid var(--ele-line); }}
.ele-step-n {{ font: 600 .74rem/1 {MONO} !important; letter-spacing: .08em; color: var(--ele-accent);
  border: 1px solid rgba(10, 132, 255, .45); border-radius: 6px; padding: .32rem .45rem; position: relative;
  top: -.1rem; }}
.ele-step-t {{ font-size: 1.2rem; font-weight: 500; }}
.ele-step-d {{ font-size: .88rem; opacity: .65; }}
.ele-index a {{ display: flex; align-items: center; gap: .6rem; padding: .45rem .55rem; border-radius: 8px;
  text-decoration: none !important; color: inherit !important; font-size: .92rem; }}
.ele-index a:hover {{ background: var(--ele-soft); }}
.ele-index .n {{ margin-left: auto; font: .72rem {MONO} !important; opacity: .6; }}
.ele-flow {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0; margin-top: .9rem;
  border: 1px solid var(--ele-line); border-radius: 12px; overflow: hidden; }}
.ele-flow > div {{ padding: 1.1rem 1.1rem 1.2rem; border-left: 1px solid var(--ele-line); }}
.ele-flow > div:first-child {{ border-left: 0; }}
@media (max-width: 900px) {{ .ele-flow {{ grid-template-columns: 1fr 1fr; }}
  .ele-flow > div {{ border-top: 1px solid var(--ele-line); }} }}
.ele-foot {{ font-size: .86rem; opacity: .75; line-height: 1.6; }}
.ele-foot-h {{ font: 600 .7rem/1.4 {MONO} !important; letter-spacing: .16em; text-transform: uppercase;
  opacity: .6; margin-bottom: .4rem; }}

/* containers */
[data-testid="stMainBlockContainer"] {{ padding-top: 4.8rem; }}
.st-key-ele_hero {{ border: 1px solid var(--ele-line); border-radius: 16px; padding: 2.4rem 2.2rem 2rem 2.4rem;
  background-image: radial-gradient(rgba(128, 128, 128, .2) 1px, transparent 1px); background-size: 22px 22px; }}
[class*="st-key-ele_card"] {{ border-radius: 12px !important; transition: border-color .15s ease; height: 100%; }}
[class*="st-key-ele_card"]:hover {{ border-color: rgba(10, 132, 255, .55) !important; }}
/* cards in a row of columns share the height of the tallest one */
[data-testid="stColumn"] > [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [class*="st-key-ele_card"]) {{
  height: 100%; }}
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-ele_card"]) {{ flex: 1 1 auto; }}
/* tool cards of the overview: a large drawing on the colour of the group; the whole card opens the tool */
.ele-group {{ display: flex; align-items: baseline; flex-wrap: wrap; gap: .3rem .8rem; margin: 1.1rem 0 .1rem 0;
  --ele-g: 10, 132, 255; }}
.ele-group .ele-code {{ align-self: center; color: rgb(var(--ele-g)); border-color: rgba(var(--ele-g), .5);
  background: rgba(var(--ele-g), .1); }}
.ele-group-t {{ font-size: 1.25rem; font-weight: 500; }}
.ele-g-imp {{ --ele-g: {tools.GROUP_RGB["imp"]} !important; }}
.ele-g-volt {{ --ele-g: {tools.GROUP_RGB["volt"]} !important; }}
.ele-g-cyc {{ --ele-g: {tools.GROUP_RGB["cyc"]} !important; }}
.ele-art {{ border-radius: 10px; border: 1px solid rgba(var(--ele-g), .28); padding: .7rem .8rem; margin-bottom: .9rem;
  background: linear-gradient(140deg, rgba(var(--ele-g), .17), rgba(var(--ele-g), .04) 75%);
  transition: border-color .15s ease; }}
.ele-art svg {{ max-height: 15.5rem; transition: transform .25s ease; }}
[class*="st-key-ele_card_tool_"] {{ position: relative; cursor: pointer; }}
[class*="st-key-ele_card_tool_"] [data-testid="stElementContainer"] {{ position: static; }}
[class*="st-key-ele_card_tool_"] [data-testid="stPageLink"] a::after {{ content: ""; position: absolute; inset: 0;
  border-radius: 12px; }}
[class*="st-key-ele_card_tool_"] [data-testid="stPageLink"] a {{ padding-left: 0; background: none; }}
[class*="st-key-ele_card_tool_"]:hover .ele-art {{ border-color: rgba(var(--ele-g), .75); }}
[class*="st-key-ele_card_tool_"]:hover .ele-art svg {{ transform: scale(1.025); }}
.st-key-ele_footer {{ margin-top: 3.5rem; padding-top: 1.6rem; border-top: 1px solid var(--ele-line); }}
.st-key-ele_footer [data-testid="stPageLink"] a {{ padding: .05rem 0; min-height: 0; }}
.st-key-ele_footer [data-testid="stPageLink"] p {{ font-size: .88rem; opacity: .8; }}
.st-key-ele_data_step {{ border-radius: 12px !important; }}

/* metric values as tiles */
[data-testid="stMetric"] {{ border: 1px solid var(--ele-line); border-radius: 10px; padding: .65rem .85rem;
  background: var(--ele-soft); }}
[data-testid="stMetricLabel"] p {{ font-size: .78rem !important; opacity: .75; }}

/* top bar: sits in the header, right of the navigation */
.st-key-ele_bar {{ position: fixed; top: .62rem; right: 3.4rem; z-index: 999991; width: auto !important;
  gap: .4rem !important; }}
.st-key-ele_bar [data-testid="stRadio"] > label {{ display: none; }}
.st-key-ele_bar [data-testid="stRadio"] [role="radiogroup"] {{ gap: .15rem .7rem; flex-wrap: nowrap; }}
.st-key-ele_bar button {{ min-height: 2.1rem; padding-top: .2rem; padding-bottom: .2rem; }}
@media (max-width: 640px) {{
  .st-key-ele_hero {{ padding: 1.4rem 1.1rem; }}
}}
/* the About page comes last in the navigation, after the menus (Streamlit puts single pages first) */
.rc-overflow-item:has([data-testid="stTopNavLink"][href$="/about"]) {{ order: 2147483647 !important; }}
[data-testid="stSidebarNavItems"] {{ display: flex; flex-direction: column; }}  /* the menu of narrow screens */
[data-testid="stSidebarNavItems"] > li:has(a[href$="/about"]) {{ order: 1; margin-top: .8rem; }}
/* narrower windows: first the navigation goes without icons, then the bar moves below the header */
@media (max-width: 1390px) {{ [data-testid="stTopNavLink"] > span:has([data-testid="stIconMaterial"]) {{ display: none; }} }}
@media (max-width: 1309px) {{
  .st-key-ele_bar {{ position: static; z-index: auto; width: 100% !important; justify-content: flex-end; flex-wrap: wrap;
    margin: -1.2rem 0 1rem 0; }}
}}
/* Streamlit Community Cloud adds its own buttons (Share, star, edit, GitHub) to the header: the same, with less room */
@media (max-width: 1566px) {{
  body:has([data-testid="stToolbarActionButton"]) [data-testid="stTopNavLink"] > span:has([data-testid="stIconMaterial"]) {{
    display: none; }}
}}
@media (min-width: 1486px) {{
  body:has([data-testid="stToolbarActionButton"]) .st-key-ele_bar {{ right: 14.4rem; }}
}}
@media (max-width: 1485px) {{
  body:has([data-testid="stToolbarActionButton"]) .st-key-ele_bar {{ position: static; z-index: auto; width: 100% !important;
    justify-content: flex-end; flex-wrap: wrap; margin: -1.2rem 0 1rem 0; }}
}}
"""


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def rich(body: str):
    """HTML that contains SVG drawings: st.html removes SVG, st.markdown keeps it. Written as one HTML block (no
    blank line), so Markdown leaves the content alone; it goes to Streamlit directly, not through the translator."""
    import streamlit as _raw
    _raw.markdown("<div>" + body.replace("\n\n", "\n") + "</div>", unsafe_allow_html=True)


# --------------------------------------------------------------------------------------
# Top bar: workspace, plot style, language, light / dark
# --------------------------------------------------------------------------------------
def top_bar():
    """Created before the page runs (the style and language must be known first). Returns the slot of the workspace
    button, which is filled after the page so its counter includes what the page just added."""
    bar = st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small",
                       key="ele_bar")
    ws_slot = bar.empty()
    _style_popover(bar)
    language_selector(bar, compact=True)
    common.theme_toggle(bar)
    return ws_slot


def _workspace_file(ds, build: bool):
    """The saved workspace (.zip) as bytes, made again only when a dataset has changed; None when it has changed and
    `build` is False. Tables are never edited in place, so the same table object means the same data."""
    ss = st.session_state
    tables = [d.df for d in ds.values()]
    rest = json.dumps([[k, d.name, d.kind, d.meta] for k, d in ds.items()], ensure_ascii=False, default=str)
    old = ss.get("_workspace_file")
    if old and old[1] == rest and len(old[0]) == len(tables) and all(a is b for a, b in zip(old[0], tables)):
        return old[2]
    if not build:
        return None
    raw = export_workspace(ds)
    ss["_workspace_file"] = (tables, rest, raw)
    return raw


def workspace_button(slot):
    ds = common.all_datasets()
    n = len(ds)
    with slot.popover(f"Workspace · {n}", icon=":material/folder_open:", help=L(
            "Dữ liệu của phiên làm việc này: lưu về máy, mở lại, dữ liệu mẫu",
            "The data of this session: save to your computer, open again, example data")):
        st.html(f'<div class="ele-eyebrow">Workspace</div>')
        if n:
            counts = {}
            for d in ds.values():
                counts[d.kind] = counts.get(d.kind, 0) + 1
            st.markdown("  \n".join(f"**{c}** · {tr(KINDS[k])}" for k, c in counts.items()))
        else:
            st.caption(tr("Workspace trống."))
        st.caption(tr("Dữ liệu chỉ nằm trong bộ nhớ của phiên làm việc này: không ghi lên server, người khác không "
                      "xem được, và sẽ mất khi đóng hoặc tải lại trang. Hãy tải kết quả (CSV, ảnh) hoặc cả workspace "
                      "(.zip) về máy; lần sau mở lại bằng nút Mở."))
        # many points take a while to write: only when asked for
        raw = _workspace_file(ds, sum(d.df.size for d in ds.values()) < 1_000_000) if n else b""
        if raw is None and st.button(L("Tạo file workspace", "Create the workspace file"), icon=":material/draft:",
                                     key="ws_build", width="stretch"):
            raw = _workspace_file(ds, True)
        if raw is not None:
            st.download_button("Lưu", raw, file_name="hecaion_workspace.zip",
                               mime="application/zip", icon=":material/download:", disabled=not n,
                               help="Tải workspace về máy (.zip)", key="ws_download", width="stretch")
        up = st.file_uploader("Mở workspace (.zip)", type=["zip"], key="ws_upload")
        if up is not None and st.button("Nạp workspace", icon=":material/upload:", type="primary", width="stretch"):
            try:
                for _, d in import_workspace(up.getvalue()).items():
                    common.add_dataset(d)
                st.rerun()
            except Exception as e:  # pragma: no cover
                st.error(f"Không đọc được workspace: {e}")
        st.divider()
        if "data" in tools.PAGES:
            st.page_link(tools.PAGES["data"], label=tr("Nhập & quản lý dữ liệu"), icon=":material/upload_file:")
        if st.button("Nạp dữ liệu mẫu", icon=":material/science:", key="ws_demo_bar", type="tertiary"):
            common.load_demo()
            st.rerun()


def style_name(key: str) -> str:
    """Name shown for a palette or colour scale: the house style (stored as "Nature") is called Default."""
    return L("Mặc định", "Default") if key == "Nature" else key


def _style_popover(where):
    s = common.S()
    with where.popover(L("Kiểu đồ thị", "Plot style"), icon=":material/palette:",
                       help=L("Font, cỡ chữ, màu và định dạng xuất ảnh cho mọi đồ thị",
                              "Font, sizes, colours and image export for every plot")):
        st.html(f'<div class="ele-eyebrow">{esc(L("Kiểu đồ thị", "Plot style"))}</div>')
        c = st.columns(2)
        s["font_family"] = c[0].selectbox("Font chữ", common.FONTS, index=common.FONTS.index(s["font_family"])
                                          if s["font_family"] in common.FONTS else 0)
        s["font_size"] = c[1].slider("Cỡ chữ", 8, 28, int(s["font_size"]))
        c = st.columns(2)
        s["line_width"] = c[0].slider("Độ dày đường", 0.0, 5.0, float(s["line_width"]), 0.25)
        s["marker_size"] = c[1].slider("Cỡ điểm", 0, 14, int(s["marker_size"]))
        pals = ["Nature", "Gradient"] + [p for p in QUALITATIVE if p != "Nature"]
        s["palette"] = st.selectbox("Bảng màu chuỗi", pals, index=pals.index(s["palette"]), format_func=style_name,
                                    help=L("Mặc định: xanh, đỏ, lục…; nhiều chu kỳ của một mẫu dùng một màu nhạt dần. "
                                           "Gradient: màu chuyển dần theo thứ tự (hợp với chu kỳ, SOC...).",
                                           "Default: blue, red, green…; the cycles of one sample share one colour that "
                                           "fades out. Gradient: colours changing gradually in order (for cycles, "
                                           "SOC…)."))
        c = st.columns(2)
        s["colorscale"] = c[0].selectbox("Dải màu gradient", SEQUENTIAL, index=SEQUENTIAL.index(s["colorscale"]),
                                         format_func=style_name)
        s["contour_scale"] = c[1].selectbox("Dải màu contour", SEQUENTIAL, index=SEQUENTIAL.index(s["contour_scale"]),
                                            format_func=style_name)
        c = st.columns(2)
        s["ticks"] = c[0].radio("Vạch chia", ["outside", "inside"], index=0 if s["ticks"] != "inside" else 1,
                                format_func={"outside": "Hướng ra ngoài", "inside": "Hướng vào trong"}.get)
        with c[1]:
            frames = {"box": L("Khung đủ bốn cạnh", "Full box"), "L": L("Chỉ trái và dưới", "Left and bottom")}
            s["frame"] = st.selectbox(L("Khung trục", "Axes frame"), list(frames), format_func=frames.get,
                                      index=list(frames).index(s.get("frame", "box")))
            s["show_grid"] = st.toggle("Hiện lưới", value=s["show_grid"])
        places = {"auto": L("Tự động: trong khung nếu đủ chỗ", "Automatic: inside the frame where it fits"),
                  "right": L("Bên phải, ngoài khung", "Right, outside the frame"),
                  "tr": L("Trong khung, góc trên phải", "Inside, top right"),
                  "tl": L("Trong khung, góc trên trái", "Inside, top left"),
                  "br": L("Trong khung, góc dưới phải", "Inside, bottom right"),
                  "bl": L("Trong khung, góc dưới trái", "Inside, bottom left")}
        s["legend"] = st.selectbox(L("Vị trí chú thích", "Legend"), LEGEND_PLACES, format_func=places.get,
                                   index=LEGEND_PLACES.index(s.get("legend", "auto")))
        s["height"] = st.slider("Chiều cao đồ thị (px)", 300, 900, int(s["height"]), 20)
        st.session_state["ref_electrode"] = st.text_input("Điện cực so sánh (nhãn trục)",
                                                          st.session_state["ref_electrode"])
        st.html(f'<div class="ele-eyebrow" style="margin-top:.8rem">{esc(tr("Xuất ảnh"))}</div>')
        fmts = ["png", "svg", "jpeg", "webp"]
        c = st.columns(2)
        s["export_format"] = c[0].selectbox("Định dạng (nút :material/photo_camera: trên đồ thị)", fmts,
                                            index=fmts.index(s["export_format"]))
        s["export_scale"] = c[1].slider("Độ phân giải (× kích thước)", 1, 8, int(s["export_scale"]),
                                        help="4 ≈ 300 dpi cho hình rộng ~8 cm khi in.")
        st.caption("File vector để sửa trong Adobe Illustrator (SVG, EPS, PDF) hoặc số liệu cho Origin (CSV): "
                   "dùng nút **Xuất** phía trên mỗi đồ thị.")


# --------------------------------------------------------------------------------------
# Blocks
# --------------------------------------------------------------------------------------
def eyebrow(text: str):
    st.html(f'<div class="ele-eyebrow">{text}</div>')


def page_intro(eyebrow_text: str, title: str, lead: str = "", topic: Optional[str] = None):
    """Eyebrow, title (+ theory button) and lead paragraph at the top of a page."""
    eyebrow(eyebrow_text)
    _title_row(title, topic)
    if lead:
        st.html(f'<p class="ele-lead">{lead}</p>')


def _title_row(title: str, topic: Optional[str]):
    row = st.container(horizontal=True, vertical_alignment="center", gap="small", key="page_header")
    row.title(title, width="content")
    if topic and row.button(L("Lý thuyết", "Theory"), icon=":material/help:", key=f"theory_btn_{topic}",
                            help="Lý thuyết của phép đo"):
        common._theory_dialog(title, topic)


def step(n: int, title: str, desc: str = ""):
    """Numbered step header of a tool page."""
    d = f'<span class="ele-step-d">{desc}</span>' if desc else ""
    st.html(f'<div class="ele-step"><span class="ele-step-n">{n:02d}</span>'
            f'<span class="ele-step-t">{esc(title)}</span>{d}</div>')


def _kind_counts(kinds):
    return {k: len(common.datasets(k)) for k in kinds}


def tool_intro(tid: str, require_data: bool = True) -> bool:
    """Header of a tool page and its step 1 (data). Returns False when the tool has no data to work on."""
    t = tools.tool(tid)
    c = tools.category(t["cat"])
    if "home" in tools.PAGES:
        st.page_link(tools.PAGES["home"], label=L("Tổng quan", "Overview"), icon=":material/arrow_back:")
    eyebrow(f'<b>{c["code"]}</b> · {esc(c["title"])} · Ver. {tools.VERSION}')
    _title_row(t["heading"], tid)
    st.html(f'<p class="ele-lead">{esc(t["lead"])}</p>')

    step(1, L("Dữ liệu", "Data"), L("Bộ dữ liệu trong workspace của phiên này",
                                     "Datasets in the workspace of this session"))
    counts = _kind_counts(t["kinds"])
    have = any(counts.values()) if require_data else True
    box = st.container(border=True, key="ele_data_step")
    with box:
        row = st.container(horizontal=True, vertical_alignment="center", gap="medium")
        parts = []
        for k, n in counts.items():
            names = common.sort_by_label(list(common.datasets(k).keys()))
            shown = ", ".join(names[:4]) + (" …" if len(names) > 4 else "")
            dot = '<span class="ele-dot"></span>' if n else '<span class="ele-dot off"></span>'
            parts.append(f'<div class="ele-meta" style="opacity:.9">{dot}<b>{n}</b>&nbsp;{esc(tr(KINDS[k]))}'
                         + (f'<span class="ele-muted">· {esc(shown)}</span>' if n else "") + "</div>")
        row.html("".join(parts), width="stretch")
        if "data" in tools.PAGES:
            row.page_link(tools.PAGES["data"], label=L("Quản lý dữ liệu", "Manage data"),
                          icon=":material/database:")
        if not any(counts.values()) and row.button("Nạp dữ liệu mẫu", icon=":material/science:",
                                                   key=f"demo_{tid}", type="primary"):
            common.load_demo()
            st.rerun()
        from ui import page_data
        page_data.show_flash()
        with st.expander(L("Tải file đo lên", "Upload measurement files"), icon=":material/upload_file:",
                         expanded=not all(counts.values())):
            page_data._import_section(kinds=t["kinds"], tool=tid)
    if not have:
        st.info(L("Chưa có dữ liệu cho công cụ này. Tải file đo lên ở trên, hoặc nạp bộ dữ liệu mẫu để thử.",
                  "No data for this tool yet. Upload measurement files above, or load the example data to try it."),
                icon=":material/info:")
    return have


def method_section(tid: str):
    """End of a tool page: method, assumptions and references (ui/theory.py), and related tools."""
    from ui import theory
    t = tools.tool(tid)
    st.html('<div class="ele-section"></div>')
    eyebrow(L("Phương pháp", "Method"))
    st.html(f'<h2 class="ele-h2">{esc(L("Phương pháp, giả định và tài liệu tham khảo", "Method, assumptions and references"))}</h2>')
    with st.expander(L("Đọc phần lý thuyết", "Read the theory"), icon=":material/menu_book:"):
        secs = theory.sections(tid)
        if len(secs) == 1:
            st.markdown(secs[0][1])
        else:
            for tab, (_, body) in zip(st.tabs([x for x, _ in secs]), secs):
                with tab:
                    st.markdown(body)
    refs = theory.references(tid)
    if refs:
        st.caption(f"**{tr('Tham khảo')}:** {refs}")
    rel = [r for r in t.get("links", []) if r in tools.PAGES]
    if rel:
        row = st.container(horizontal=True, vertical_alignment="center", gap="small")
        row.html(f'<span class="ele-meta">{esc(L("Công cụ liên quan", "Related tools"))}</span>', width="content")
        for r in rel:
            row.page_link(tools.PAGES[r], label=tools.tool(r)["title"], icon=":material/arrow_forward:")


def footer():
    with st.container(key="ele_footer"):
        c = st.columns([2.2, 1.3, 1.3, 1.4], gap="large")
        with c[0]:
            st.html(f'<div class="ele-card-title">{common.APP_NAME}</div>'
                    f'<div class="ele-foot">{esc(L("Xử lý số liệu và vẽ đồ thị cho các phép đo điện hoá: pin, siêu tụ điện, xúc tác, ăn mòn, cảm biến…", "Data processing and plotting for electrochemical measurements: batteries, supercapacitors, catalysis, corrosion, sensors…"))}</div>')
            st.caption(common.CREDIT)
        cats = tools.by_category()
        with c[1]:
            st.html(f'<div class="ele-foot-h">{esc(L("Công cụ", "Tools"))}</div>')
            for t in [t for cat in cats for t in cat["tools"]][:4]:
                if t["id"] in tools.PAGES:
                    st.page_link(tools.PAGES[t["id"]], label=t.get("short", t["title"]))
        with c[2]:
            st.html('<div class="ele-foot-h">&nbsp;</div>')
            for t in [t for cat in cats for t in cat["tools"]][4:]:
                if t["id"] in tools.PAGES:
                    st.page_link(tools.PAGES[t["id"]], label=t.get("short", t["title"]))
        with c[3]:
            st.html(f'<div class="ele-foot-h">{esc(L("Nền tảng", "Platform"))}</div>')
            for pid, label in (("home", L("Tổng quan", "Overview")),
                               ("data", L("Nhập & quản lý dữ liệu", "Import & manage data")),
                               ("about", L("Giới thiệu", "About"))):
                if pid in tools.PAGES:
                    st.page_link(tools.PAGES[pid], label=label)
            st.html(f'<div class="ele-meta" style="margin-top:.5rem"><span class="ele-dot"></span>Ver. '
                    f'{tools.VERSION} · {esc(L("Song ngữ Việt – Anh", "Vietnamese – English"))}</div>')
