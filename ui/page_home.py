"""Overview: what Hecaion does, every tool with its drawing, the principles, the workflow and the data policy."""
from ui.i18n import L, st, tr

from echem.io import KINDS
from ui import common, layout, tools
from ui.layout import esc


def _hero():
    with st.container(key="ele_hero"):
        c1, c2 = st.columns([1.1, 1], vertical_alignment="center", gap="large")
        with c1:
            layout.eyebrow(L("Điện hoá · Vật liệu · Năng lượng", "Electrochemistry · Materials · Energy"))
            st.html('<h1 class="ele-display">' + esc(L("Số liệu điện hoá,", "Electrochemical data,"))
                    + "<br><span>" + esc(L("từ file đo đến hình.", "from raw files to figures."))
                    + "</span></h1>"
                    + '<p class="ele-lead">' + esc(L(
                        "Hecaion đọc file từ máy đo, phân tích EIS, DRT, CV, LSV, Tafel, GCD, dQ/dV, GITT, HPPC, số vận "
                        "chuyển t⁺ và trạng thái pin SoC, SoE, SoH, rồi xuất đồ thị vector và bảng số liệu. Mỗi phương pháp đi "
                        "kèm công thức, giả định và tài liệu tham khảo.",
                        "Hecaion reads your instrument files, analyses EIS, DRT, CV, LSV, Tafel, GCD, dQ/dV, GITT, HPPC, "
                        "the transference number t⁺ and the battery states SoC, SoE and SoH, and exports vector figures and data tables. "
                        "Every method comes with its equations, assumptions and references.")) + "</p>")
            b = st.container(horizontal=True, gap="small")
            if b.button(L("Nhập file đo", "Import your files"), icon=":material/upload_file:", type="primary",
                        key="hero_data") and "data" in tools.PAGES:
                st.switch_page(tools.PAGES["data"])
            if b.button(L("Thử với dữ liệu mẫu", "Try the example data"), icon=":material/science:", key="hero_demo"):
                common.load_demo()
                st.toast(L("Đã nạp dữ liệu mẫu vào workspace.", "Example data loaded into the workspace."),
                         icon=":material/check:")
        with c2:
            layout.rich(tools.hero_graphic() + '<div class="ele-caption">Nyquist · 100 kHz → 10 mHz · '
                    'R<sub>s</sub>–(R<sub>ct</sub>‖CPE)–W</div>')


def _principles():
    items = [
        (L("Đọc thẳng file từ máy đo", "Reads your instrument files"),
         L("Miễn phí. Đọc trực tiếp file EC-Lab (.mpt), Gamry (.DTA), ZView (.z), Excel của Neware, Landt, Arbin và "
           "các bảng CSV / TXT; tự nhận dạng cột và đơn vị.",
           "Free. Reads EC-Lab (.mpt), Gamry (.DTA), ZView (.z), Neware, Landt and Arbin Excel files and CSV / TXT "
           "tables directly; columns and units are detected for you.")),
        (L("Phương pháp có tài liệu", "Documented methods"),
         L("Mỗi công cụ có phần lý thuyết: công thức, điều kiện áp dụng, cách đọc kết quả và tài liệu gốc, để bạn "
           "biết con số được tính như thế nào.",
           "Every tool has its theory: equations, conditions of use, how to read the results and the original "
           "references, so you know how each number is computed.")),
        (L("Cho nhiều hệ điện hoá", "For many electrochemical systems"),
         L("Pin, siêu tụ điện, pin nhiên liệu, xúc tác điện hoá, ăn mòn, cảm biến…: cùng một phép đo, cùng một cách "
           "xử lý, kết quả so sánh được với nhau.",
           "Batteries, supercapacitors, fuel cells, electrocatalysis, corrosion, sensors…: the same measurement is "
           "treated the same way, so the results can be compared.")),
    ]
    cols = st.columns(3, gap="medium")
    for i, (title, body) in enumerate(items):
        with cols[i]:
            with st.container(border=True, key=f"ele_card_p{i}"):
                st.html(f'<div class="ele-num">{i + 1:02d}</div><div class="ele-card-title">{esc(title)}</div>'
                        f'<p class="ele-card-desc">{esc(body)}</p>')


def _status(t) -> str:
    n = sum(len(common.datasets(k)) for k in t["kinds"])
    kinds = " / ".join(t["kinds"])
    if n:
        return f'<span class="ele-dot"></span>{n} {esc(L("bộ", "sets"))} {kinds}'
    return f'<span class="ele-dot off"></span>{esc(L("Chưa có dữ liệu", "No data yet"))} · {kinds}'


def _tool_card(t):
    with st.container(border=True, key=f"ele_card_tool_{t['id']}"):
        layout.rich(f'<div class="ele-art ele-g-{t["cat"]}">{tools.sketch(t["id"])}</div>'
                    f'<div class="ele-card-title">{esc(t["title"])}</div>'
                    f'<p class="ele-card-desc" style="margin-bottom:.7rem">{esc(t["desc"])}</p>'
                    f'<div class="ele-meta">{_status(t)}</div>')
        if t["id"] in tools.PAGES:
            st.page_link(tools.PAGES[t["id"]], label=L("Mở công cụ", "Open tool"), icon=":material/arrow_forward:")


