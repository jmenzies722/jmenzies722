"""Render the animated SVGs used by README.md.

GitHub shows README images without scripts or web fonts, so text is converted
to outlines and all motion is CSS inside each SVG.

    pip install fonttools brotli uharfbuzz svgpathtools
    npm pack @fontsource/bricolage-grotesque   # SIL OFL; unpack it anywhere
    python scripts/render_assets.py path/to/package/files
"""
import io, math, sys
from pathlib import Path
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from svgpathtools import parse_path

FILES = Path(sys.argv[1])
OUT = Path(__file__).resolve().parent.parent / "assets"

# One accent. Line work is quiet; only the part that moves is lit.
GLOW, LINE = "#7FA2FF", "#7C86A3"
INK, PAPER, MUTED, EDGE = "#0A0D16", "#F4F6FC", "#9AA3BC", "#252D42"

STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


class Face:
    def __init__(self, weight):
        f = TTFont(FILES / f"bricolage-grotesque-latin-{weight}-normal.woff2")
        f.flavor = None
        buf = io.BytesIO(); f.save(buf)
        self.glyphs, self.order = f.getGlyphSet(), f.getGlyphOrder()
        self.upem = f["head"].unitsPerEm
        self.font = hb.Font(hb.Face(buf.getvalue()))

    def text(self, s, x, y, size, fill):
        b = hb.Buffer(); b.add_str(s); b.guess_segment_properties(); hb.shape(self.font, b)
        k, pen = size / self.upem, SVGPathPen(self.glyphs, lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for info, pos in zip(b.glyph_infos, b.glyph_positions):
            self.glyphs[self.order[info.codepoint]].draw(TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, y)))
            x += pos.x_advance * k
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


BOLD, BODY = Face(600), Face(400)


def halo(id, color, strength=.5):
    return (f'<radialGradient id="{id}"><stop offset="0" stop-color="{color}" stop-opacity="{strength}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')


# ---------------------------------------------------------------- header

def bearing(a, b): return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def point(c, deg):
    t = math.radians(deg)
    return f"{c[0] + c[2] * math.cos(t):.2f} {c[1] + c[2] * math.sin(t):.2f}"


def arc(c, start, end):
    turn = (end - start) % 360
    return f"A{c[2]} {c[2]} 0 {int(turn > 180)} 1 {point(c, end)}" if turn else ""


def ring(c, enter, leave):
    """Line to a circle, all the way round it, then on to the exit angle."""
    return "L" + point(c, enter) + arc(c, enter, enter + 180) + arc(c, enter + 180, enter + 360) + arc(c, enter, leave)


def device_line(items, base, end):
    """One unbroken stroke that draws each object, returning to the baseline."""
    d, marks = f"M0 {base}", []
    for kind, x in items:
        if kind == "phone":
            w, h, r = 46, 88, 10
            seg = (f"H{x+w-r}q{r} 0 {r} {-r}V{base-h+r}q0 {-r} {-r} {-r}H{x+r}q{-r} 0 {-r} {r}V{base-r}q0 {r} {r} {r}H{x+w-r}")
            mid = (x + w / 2, base - h / 2)
        elif kind == "mac":
            w, h, r = 132, 84, 9
            t = base - 10
            seg = (f"H{x+w+16}q-2 -10 -16 -10V{t-h+r}q0 {-r} {-r} {-r}H{x+r}q{-r} 0 {-r} {r}V{t}H{x+w}H{x}q-14 0 -16 10H{x+w+16}")
            mid = (x + w / 2, base - 52)
        elif kind == "agents":
            n1, hub, n2, n3 = (x+18, base-24, 8), (x+60, base-54, 14), (x+104, base-88, 8), (x+102, base-24, 8)
            t1, t2, t3 = bearing(hub, n1), bearing(hub, n2), bearing(hub, n3)
            seg = (f"H{x}" + ring(n1, 120, t1 + 180) + ring(hub, t1, t2) + ring(n2, t2 + 180, t2 + 180)
                   + "L" + point(hub, t2) + arc(hub, t2, t3) + ring(n3, t3 + 180, 60) + f"L{x+122} {base}")
            mid = (x + 60, base - 50)
        else:
            # Three hexagons sharing one vertex, so the stroke never cuts across a cell.
            s, w = 24, 24 * .866
            v = [(x+w, base), (x, base-s/2), (x, base-1.5*s), (x+w, base-2*s), (x+2*w, base-1.5*s), (x+2*w, base-s/2)]
            def go(pts): return "".join(f"L{a:.1f} {b:.1f}" for a, b in pts)
            top = [(x+w, base-2*s), (x+w, base-3*s), (x+2*w, base-3.5*s), (x+3*w, base-3*s), (x+3*w, base-2*s), (x+2*w, base-1.5*s)]
            right = [(x+3*w, base-2*s), (x+4*w, base-1.5*s), (x+4*w, base-s/2), (x+3*w, base), (x+2*w, base-s/2), (x+2*w, base-1.5*s)]
            seg = f"H{x+w:.1f}" + go(v[1:]) + go([v[0], v[5], v[4]]) + go(top) + go(right) + go([v[5], (x+3*w, base)])
            mid = (x + 2 * w, base - 42)
        before = parse_path(d).length()
        d += seg
        marks.append((kind, mid, (before + parse_path(d).length()) / 2))
    d += f"H{end}"
    total = parse_path(d).length()
    return d, [(k, m, at / total) for k, m, at in marks], total


