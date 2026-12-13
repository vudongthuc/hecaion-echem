"""The analysis tools of Hecaion, grouped by field, with the line drawings shown on their cards.

One registry feeds the top navigation (app.py), the cards of the overview page and the header of every tool page, so a tool is described in one place only. Texts are bilingual through L(vi, en) and therefore built
when a page runs (the language is known then), not at import time.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np

from ui.i18n import L, tr

VERSION = "1.0"
ACCENT = "#0A84FF"  # Hecaion blue
ACCENT_2 = "#F7525F"  # Hecaion red
CORAL, GREEN, VIOLET, AMBER, CYAN = "#F2604B", "#25B07D", "#7C72EE", "#F0A04B", "#2FB4DC"
GROUP_RGB = {"imp": "10, 132, 255", "volt": "242, 96, 75", "cyc": "37, 176, 125"}  # colour of a group (tool cards)

# st.Page objects of the tools and of the other pages, filled in by app.py (page links need them)
PAGES: Dict[str, object] = {}


def categories() -> List[Dict]:
    return [
        {"id": "imp", "code": "IM", "icon": ":material/airwave:", "nav": L("Trở kháng", "Impedance"),
         "title": L("Trở kháng & vận chuyển ion", "Impedance & ion transport"),
         "desc": L("Phổ trở kháng, mạch tương đương, phân bố thời gian hồi phục (DRT) và số vận chuyển cation.",
                   "Impedance spectra, equivalent circuits, distribution of relaxation times (DRT) and the cation "
                   "transference number.")},
        {"id": "volt", "code": "VA", "icon": ":material/cycle:", "nav": L("Quét thế", "Voltammetry"),
         "title": L("Quét thế", "Voltammetry"),
         "desc": L("Đỉnh oxy hoá – khử, khuếch tán và đóng góp điện dung, cửa sổ ổn định của điện giải, động học "
                   "Tafel và Butler–Volmer.",
                   "Redox peaks, diffusion and capacitive contributions, electrolyte stability window, Tafel and "
                   "Butler–Volmer kinetics.")},
        {"id": "cyc", "code": "CY", "icon": ":material/battery_charging_full:", "nav": L("Sạc – xả", "Cycling"),
         "title": L("Sạc – xả & khuếch tán", "Cycling & diffusion"),
         "desc": L("Dung lượng, hiệu suất Coulomb và độ duy trì theo chu kỳ, dQ/dV, dV/dQ, hệ số khuếch tán từ "
                   "GITT và trạng thái pin SoC, SoE, SoH.",
                   "Capacity, Coulombic efficiency and retention over cycles, dQ/dV, dV/dQ, diffusion coefficients "
                   "from GITT and the battery states SoC, SoE and SoH.")},
    ]


def tools() -> List[Dict]:
    """id = url path = theory topic. kinds: dataset types the tool reads. title: short name (navigation, cards);
    heading: page title."""
    return [
        {"id": "eis", "cat": "imp", "kinds": ["EIS"], "icon": ":material/airwave:", "title": "EIS & DRT",
         "heading": "EIS & DRT",
         "desc": L("Nyquist, Bode, fit mạch tương đương, kiểm tra Kramers–Kronig, DRT và bản đồ DRT theo SOC, chu "
                   "kỳ hay nhiệt độ.",
                   "Nyquist, Bode, equivalent-circuit fitting, Kramers–Kronig check, DRT and DRT maps versus SOC, "
                   "cycle or temperature."),
         "lead": L("Vẽ một hay nhiều phổ trở kháng, fit mạch tương đương với sai số của từng thông số, kiểm tra độ "
                   "tin cậy của phổ bằng Lin-KK và tách các quá trình theo hằng số thời gian bằng DRT (Tikhonov + "
                   "NNLS). Nhiều phổ có giá trị nhãn (SOC, chu kỳ, T) cho bản đồ DRT dạng contour.",
                   "Plot one or several impedance spectra, fit equivalent circuits with the error of every "
                   "parameter, check the spectra with Lin-KK and separate processes by time constant with the DRT "
                   "(Tikhonov + NNLS). Spectra with a label value (SOC, cycle, T) give a DRT contour map."),
         "links": ["tplus"]},
        {"id": "tplus", "cat": "imp", "kinds": ["CA", "EIS"], "icon": ":material/swap_horiz:",
         "title": tr("Số vận chuyển t⁺"),
         "heading": "Số vận chuyển cation t⁺ – phương pháp Bruce–Vincent",
         "desc": L("Phương pháp Bruce–Vincent từ dòng phân cực và EIS trước / sau; so sánh với tỉ số "
                   "Evans.",
                   "Bruce–Vincent method from the polarization current and EIS before / after; comparison with the "
                   "Evans ratio."),
         "lead": L("Tế bào đối xứng (vd. Li | điện giải | Li) được phân cực một hiệu thế nhỏ ΔV. Dòng giảm từ I₀ về "
                   "I_ss khi chỉ còn cation mang dòng; EIS trước và sau phân cực cho điện trở bề mặt R₀ và R_ss.",
                   "A symmetric cell (e.g. Li | electrolyte | Li) is polarized by a small ΔV. The current falls "
                   "from I₀ to I_ss once only cations carry it; EIS before and after polarization gives the "
                   "interfacial resistances R₀ and R_ss."),
         "links": ["eis"]},
        {"id": "cv", "cat": "volt", "kinds": ["CV"], "icon": ":material/cycle:", "title": "CV",
         "heading": "Quét thế vòng (CV)",
         "desc": L("Tách chu kỳ, đỉnh Ep / ip, ΔEp, Randles–Sevcik, b-value và phương pháp Dunn (đóng góp điện "
                   "dung).",
                   "Cycle splitting, Ep / ip peaks, ΔEp, Randles–Sevcik, b-value and the Dunn method (capacitive "
                   "contribution)."),
         "lead": L("Đọc đường CV theo chu kỳ, tìm đỉnh oxy hoá – khử và theo dõi chúng qua các chu kỳ. Nhiều tốc "
                   "độ quét cho hệ số khuếch tán (Randles–Sevcik), b-value và tỉ lệ đóng góp điện dung (Dunn).",
                   "Read CV curves cycle by cycle, find the redox peaks and follow them over the cycles. Several "
                   "scan rates give the diffusion coefficient (Randles–Sevcik), the b-value and the capacitive "
                   "share (Dunn)."),
         "links": []},
        {"id": "lsv", "cat": "volt", "kinds": ["LSV"], "icon": ":material/trending_up:", "title": "LSV",
         "heading": "LSV – cửa sổ ổn định điện hoá (ESW)",
         "desc": L("Cửa sổ ổn định điện hoá của điện giải: ngưỡng mật độ dòng và phương pháp tiếp tuyến.",
                   "Electrochemical stability window of an electrolyte: current-density threshold and tangent "
                   "method."),
         "lead": L("Quét thế tuyến tính để tìm giới hạn ổn định oxy hoá và khử của điện giải, bằng ngưỡng mật độ dòng "
                   "hoặc giao điểm hai tiếp tuyến. Phân tích động học nằm ở trang Tafel.",
                   "Linear sweeps to find the oxidative and reductive stability limits of an electrolyte, from a "
                   "current-density threshold or the crossing of two tangents. Kinetics are on the Tafel page."),
         "links": ["tafel"]},
        {"id": "tafel", "cat": "volt", "kinds": ["LSV"], "icon": ":material/show_chart:", "title": "Tafel",
         "heading": "Tafel – động học điện cực (i₀, α)",
         "desc": L("Độ dốc Tafel, mật độ dòng trao đổi i₀, hệ số chuyển α; fit Butler–Volmer (i₀, αa, αc, R_u).",
                   "Tafel slopes, exchange current density i₀, transfer coefficient α; Butler–Volmer fit (i₀, αa, "
                   "αc, R_u)."),
         "lead": L("Dùng đường phân cực đo chậm quanh thế cân bằng: đoạn tuyến tính trên đồ thị log|i| cho độ dốc "
                   "Tafel và i₀; fit Butler–Volmer trên toàn đường cho thêm điện trở không bù R_u.",
                   "Use a slow polarization curve around equilibrium: the linear parts of log|i| give the Tafel "
                   "slopes and i₀; a Butler–Volmer fit of the whole curve also gives the uncompensated resistance "
                   "R_u."),
         "links": ["lsv"]},
        {"id": "gcd", "cat": "cyc", "kinds": ["GCD"], "icon": ":material/battery_charging_full:",
         "title": tr("Sạc-xả (GCD) & dQ/dV"), "short": "GCD & dQ/dV", "heading": "Sạc-xả dòng không đổi (GCD) & dQ/dV",
         "desc": L("Đường sạc – xả, dung lượng, hiệu suất Coulomb, năng lượng, độ duy trì; dQ/dV, dV/dQ và bản "
                   "đồ dQ/dV.",
                   "Charge–discharge curves, capacity, Coulombic efficiency, energy, retention; dQ/dV, dV/dQ and "
                   "dQ/dV maps."),
         "lead": L("Tự tách các bước sạc, xả và nghỉ; vẽ đường sạc – xả theo chu kỳ, hiệu năng theo chu kỳ và phân "
                   "tích vi phân dQ/dV, dV/dQ tính trực tiếp từ chính đường GCD.",
                   "Splits charge, discharge and rest steps automatically; plots the curves of every cycle, the "
                   "performance over the cycles and the differential analyses dQ/dV and dV/dQ computed from the "
                   "GCD curves themselves."),
         "links": ["gitt"]},
        {"id": "gitt", "cat": "cyc", "kinds": ["GITT"], "icon": ":material/stairs:", "title": "GITT",
         "heading": "GITT – hệ số khuếch tán",
         "desc": L("Hệ số khuếch tán theo Weppner–Huggins, điện trở IR, quá thế và đường quasi-OCV.",
                   "Diffusion coefficient by Weppner–Huggins, IR drop, overpotential and the quasi-OCV curve."),
         "lead": L("Tìm từng cặp xung dòng – nghỉ, tính ΔE_s, ΔE_t và hệ số khuếch tán theo Weppner–Huggins; vẽ "
                   "quasi-OCV, điện trở IR và quá thế theo trạng thái nạp.",
                   "Finds every current pulse and rest, computes ΔE_s, ΔE_t and the diffusion coefficient by "
                   "Weppner–Huggins; plots the quasi-OCV, the IR drop and the overpotential versus state of "
                   "charge."),
         "links": ["gcd"]},
        {"id": "state", "cat": "cyc", "kinds": ["GCD", "HPPC"], "icon": ":material/battery_5_bar:",
         "title": "SoC · SoE · SoH", "heading": L("Trạng thái pin: SoC, SoE, SoH và HPPC",
                                                 "Battery states: SoC, SoE, SoH and HPPC"),
         "desc": L("SoC và SoE theo thời gian (đếm điện tích, năng lượng, tra OCV), SoH theo chu kỳ và chu kỳ hết tuổi "
                   "thọ, điện trở và công suất từ HPPC.",
                   "SoC and SoE over time (charge and energy counting, OCV look-up), SoH over cycles with the "
                   "end-of-life cycle, resistance and power from HPPC."),
         "lead": L("Tính trạng thái nạp (SoC) và trạng thái năng lượng (SoE) bằng cách đếm điện tích và năng lượng từ "
                   "trạng thái ban đầu đã biết, trạng thái sức khoẻ (SoH) theo dung lượng, năng lượng và điện trở DC "
                   "qua các chu kỳ, và điện trở R₀, công suất khả dụng, điểm OCV từ phép đo xung HPPC.",
                   "Computes the state of charge (SoC) and the state of energy (SoE) by counting charge and energy "
                   "from a known initial state, the state of health (SoH) from the capacity, energy and DC "
                   "resistance over the cycles, and the resistance R₀, available power and OCV points of an HPPC "
                   "pulse test."),
         "links": ["gcd", "gitt"]},
    ]


def tool(tid: str) -> Dict:
    return next(t for t in tools() if t["id"] == tid)


def category(cid: str) -> Dict:
    return next(c for c in categories() if c["id"] == cid)


def by_category() -> List[Dict]:
    tl = tools()
    return [dict(c, tools=[t for t in tl if t["cat"] == c["id"]]) for c in categories()]


# --------------------------------------------------------------------------------------
# Line drawings (SVG). Lines use currentColor, so they follow the light / dark theme; the curves use the accent.
# --------------------------------------------------------------------------------------
def _pts(xs, ys) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))


def _axes(x0=24, x1=244, y0=128, y1=12) -> str:
    return (f'<path d="M{x0} {y1} V{y0} H{x1}" fill="none" stroke="currentColor" stroke-opacity=".5" '
            f'stroke-width="1.2"/><path d="M{x0} {y1} l-3 6 M{x0} {y1} l3 6 M{x1} {y0} l-6 -3 M{x1} {y0} l-6 3" '
            f'stroke="currentColor" stroke-opacity=".5" stroke-width="1.2" fill="none"/>')


def _label(x, y, text, anchor="start", size=9) -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="currentColor" fill-opacity=".6" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{text}</text>')


def _dots(xs, ys, every=1, filled=False, r=2.4, color=ACCENT) -> str:
    out = []
    for i, (x, y) in enumerate(zip(xs, ys)):
        if i % every:
            continue
        fill = color if filled else "none"
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{color}" stroke-width="1.2"/>')
    return "".join(out)


def _poly(xs, ys, color=ACCENT, width=1.8, dash="", opacity=1.0) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<polyline points="{_pts(xs, ys)}" fill="none" stroke="{color}" stroke-width="{width}"{d} '
            f'stroke-opacity="{opacity}" stroke-linejoin="round" stroke-linecap="round"/>')


def _area(xs, ys, base, color=ACCENT, opacity=.2) -> str:
    """Filled area between a curve and a horizontal line."""
    return (f'<path d="M{xs[0]:.1f} {base} L' + " L".join(f"{x:.1f} {y:.1f}" for x, y in zip(xs, ys))
            + f' L{xs[-1]:.1f} {base} Z" fill="{color}" fill-opacity="{opacity}"/>')


def _dash(x1, y1, x2, y2) -> str:
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="currentColor" stroke-opacity=".45" '
            f'stroke-width="1" stroke-dasharray="3 3"/>')


def _box(x, y, w, h) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1.5" fill="none" stroke="currentColor" '
            f'stroke-opacity=".7" stroke-width="1.1"/>')


def _wire(d) -> str:
    return f'<path d="{d}" fill="none" stroke="currentColor" stroke-opacity=".7" stroke-width="1.1"/>'


def _svg(body: str, w=256, h=150, cls="ele-sketch") -> str:
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-hidden="true" preserveAspectRatio="xMidYMid meet">{body}</svg>')


# One drawing per tool. Groups of two tools have wide cards: two panels, 400 wide; groups of three have one panel, 256 wide.
WIDE = 400


def _arc(xc, r, squash=.9, n=24, y0=128):
    th = np.linspace(np.pi, 0, n)
    return xc + r * np.cos(th), y0 - squash * r * np.sin(th)


def _sk_eis() -> str:
    """Nyquist plot with its circuit | DRT with three processes."""
    ax, ay = _arc(58, 24)
    bx, by = _arc(118, 36)
    t = np.linspace(0, 1, 7)[1:]
    tx, ty = 154 + 42 * t, 128 - 42 * t
    circ = (_wire("M78 26 h10 M112 26 h10 M122 16 v20 M122 16 h8 M122 36 h14 M152 16 h8 M140 36 h20 M160 16 v20 "
                  "M160 26 h12 M136 29 v14 M140 29 v14") + _box(88, 21, 24, 10) + _box(130, 11, 22, 10))
    out = (_axes(24, 212) + _area(ax, ay, 128, CYAN, .22) + _area(bx, by, 128, ACCENT, .2)
           + _poly(np.r_[ax, bx[1:], tx], np.r_[ay, by[1:], ty], width=1.2, opacity=.45)
           + _dots(ax[::3], ay[::3], filled=True, color=CYAN) + _dots(bx[3::3], by[3::3], filled=True)
           + _dots(tx, ty, filled=True, color=VIOLET) + circ + _label(212, 142, "Z′", "end") + _label(30, 18, "−Z″"))
    x = np.linspace(240, 388, 90)
    for c, a, w, col in ((266, 46, 10, CYAN), (308, 84, 13, ACCENT), (358, 62, 13, VIOLET)):
        y = 128 - a * np.exp(-((x - c) / w) ** 2)
        out += _area(x, y, 128, col, .25) + _poly(x, y, color=col)
    return _svg(out + _axes(236, 392) + _label(392, 142, "log τ", "end") + _label(242, 18, "γ(τ)"), WIDE)


def _sk_tplus() -> str:
    """Polarization current | impedance before and after."""
    t = np.linspace(0, 1, 60)
    xs, ys = 24 + 180 * t, 98 - 72 * np.exp(-t / 0.16)
    out = (_axes(24, 212) + _area(xs, ys, 128, ACCENT, .16) + _dash(24, 26, 208, 26) + _dash(24, 98, 208, 98)
           + _poly(xs, ys, width=2.2) + _dots(xs[::10], ys[::10], filled=True, r=3)
           + _label(206, 22, "I₀", "end") + _label(206, 93, "Iₛₛ", "end")
           + _label(212, 142, "t", "end") + _label(30, 18, "I"))
    for r, col in ((50, CYAN), (62, VIOLET)):
        x, y = _arc(248 + r, r, n=19)
        out += _area(x, y, 128, col, .16) + _poly(x, y, color=col, width=1.2, opacity=.5) + _dots(x, y, every=2,
                                                                                                   filled=True, color=col)
    return _svg(out + _axes(236, 392) + _label(302, 118, "R₀", "middle") + _label(372, 72, "Rₛₛ")
                + _label(392, 142, "Z′", "end") + _label(242, 18, "−Z″"), WIDE)


def _sk_cv() -> str:
    """Cyclic voltammograms at four scan rates."""
    e = np.linspace(-1, 1, 80)
    out = _axes() + _dash(28, 72, 240, 72)
    for k, (f, op) in enumerate(((1.0, 1.0), (.72, .75), (.48, .55), (.28, .4))):
        sh = .05 * (f - .5)
        up = f * (5 * e + 48 * np.exp(-((e - .2 - sh) / .17) ** 2) + 9 * (1 - np.exp(-(e + 1) * 6)))
        dn = f * (5 * e - 44 * np.exp(-((e + .1 + sh) / .18) ** 2) - 9 * (1 - np.exp(-(1 - e) * 6)))
        x = 34 + 100 * (e + 1)
        xs, ys = np.r_[x, x[::-1]], np.r_[72 - up, (72 - dn)[::-1]]
        if not k:
            out += _area(xs, ys, 72, CORAL, .16)
        out += _poly(xs, ys, color=CORAL, width=2.2 - .3 * k, opacity=op)
        if not k:
            a, b = int(np.argmax(up)), int(np.argmin(dn))
            out += _dots([x[a], x[b]], [72 - up[a], 72 - dn[b]], filled=True, r=3.2, color=CORAL)
    return _svg(out + _label(244, 142, "E", "end") + _label(30, 18, "i"))


def _sk_lsv() -> str:
    """Linear sweeps of two electrolytes; the stability window of the better one is shaded."""
    e = np.linspace(0, 1, 90)
    x = 24 + 212 * e
    out = '<rect x="24.6" y="22" width="147" height="105.4" fill="{}" fill-opacity=".13"/>'.format(GREEN)
    for on, col in ((.5, AMBER), (.7, CORAL)):
        i = 2 + 3 * e + 8 * np.log1p(np.exp((e - on) * 42)) * 1.1
        k = i < 108
        out += _poly(x[k], 126 - i[k], color=col, width=2.2)
        out += _dots([24 + 212 * on], [126 - (2 + 3 * on + 8.8 * np.log(2))], filled=True, r=3.2, color=col)
    return _svg(_axes() + out + _dash(172, 14, 172, 128) + _label(98, 38, L("bền", "stable"), "middle")
                + _label(172, 142, "Eₒₓ", "middle") + _label(244, 142, "E", "end") + _label(30, 18, "j"))


def _sk_tafel() -> str:
    """Tafel plot with its two linear regions."""
    e = np.linspace(-1, 1, 120)
    li = np.log10(np.abs(np.exp(4.4 * e) - np.exp(-4.0 * e)) + 8e-3)
    X = lambda v: 134 + 100 * np.asarray(v)  # noqa: E731
    Y = lambda v: 74 - 28 * np.asarray(v)  # noqa: E731
    ea, ec = np.array([0.0, 1.0]), np.array([-1.0, 0.0])
    reg = ('<rect x="{}" y="14" width="{}" height="113.4" fill="{}" fill-opacity=".14"/>').format
    out = reg(34, 64, ACCENT) + reg(170, 64, CORAL) + _axes()
    out += (_poly(X(ea), Y(4.4 * ea / np.log(10)), color=CORAL, width=1.3, dash="4 3")
            + _poly(X(ec), Y(-4.0 * ec / np.log(10)), color=ACCENT, width=1.3, dash="4 3"))
    k = e <= 0.0
    out += _poly(X(e[k]), Y(li[k]), color=ACCENT, width=2.2) + _poly(X(e[~k]), Y(li[~k]), color=CORAL, width=2.2)
    return _svg(out + _dots([X(0)], [Y(0)], filled=True, r=3.4, color=AMBER) + _label(148, 96, "i₀")
                + _label(244, 142, "E", "end") + _label(30, 18, "log|i|"))


def _sk_gcd() -> str:
    """Charge and discharge curves of several cycles | capacity and efficiency over the cycles."""
    def f(q):
        return 0.5 + 0.3 * (q - 0.5) + 0.14 * np.tanh((q - 0.96) * 28) + 0.14 * np.tanh((q - 0.04) * 28)

    out = _axes(24, 212)
    q = np.linspace(0, 1, 60)
    for k, fade in enumerate((1.0, 0.86, 0.72, 0.58)):
        xs, op = 28 + 172 * fade * q, (1.0, .7, .5, .35)[k]
        out += (_poly(xs, 118 - 92 * (f(q) + 0.06), color=GREEN, width=2, opacity=op)
                + _poly(xs, 118 - 92 * (f(1 - q) - 0.06), color=CORAL, width=2, opacity=op))
    n = np.arange(24)
    cx = 244 + 6.0 * n
    cy = 40 + 1.9 * n + 3 * np.exp(-n / 2)
    out += _area(cx, cy, 128, GREEN, .14) + _dots(cx, cy, filled=True, color=GREEN)
    out += _dots(cx, np.full(24, 26.0) + np.where(n == 0, 8, 0), color=AMBER, r=2.1)
    return _svg(out + _axes(236, 392) + _label(212, 142, "Q", "end") + _label(30, 18, "V")
                + _label(392, 142, L("chu kỳ", "cycle"), "end") + _label(242, 18, "Q, CE"), WIDE)


def _sk_gitt() -> str:
    """Pulses and rests | diffusion coefficient along the charge."""
    xs, ys, v, out = [26.0], [112.0], 112.0, _axes(24, 212)
    for _ in range(6):
        x = xs[-1]
        t, t2 = np.linspace(0, 1, 8), np.linspace(0, 1, 10)
        out += f'<rect x="{x + 2:.1f}" y="118" width="11" height="9.4" fill="{AMBER}" fill-opacity=".75"/>'
        xs += list(x + 2 + 11 * t) + list(x + 14 + 15 * t2)
        ys += list(v - 7 - 12 * np.sqrt(t)) + list(v - 15 + 3 * (1 - np.exp(-t2 * 4)))  # iR jump, rise | drop, rest
        v = ys[-1]
    xs, ys = np.array(xs), np.array(ys)
    out += _poly(xs, ys, color=GREEN, width=2) + _dots(xs[18::18], ys[18::18], filled=True, r=3, color=GREEN)
    e = np.linspace(0, 1, 17)
    dx, dy = 246 + 138 * e, 62 - 26 * np.sin(e * 5.6 + .4) + 18 * e
    out += _area(dx, dy, 128, GREEN, .14) + _poly(dx, dy, color=GREEN, width=1.6) + _dots(dx, dy, filled=True, color=GREEN)
    return _svg(out + _axes(236, 392) + _label(212, 142, "t", "end") + _label(30, 18, "E")
                + _label(392, 142, "E", "end") + _label(242, 18, "log D"), WIDE)


def _sk_state() -> str:
    """SoC and SoE over time while cycling | SoH over the cycles down to the end-of-life threshold."""
    out = _axes(24, 212)
    t = np.linspace(0, 1, 121)
    tri = 1 - np.abs((t * 3) % 2 - 1)                        # three charge-discharge cycles
    fade = 1 - 0.10 * t
    soc = tri * fade
    out += _area(28 + 178 * t, 118 - 92 * soc, 118, ACCENT, .12) + _poly(28 + 178 * t, 118 - 92 * soc, width=2)
    out += _poly(28 + 178 * t, 118 - 92 * (tri ** 1.1) * fade, color=CORAL, width=1.6, dash="4 3")
    n = np.arange(26)
    soh = 1 - 0.006 * n - 0.0005 * n ** 2
    cx, cy = 244 + 5.8 * n, 128 - 104 * (soh - 0.55) / 0.47
    thr = 128 - 104 * (0.80 - 0.55) / 0.47
    out += _dash(240, thr, 392, thr) + _dots(cx, cy, filled=True, color=GREEN)
    k = int(np.argmax(soh <= 0.80))
    out += f'<circle cx="{cx[k]:.1f}" cy="{cy[k]:.1f}" r="5.5" fill="none" stroke="{AMBER}" stroke-width="1.6"/>'
    return _svg(out + _axes(236, 392) + _label(212, 142, "t", "end") + _label(30, 18, "SoC, SoE")
                + _label(392, 142, L("chu kỳ", "cycle"), "end") + _label(242, 18, "SoH")
                + _label(392, thr - 4, "EOL", "end"), WIDE)


SKETCHES = {"eis": _sk_eis, "tplus": _sk_tplus, "cv": _sk_cv, "lsv": _sk_lsv, "tafel": _sk_tafel, "gcd": _sk_gcd,
            "gitt": _sk_gitt, "state": _sk_state}


def sketch(tid: str) -> str:
    f = SKETCHES.get(tid)
    return f() if f else ""


def hero_graphic() -> str:
    """Large line drawing at the top of the overview page: Nyquist plot of a Randles cell with its equivalent circuit."""
    w, h = 520, 380
    grid = "".join(f'<circle cx="{x}" cy="{y}" r="1.1" fill="currentColor" fill-opacity=".18"/>'
                   for x in range(40, w, 32) for y in range(24, h - 30, 32))
    x0, y0 = 70, 318
    axes = (f'<path d="M{x0} 70 V{y0} H{w - 24}" fill="none" stroke="currentColor" stroke-opacity=".5" '
            f'stroke-width="1.4"/>')
    ticks = "".join(f'<line x1="{x0 + 70 * k}" y1="{y0}" x2="{x0 + 70 * k}" y2="{y0 + 6}" stroke="currentColor" '
                    f'stroke-opacity=".5" stroke-width="1.2"/>' for k in range(1, 7))
    ticks += "".join(f'<line x1="{x0}" y1="{y0 - 60 * k}" x2="{x0 - 6}" y2="{y0 - 60 * k}" stroke="currentColor" '
                     f'stroke-opacity=".5" stroke-width="1.2"/>' for k in range(1, 5))
    # two depressed arcs + a 45° diffusion tail
    th = np.linspace(np.pi, 0, 40)
    a1x, a1y = 128 + 38 * np.cos(th), y0 - 34 * np.sin(th)
    a2x, a2y = 256 + 90 * np.cos(th), y0 - 80 * np.sin(th)
    t = np.linspace(0, 1, 12)[1:]
    tx, ty = 346 + 120 * t, y0 - 118 * t
    xs, ys = np.r_[a1x, a2x[1:], tx], np.r_[a1y, a2y[1:], ty]
    curve = _poly(xs, ys, width=2.2, opacity=.35)
    pts = _dots(xs[::3], ys[::3], r=3.6)
    marks = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{ACCENT}"/>'
                    for x, y in ((a1x[20], a1y[20]), (a2x[20], a2y[20]), (tx[5], ty[5])))
    marks += "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="none" stroke="{ACCENT}" stroke-opacity=".35"/>'
                     for x, y in ((a2x[20], a2y[20]),))
    # equivalent circuit, top
    cy, cx = 56, 190
    circ = (_wire(f"M{cx} {cy} h22 M{cx + 62} {cy} h20 M{cx + 82} {cy - 16} v32 M{cx + 82} {cy - 16} h18 "
                  f"M{cx + 82} {cy + 16} h18 M{cx + 140} {cy - 16} h18 M{cx + 140} {cy + 16} h18 "
                  f"M{cx + 158} {cy - 16} v32 M{cx + 158} {cy} h24 M{cx + 230} {cy} h26")
            + _box(cx + 22, cy - 7, 40, 14) + _box(cx + 100, cy - 23, 40, 14) + _box(cx + 182, cy - 7, 48, 14)
            + _wire(f"M{cx + 116} {cy + 8} v16 M{cx + 124} {cy + 8} v16 M{cx + 100} {cy + 16} h16 "
                    f"M{cx + 124} {cy + 16} h16")
            + f'<circle cx="{cx}" cy="{cy}" r="3" fill="{ACCENT}"/>'
            + f'<circle cx="{cx + 256}" cy="{cy}" r="3" fill="{ACCENT}"/>'
            + _label(cx + 42, cy + 3.5, "Rs", "middle", 10) + _label(cx + 120, cy - 12.5, "Rct", "middle", 10)
            + _label(cx + 206, cy + 3.5, "W", "middle", 10) + _label(cx + 134, cy + 36, "CPE", "start", 10))
    labels = (_label(w - 26, y0 + 24, "Z′ / Ω", "end", 11) + _label(x0 - 10, 58, "−Z″ / Ω", "start", 11)
              + _label(a2x[20] + 16, a2y[20] - 10, "ω = 1/τ", "start", 10))
    return _svg(grid + axes + ticks + curve + pts + marks + circ + labels, w, h, cls="ele-hero-art")