def _toolbox():
    """Every tool as a card with its drawing, one row per group; the whole card opens the tool."""
    st.html('<div class="ele-section"></div>'
            f'<div class="ele-eyebrow">{esc(L("Bộ công cụ", "Toolbox"))}</div>'
            f'<h2 class="ele-h2">{esc(L("Các công cụ phân tích", "Analysis tools"))}</h2>')
    for cat in tools.by_category():
        st.html(f'<div class="ele-group ele-g-{cat["id"]}"><span class="ele-code">{cat["code"]}</span>'
                f'<span class="ele-group-t">{esc(cat["title"])}</span>'
                f'<span class="ele-card-desc">{esc(cat["desc"])}</span></div>')
        for col, t in zip(st.columns(len(cat["tools"]), gap="medium"), cat["tools"]):
            with col:
                _tool_card(t)


def _workflow():
    steps = [
        (L("Nhập file đo", "Import files"),
         L("Tải một hay nhiều file cùng lúc; gán giá trị nhãn như SOC, chu kỳ, nhiệt độ.",
           "Upload one or several files at once; add label values such as SOC, cycle, temperature.")),
        (L("Kiểm tra cột & đơn vị", "Check columns & units"),
         L("App đoán cột, đơn vị và dấu; bạn xem trước đồ thị rồi xác nhận.",
           "The app guesses columns, units and signs; you preview the plot and confirm.")),
        (L("Phân tích", "Analyse"),
         L("Mỗi công cụ đi theo các bước đánh số: dữ liệu → thông số → kết quả.",
           "Every tool follows numbered steps: data → settings → results.")),
        (L("Xuất hình & số liệu", "Export figures & data"),
         L("SVG / EPS / PDF cho Illustrator, PNG độ phân giải cao, CSV cho Origin.",
           "SVG / EPS / PDF for Illustrator, high-resolution PNG, CSV for Origin.")),
    ]
    st.html('<div class="ele-section"></div>')
    st.html(f'<div class="ele-eyebrow">{esc(L("Quy trình", "Workflow"))}</div>'
            f'<h2 class="ele-h2">{esc(L("Từ dữ liệu thô đến hình", "From raw data to figures"))}</h2>'
            '<div class="ele-flow">' + "".join(
                f'<div><div class="ele-num">{i + 1:02d}</div><div class="ele-card-title">{esc(t)}</div>'
                f'<p class="ele-card-desc">{esc(d)}</p></div>' for i, (t, d) in enumerate(steps)) + "</div>")
    with st.expander(L("Hướng dẫn chi tiết và mẹo", "Detailed guide and tips"), icon=":material/menu_book:"):
        st.markdown(L("""
1. **Nhập & quản lý dữ liệu** – tải file từ máy đo (EC-Lab `.mpt/.txt`, Gamry `.DTA`, Neware/Landt `.xlsx`, `.csv`
   ...). App tự nhận dạng dấu phân cách, dòng tiêu đề, cột và đơn vị; bạn chỉ cần kiểm tra lại. Có thể tải **nhiều
   file một lần** (ví dụ EIS ở nhiều SOC) và gán **giá trị nhãn** (SOC, chu kỳ, nhiệt độ...) để vẽ bản đồ contour.
   Mỗi trang công cụ cũng có ô **Tải file đo lên** ở bước 01.
2. **Chọn công cụ** ở thanh trên cùng hoặc trong trang **Tổng quan**. Mọi đồ thị đều tương tác (zoom, hover).
3. **Tải kết quả về máy**: bảng kết quả (CSV) dưới mỗi phân tích, ảnh đồ thị (:material/photo_camera:) hoặc cả
   workspace (.zip) bằng nút **Workspace → Lưu** ở góc trên bên phải. App không giữ dữ liệu cho lần sau: muốn làm
   tiếp, mở lại file .zip ở cùng chỗ.
4. Nút **Lý thuyết** cạnh tiêu đề mỗi công cụ mở phần lý thuyết của phép đo; nút :material/tune: **Trục** trên mỗi
   đồ thị đặt khoảng, bước vạch chia và thang tuyến tính/log; nút :material/palette: **Kiểu đồ thị** ở góc trên
   chỉnh font, cỡ chữ, bảng màu cho mọi đồ thị.
5. Trên mỗi đồ thị: nút :material/palette: **Chuỗi** đổi màu đường và màu điểm (riêng từng chuỗi), độ dày đường,
   cỡ điểm; **kéo cạnh phải, cạnh dưới hoặc góc của khung trục** để đổi riêng chiều ngang, chiều dọc của khung
   (nhấp đúp để trả về tự động); bật **Xoá chi tiết** rồi bấm vào một cạnh khung, một vạch chia, một con số, tên
   trục hay một mục chú thích để xoá riêng nó (khôi phục bằng nút **Đã xoá**); nút :material/download: **Xuất**
   lưu file vector SVG / EPS / PDF (sửa được trong Adobe Illustrator), ảnh PNG hoặc số liệu CSV để vẽ lại trong
   Origin.

**Mẹo**
- Quy ước dấu: **Z''** lưu là phần ảo thật (âm với cung điện dung); đồ thị Nyquist vẽ **−Z''**.
- **Dòng dương = sạc** (oxy hoá điện cực làm việc). Nếu máy đo của bạn ngược lại, đổi ở bước nhập dữ liệu.
- Tham số **λ** của DRT: nhỏ → nhiều đỉnh giả; lớn → đỉnh bị làm trơn. Dùng nút *Gợi ý λ*.
- Muốn vẽ **contour** (DRT, dQ/dV): các phổ cần có **giá trị nhãn** (SOC, chu kỳ, T...).
            """, """
1. **Import & manage data** – upload files from your instrument (EC-Lab `.mpt/.txt`, Gamry `.DTA`, Neware/Landt
   `.xlsx`, `.csv` ...). The app detects the delimiter, header line, columns and units; you only need to check them.
   You can upload **several files at once** (e.g. EIS at several SOC) and assign **label values** (SOC, cycle,
   temperature...) to draw contour maps. Every tool page also has an **Upload measurement files** box in step 01.
2. **Choose a tool** in the top bar or on the **Overview** page. All plots are interactive (zoom, hover).
3. **Download your results**: result tables (CSV) under each analysis, plot images (:material/photo_camera:) or the
   whole workspace (.zip) with **Workspace → Save** in the top-right corner. The app keeps no data for next time: to
   carry on later, reopen the .zip file in the same place.
4. The **Theory** button next to each tool title opens the theory of the measurement; the :material/tune: **Axes**
   button above each plot sets the range, tick step and linear/log scale; the :material/palette: **Plot style**
   button at the top sets the font, sizes and palettes of every plot.
5. On every plot: the :material/palette: **Series** button changes line and marker colours (per series), line width
   and marker size; **drag the right edge, bottom edge or corner of the axes frame** to change its width and height
   independently (double-click to go back to the automatic size); turn on **Remove details** and click a frame
   edge, a tick mark, a number, an axis title or a legend entry to remove only that element (restore it with the
   **Removed** button); the :material/download: **Export** button saves a vector SVG / EPS / PDF file (editable in
   Adobe Illustrator), a PNG image or the data as CSV to re-plot in Origin.

**Tips**
- Sign convention: **Z''** is stored as the true imaginary part (negative for capacitive arcs); Nyquist plots show **−Z''**.
- **Positive current = charge** (oxidation of the working electrode). If your instrument uses the opposite convention, flip it at import.
- DRT parameter **λ**: too small → spurious peaks; too large → over-smoothed peaks. Use the *Suggest λ* button.
- To draw **contour** maps (DRT, dQ/dV) the spectra/curves need a **label value** (SOC, cycle, T...).
            """))


