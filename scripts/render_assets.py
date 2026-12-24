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


# ---------------------------------------------------------------- cards

def card(name, title, line, css, art):
    """Art is drawn inside a 240 x 72 box centred on (200, 82)."""
    W, H = 400, 226
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><style>{css}{STILL}</style>'
        f'<defs>{halo("h", GLOW, .2)}<clipPath id="c"><rect x="5" y="4" width="390" height="218" rx="16"/></clipPath></defs>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{INK}"/><ellipse cx="200" cy="82" rx="190" ry="96" fill="url(#h)"/>'
        f'<g stroke="{LINE}" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{art}</g></g>'
        f'<rect x="5.5" y="4.5" width="389" height="217" rx="15.5" fill="none" stroke="{EDGE}"/>'
        + BOLD.text(title, 30, 172, 21, PAPER) + BODY.text(line, 30, 196, 15.5, MUTED) + "</svg>")


def cards():
    # Speech on the left becomes tidy lines on the right.
    hs = [10, 18, 30, 20, 44, 30, 58, 72, 46, 62, 34, 48, 24, 32, 16, 10]
    bars = "".join(f'<rect class="w" style="animation-delay:{-i*.21:.2f}s" x="{80+i*7}" y="{82-h/2}" width="3" height="{h}" rx="1.5" fill="{GLOW}" stroke="none"/>' for i, h in enumerate(hs))
    words = "".join(f'<path class="t t{i}" pathLength="100" d="M226 {64+i*18}h{w}" stroke="{PAPER}" stroke-width="3"/>' for i, w in enumerate((94, 76, 52)))
    card("casper", "Casper", "Voice dictation that stays on your Mac",
         ".w{transform-box:fill-box;transform-origin:center;animation:w 1.5s ease-in-out infinite alternate}@keyframes w{from{transform:scaleY(.3)}}"
         ".t{stroke-dasharray:100 200}" + "".join(
             f".t{i}{{animation:t{i} 7s ease-out infinite}}@keyframes t{i}{{0%,{i*9}%{{stroke-dashoffset:100;opacity:0}}{i*9+2}%{{opacity:1}}"
             f"{i*9+18}%,86%{{stroke-dashoffset:0;opacity:1}}96%,100%{{stroke-dashoffset:0;opacity:0}}}}" for i in range(3)),
         bars + words)

    # Turn the dial; the level on the Mac and iPhone follows.
    ticks = "".join(f'<path d="M200 52v5" transform="rotate({a} 200 82)"/>' for a in range(0, 360, 20))
    ease = "7s cubic-bezier(.65,0,.35,1) infinite"
    card("knurl", "Knurl", "A Mac control desk with an iPhone app",
         f".d{{transform-origin:200px 82px;animation:d {ease}}}@keyframes d{{0%,8%,96%,100%{{transform:rotate(-60deg)}}46%,58%{{transform:rotate(80deg)}}}}"
         f".l{{stroke-dasharray:100 100;animation:l {ease}}}@keyframes l{{0%,8%,96%,100%{{stroke-dashoffset:72}}46%,58%{{stroke-dashoffset:12}}}}",
         f'<circle cx="200" cy="82" r="36"/><g class="d">{ticks}<path d="M200 62v9" stroke="{GLOW}" stroke-width="3"/></g>'
         f'<rect x="70" y="56" width="68" height="46" rx="5"/><path d="M62 108h84"/><rect x="262" y="48" width="36" height="68" rx="8"/><path d="M276 54h8"/>'
         f'<g stroke="{GLOW}" stroke-width="3"><path class="l" pathLength="100" d="M83 90h42"/><path class="l" pathLength="100" d="M280 104V68"/></g>')

    # One goal fans out into finished files.
    fan = ""
    for i, y in enumerate((54, 82, 110)):
        curve = f"M118 82C168 82 168 {y} 218 {y}"
        fan += (f'<path d="{curve}" opacity=".55"/><path class="f" style="animation-delay:{i*.3:.2f}s" pathLength="100" d="{curve}" stroke="{GLOW}" stroke-width="2"/>'
                f'<rect x="220" y="{y-9}" width="88" height="18" rx="5"/><path class="n" style="animation-delay:{i*.3:.2f}s" d="M230 {y}h{(52,36,62)[i]}" stroke="{PAPER}" stroke-width="2.5"/>')
    card("aws-architect-mcp", "AWS Architect MCP", "Turns an agent's goal into AWS architecture",
         ".f{stroke-dasharray:40 200;animation:f 6s ease-in-out infinite both}@keyframes f{0%{stroke-dashoffset:41}30%,100%{stroke-dashoffset:-101}}"
         ".n{animation:n 6s ease-out infinite both}@keyframes n{0%,20%{opacity:.15}32%,82%{opacity:1}100%{opacity:.15}}"
         ".o{animation:o 6s ease-out infinite}@keyframes o{0%,8%{fill-opacity:1}40%,85%{fill-opacity:.45}100%{fill-opacity:1}}",
         f'{fan}<circle cx="104" cy="82" r="14"/><circle class="o" cx="104" cy="82" r="5" fill="{GLOW}" stroke="none"/>')

    # A pod dies, the trace dips, a replacement comes up.
    def pod(cx): return f"M{cx} 48l17 10v20l-17 10l-17-10V58z"
    trace = "M80 112h74l7-9l10 18l8-9h16l8 9l9-9h16l7-9l10 18l8-9h67"
    card("chaos-gym", "Chaos Gym", "A cluster that breaks itself so I can diagnose it",
         ".x{transform-box:fill-box;transform-origin:center;animation:x 8s ease-in-out infinite}@keyframes x{0%,30%{opacity:1;transform:none}38%,56%{opacity:0;transform:scale(.7)}68%,100%{opacity:1;transform:none}}"
         ".m{stroke-dasharray:18 200;animation:m 4s linear infinite}@keyframes m{from{stroke-dashoffset:18}to{stroke-dashoffset:-100}}",
         "".join(f'<path d="{pod(c)}"/>' for c in (104, 152, 248, 296)) + f'<path d="{pod(200)}" stroke-dasharray="3 5" opacity=".6"/>'
         f'<path class="x" d="{pod(200)}" stroke="{GLOW}" fill="{GLOW}" fill-opacity=".25"/>'
         f'<path d="{trace}" opacity=".55"/><path class="m" pathLength="100" d="{trace}" stroke="{PAPER}" stroke-width="2"/>')


OUT.mkdir(exist_ok=True)
header("header.svg", 808, 340, [("phone", 96), ("mac", 226), ("agents", 446), ("cluster", 640)], 296, 7, (46, 84, 46),
       [("Builder in AI engineering. Mac and iPhone apps,", 120, 20), ("agent tools, and the platforms beneath them.", 147, 20)], 1.5)
header("header-narrow.svg", 500, 390, [("phone", 32), ("mac", 104), ("agents", 262), ("cluster", 388)], 346, 6, (36, 82, 50),
       [("Builder in AI engineering. Mac and", 127, 25), ("iPhone apps, agent tools, and the", 160, 25), ("platforms beneath them.", 193, 25)], 1.9)
cards()
