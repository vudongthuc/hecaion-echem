"""Schematic drawing (SVG) of an equivalent circuit written in the syntax of echem/eis.py.

The drawing is made from the parsed expression, so it works for the preset circuits and for any expression typed
by the user: elements in series follow one another along a wire, the branches of p(A,B) are stacked between two
rails. Lines and text use `currentColor`, so the drawing follows the text colour of the page (light or dark).

Symbols: R zigzag, C two plates, L coil, CPE two chevrons, W / Wo / Ws a box with the letter(s).
"""
from __future__ import annotations

import html
import re
from typing import Callable, List, NamedTuple

from echem.eis import Circuit

EW = 78.0        # width of one element, leads included
UP, DOWN = 34.0, 14.0  # room above (symbol and name) and below the wire of an element
GAP = 8.0        # between the branches of a parallel block
RAIL = 12.0      # wire before and after the rails of a parallel block
TERM = 16.0      # lead between a terminal and the circuit


class _Block(NamedTuple):
    w: float
    up: float
    down: float
    draw: Callable[[float, float], str]  # (x of the left end, y of the wire) -> SVG


def _n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _line(x0, y0, x1, y1) -> str:
    return f'<path d="M{_n(x0)} {_n(y0)}L{_n(x1)} {_n(y1)}"/>'


def _dot(x, y) -> str:
    return f'<circle cx="{_n(x)}" cy="{_n(y)}" r="2.4" fill="currentColor" stroke="none"/>'


def _text(x, y, body, size=13, extra="") -> str:
    return (f'<text x="{_n(x)}" y="{_n(y)}" font-size="{size}" text-anchor="middle" fill="currentColor" '
            f'stroke="none" {extra}>{body}</text>')


def _name(name: str) -> str:
    """R1 -> R with a subscript 1 (Wo1: W with the subscript o1)."""
    m = re.fullmatch(r"(CPE|W|R|C|L)(\w*)", name)
    if not m or not m.group(2):
        return html.escape(name)
    sub = html.escape(m.group(2))
    return f'{m.group(1)}<tspan dy="3.5" font-size="9.5">{sub}</tspan>'


def _symbol(etype: str, cx: float, y: float):
    """(svg, half width) of the symbol of one element, centred on (cx, y)."""
    if etype == "R":
        h, n = 18.0, 6
        pts = [(cx - h, y)] + [(cx - h + (k + 0.5) * 2 * h / n, y + (-7 if k % 2 == 0 else 7)) for k in range(n)]
        pts.append((cx + h, y))
        return '<path d="M' + "L".join(f"{_n(a)} {_n(b)}" for a, b in pts) + '"/>', h
    if etype == "C":
        return _line(cx - 3.5, y - 12, cx - 3.5, y + 12) + _line(cx + 3.5, y - 12, cx + 3.5, y + 12), 3.5
    if etype == "CPE":
        out = ""
        for dx in (-3.5, 3.5):  # > > : both tips on the wire
            out += f'<path d="M{_n(cx + dx - 8)} {_n(y - 12)}L{_n(cx + dx)} {_n(y)}L{_n(cx + dx - 8)} {_n(y + 12)}"/>'
        return out, 3.5
    if etype == "L":
        r, n = 5.0, 4
        x0 = cx - r * n
        arcs = "".join(f"a{_n(r)} {_n(r)} 0 0 1 {_n(2 * r)} 0" for _ in range(n))
        return f'<path d="M{_n(x0)} {_n(y)}{arcs}"/>', r * n
    sub = {"Wo": "o", "Ws": "s"}.get(etype, "")
    body = "W" + (f'<tspan dy="3" font-size="9">{sub}</tspan>' if sub else "")
    return (f'<rect x="{_n(cx - 17)}" y="{_n(y - 10)}" width="34" height="20" rx="2"/>'
            + _text(cx, y + 4.5, body, 12)), 17.0


def _element(etype: str, name: str) -> _Block:
    def draw(x, y):
        cx = x + EW / 2
        sym, h = _symbol(etype, cx, y)
        return (_line(x, y, cx - h, y) + sym + _line(cx + h, y, x + EW, y)
                + _text(cx, y - 19, _name(name), 13, 'font-style="italic"'))
    return _Block(EW, UP, DOWN, draw)


def _series(parts: List[_Block]) -> _Block:
    def draw(x, y):
        out = ""
        for b in parts:
            out += b.draw(x, y)
            x += b.w
        return out
    return _Block(sum(b.w for b in parts), max(b.up for b in parts), max(b.down for b in parts), draw)


def _parallel(parts: List[_Block]) -> _Block:
    inner = max(b.w for b in parts)
    ys, y = [], 0.0  # wire of each branch, from the top of the block
    for k, b in enumerate(parts):
        y += b.up if k == 0 else parts[k - 1].down + GAP + b.up
        ys.append(y)
    total = ys[-1] + parts[-1].down
    mid = (ys[0] + ys[-1]) / 2
    w = inner + 2 * RAIL

    def draw(x, y0):
        left, right = x + RAIL, x + RAIL + inner
        out = _line(x, y0, left, y0) + _line(right, y0, x + w, y0) + _dot(left, y0) + _dot(right, y0)
        top, bottom = y0 - mid + ys[0], y0 - mid + ys[-1]
        out += _line(left, top, left, bottom) + _line(right, top, right, bottom)
        for b, yb in zip(parts, ys):
            yy = y0 - mid + yb
            x0 = left + (inner - b.w) / 2
            if b.w < inner:
                out += _line(left, yy, x0, yy) + _line(x0 + b.w, yy, right, yy)
            out += b.draw(x0, yy)
        return out

    return _Block(w, mid, total - mid, draw)


def _block(node) -> _Block:
    if node[0] == "s":
        return _series([_block(c) for c in node[1]])
    if node[0] == "p":
        return _parallel([_block(c) for c in node[1]])
    return _element(node[1], node[3])


def circuit_svg(circuit, max_width: str = "100%") -> str:
    """SVG drawing of a circuit (a Circuit or an expression; raises ValueError for an invalid expression)."""
    c = circuit if isinstance(circuit, Circuit) else Circuit(circuit)
    b = _block(c._tree)
    pad = 6.0
    w, h = b.w + 2 * (TERM + pad), b.up + b.down + 2 * pad
    y = pad + b.up
    body = b.draw(pad + TERM, y)
    for x, x1 in ((pad + 3, pad + TERM), (w - pad - 3, w - pad - TERM)):
        body += f'<circle cx="{_n(x)}" cy="{_n(y)}" r="3"/>' + _line(x + (3 if x1 > x else -3), y, x1, y)
    return (f'<svg class="ele-circuit" viewBox="0 0 {_n(w)} {_n(h)}" width="{_n(w)}" height="{_n(h)}" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(c.expr)}" '
            f'style="max-width:{max_width};height:auto;display:block;margin:0 auto" '
            f'preserveAspectRatio="xMidYMid meet"><g fill="none" stroke="currentColor" stroke-width="1.6" '
            f'stroke-linejoin="round" stroke-linecap="round" font-family="Arial, Helvetica, sans-serif">{body}</g></svg>')