def _data_band():
    st.html('<div class="ele-section"></div>')
    with st.container(border=True, key="ele_card_data"):
        c1, c2 = st.columns([3, 2], gap="large", vertical_alignment="center")
        with c1:
            st.html(f'<div class="ele-eyebrow">{esc(L("Dữ liệu & quyền riêng tư", "Data & privacy"))}</div>'
                    f'<h2 class="ele-h2">{esc(L("Mọi thứ nằm trong phiên làm việc của bạn", "Everything stays in your session"))}</h2>'
                    '<p class="ele-card-desc">' + esc(L(
                        "App không lưu file đo hay kết quả lên server, người dùng khác không xem được, và mọi thứ sẽ "
                        "mất khi đóng hoặc tải lại trang. Hãy tải kết quả về máy trước khi rời đi.",
                        "The app stores no measurement files or results on the server, other users cannot see them, "
                        "and everything is lost when the page is closed or reloaded. Download your results before "
                        "leaving.")) + "</p>")
        with c2:
            ds = common.all_datasets()
            counts = {}
            for d in ds.values():
                counts[d.kind] = counts.get(d.kind, 0) + 1
            st.html('<div class="ele-index">' + "".join(
                f'<a><span class="ele-dot{"" if counts.get(k) else " off"}"></span>{esc(tr(KINDS[k]))}'
                f'<span class="n">{counts.get(k, 0)}</span></a>' for k in KINDS) + "</div>")
            if st.button("Nạp toàn bộ dữ liệu mẫu", icon=":material/science:", type="primary", width="stretch"):
                common.load_demo()
                st.rerun()


def render():
    _hero()
    _toolbox()
    st.html('<div class="ele-section"></div>')
    _principles()
    _workflow()
    _data_band()