def header(name, W, H, items, base, inset, name_at, lines, stroke):
    d, marks, total = device_line(items, base, W)
    secs, run = 11, total + 260
    css, comet = "", ""
    # Strokes of different lengths share one leading edge, which tapers the tail.
    for i, (tail, width, op, col) in enumerate(((240, stroke, .35, GLOW), (150, stroke, .5, GLOW), (70, stroke + .3, 1, PAPER),
                                                (110, 7, .10, GLOW), (50, 13, .10, GLOW))):
        css += (f".b{i}{{stroke-dasharray:{tail} {run+300:.0f};stroke-dashoffset:{tail};animation:b{i} {secs}s linear infinite}}"
                f"@keyframes b{i}{{to{{stroke-dashoffset:{tail-run:.0f}}}}}")
        comet += f'<path class="b{i}" d="{d}" stroke="{col}" stroke-width="{width}" opacity="{op}"/>'
    css += (f".h{{opacity:.16;animation:h {secs}s ease-in-out infinite}}"
            "@keyframes h{0%{opacity:.75}22%,88%{opacity:.16}100%{opacity:.75}}" + STILL)
    blooms = "".join(
        f'<ellipse class="h" style="animation-delay:{(at*total/run-1)*secs:.2f}s" cx="{x:.0f}" cy="{y:.0f}" rx="{W*.16:.0f}" ry="{H*.34:.0f}" fill="url(#h)"/>'
        for _, (x, y), at in marks)
    defs = (halo("h", GLOW, .42) + f'<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="{inset}" x2="{W-inset}" y1="0" y2="0">'
            f'<stop offset="0" stop-color="{LINE}" stop-opacity="0"/><stop offset=".12" stop-color="{LINE}"/>'
            f'<stop offset=".88" stop-color="{LINE}"/><stop offset="1" stop-color="{LINE}" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="c"><rect x="{inset}" width="{W-2*inset}" height="{H}" rx="20"/></clipPath>')
    x, y, size = name_at
    copy = BOLD.text("Josh Menzies", x, y, size, PAPER) + "".join(BODY.text(t, x, ly, ls, MUTED) for t, ly, ls in lines)
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><style>{css}</style><defs>{defs}</defs>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{INK}"/>{blooms}'
        f'<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="{d}" stroke="url(#g)" stroke-width="{stroke}" opacity=".75"/>{comet}</g></g><rect x="{inset+.5}" y=".5" width="{W-2*inset-1}" height="{H-1}" rx="19.5" fill="none" stroke="{EDGE}"/>{copy}</svg>')


OUT.mkdir(exist_ok=True)
header("header.svg", 808, 340, [("phone", 96), ("mac", 226), ("agents", 446), ("cluster", 640)], 296, 7, (46, 84, 46),
       [("Builder in AI engineering. Mac and iPhone apps,", 120, 20), ("agent tools, and the platforms beneath them.", 147, 20)], 1.5)
header("header-narrow.svg", 500, 390, [("phone", 32), ("mac", 104), ("agents", 262), ("cluster", 388)], 346, 6, (36, 82, 50),
       [("Builder in AI engineering. Mac and", 127, 25), ("iPhone apps, agent tools, and the", 160, 25), ("platforms beneath them.", 193, 25)], 1.9)
