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

# Colour follows the layer: warm where you touch it, cool underneath.
APPS, AGENTS, PLATFORM = "#FFB454", "#FF6B9D", "#6C9BFF"
INK, PAPER, MUTED = "#080C1C", "#F5F7FF", "#B4BDD8"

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


BOLD, BODY = Face(700), Face(400)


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


def header(name, W, H, items, base, name_at, lines):
    d, marks, total = device_line(items, base, W)
    secs = 9
    colors = dict(phone=APPS, mac=APPS, agents=AGENTS, cluster=PLATFORM)
    beam = 150
    css = (f".b{{stroke-dasharray:{beam} {total:.0f};stroke-dashoffset:{beam};animation:run {secs}s linear infinite}}"
           f"@keyframes run{{to{{stroke-dashoffset:{-total:.0f}}}}}"
           f".h{{opacity:.38;animation:bloom {secs}s ease-out infinite}}"
           "@keyframes bloom{0%{opacity:1}28%,92%{opacity:.38}100%{opacity:1}}" + STILL)
    defs = "".join(halo("h" + k, colors[k], .55) for k, _, _ in marks)
    defs += (f'<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="0" x2="{W}" y1="0" y2="0">'
             f'<stop offset=".25" stop-color="{APPS}"/><stop offset=".62" stop-color="{AGENTS}"/>'
             f'<stop offset=".88" stop-color="{PLATFORM}"/></linearGradient>'
             f'<clipPath id="c"><rect width="{W}" height="{H}" rx="18"/></clipPath>')
    blooms = "".join(
        f'<ellipse class="h" style="animation-delay:{(at-1)*secs:.2f}s" cx="{x:.0f}" cy="{y:.0f}" rx="{135 if k!="phone" else 95}" ry="105" fill="url(#h{k})"/>'
        for k, (x, y), at in marks)
    stroke = 'fill="none" stroke="url(#g)" stroke-linecap="round" stroke-linejoin="round"'
    beams = "".join(f'<path class="b" d="{d}" {stroke} stroke-width="{w}" opacity="{o}"/>' for w, o in ((16, .14), (8, .3), (3.4, 1)))
    beams += f'<path class="b" d="{d}" fill="none" stroke="#fff" stroke-width="1.3" stroke-linecap="round"/>'
    x, y, size = name_at
    copy = BOLD.text("Josh Menzies", x, y, size, PAPER)
    copy += "".join(BODY.text(s, x, ly, ls, MUTED) for s, ly, ls in lines)
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><style>{css}</style><defs>{defs}</defs>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{INK}"/>{blooms}'
        f'<path d="{d}" {stroke} stroke-width="1.8" opacity=".6"/>{beams}</g>{copy}</svg>')


# ---------------------------------------------------------------- cards

def card(name, title, lines, color, css, art):
    W, H = 400, 236
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
        f'<style>.glow{{animation:g 5s ease-in-out infinite}}@keyframes g{{50%{{opacity:.6}}}}{css}{STILL}</style>'
        f'<defs>{halo("h", color, .42)}<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>'
        f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{INK}"/>'
        f'<ellipse class="glow" cx="200" cy="66" rx="230" ry="120" fill="url(#h)"/>'
        f'<g stroke="{color}" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{art}</g></g>'
        f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="13.5" fill="none" stroke="{color}" stroke-opacity=".45" stroke-width="1.5"/>'
        + BOLD.text(title, 24, 164, 25, PAPER)
        + "".join(BODY.text(s, 24, 190 + i * 21, 15.5, MUTED) for i, s in enumerate(lines)) + "</svg>")


def cards():
    # Casper: speech on the left becomes tidy lines on the right.
    hs = [14, 26, 40, 22, 52, 34, 60, 44, 28, 56, 36, 18, 46, 30, 16]
    bars = "".join(f'<rect class="w" style="animation-delay:{-i*.17:.2f}s" x="{48+i*9}" y="{66-h/2}" width="4" height="{h}" rx="2" fill="{APPS}" stroke="none"/>' for i, h in enumerate(hs))
    words = "".join(f'<path class="t" style="animation-delay:{i*.45:.2f}s" pathLength="100" d="M222 {48+i*18}h{w}" stroke="{PAPER}" stroke-width="5"/>' for i, w in enumerate((128, 104, 72)))
    card("casper", "Casper", ["Hold Fn, talk, let go. Tidy text lands in the", "app you're using, all on your Mac."], APPS,
         ".w{transform-box:fill-box;transform-origin:center;animation:w 1.1s ease-in-out infinite alternate}@keyframes w{from{transform:scaleY(.35)}}"
         ".t{stroke-dasharray:100 200;animation:t 5s ease-out infinite both}@keyframes t{0%{stroke-dashoffset:100;opacity:0}3%{opacity:1}22%,82%{stroke-dashoffset:0;opacity:1}92%,100%{stroke-dashoffset:0;opacity:0}}",
         bars + words)

    # Knurl: turn the dial and the Mac and iPhone follow together.
    ticks = "".join(f'<path d="M200 28v8" transform="rotate({a} 200 66)"/>' for a in range(0, 360, 15))
    card("knurl", "Knurl", ["Music, windows and voice on a side dial and in", "the notch, with an iPhone app to match."], APPS,
         ".d{transform-origin:200px 66px;animation:d 6s cubic-bezier(.6,0,.3,1) infinite}@keyframes d{0%,10%{transform:rotate(-60deg)}45%,60%{transform:rotate(75deg)}95%,100%{transform:rotate(-60deg)}}"
         ".l{animation:l 6s cubic-bezier(.6,0,.3,1) infinite}@keyframes l{0%,10%,95%,100%{stroke-dashoffset:75}45%,60%{stroke-dashoffset:15}}",
         f'<circle cx="200" cy="66" r="42"/><g class="d">{ticks}<path d="M200 44v12" stroke="{PAPER}" stroke-width="4"/></g>'
         f'<rect x="38" y="34" width="96" height="60" rx="6"/><path d="M28 100h116M78 34v4h16v-4"/>'
         f'<rect x="284" y="26" width="44" height="82" rx="9"/><path d="M300 34h12"/>'
         f'<g stroke="{PAPER}" stroke-width="4" stroke-dasharray="100 100"><path class="l" pathLength="100" d="M54 78h64"/><path class="l" pathLength="100" d="M306 96V50"/></g>')

    # AWS Architect: one goal fans out into the artifacts to build it.
    fan = ""
    for i, y in enumerate((26, 66, 106)):
        fan += (f'<path class="f" style="animation-delay:{i*.35:.2f}s" pathLength="100" d="M116 66C170 66 170 {y} 226 {y}"/>'
                f'<g class="n" style="animation-delay:{i*.35+.5:.2f}s"><rect x="228" y="{y-14}" width="98" height="28" rx="6" fill="{AGENTS}" fill-opacity=".16"/>'
                f'<path d="M242 {y}h{(58,40,68)[i]}" stroke="{PAPER}" stroke-width="4"/></g>')
    card("aws-architect-mcp", "AWS Architect MCP", ["Give your agent a goal. It returns a design,", "Terraform, an IAM policy and a cost estimate."], AGENTS,
         ".f{stroke-dasharray:100 200;animation:f 6s ease-out infinite both}@keyframes f{0%{stroke-dashoffset:100}16%,88%{stroke-dashoffset:0;opacity:1}98%,100%{stroke-dashoffset:0;opacity:0}}"
         ".n{animation:n 6s ease-out infinite both}@keyframes n{0%{opacity:0}10%,80%{opacity:1}90%,100%{opacity:0}}"
         ".o{transform-origin:94px 66px;animation:o 6s ease-out infinite}@keyframes o{0%{transform:scale(1.22)}14%{transform:scale(1)}}",
         f'{fan}<g class="o"><circle cx="94" cy="66" r="22" fill="{AGENTS}" fill-opacity=".2"/><circle cx="94" cy="66" r="7" fill="{PAPER}" stroke="none"/></g>')

    # Spawn: press one key, four terminals tile in.
    terms = ""
    for i, (x, y) in enumerate(((186, 18), (276, 18), (186, 70), (276, 70))):
        terms += (f'<g class="s" style="animation-delay:{.25+i*.16:.2f}s"><rect x="{x}" y="{y}" width="82" height="44" rx="5" fill="{AGENTS}" fill-opacity=".14"/>'
                  f'<path d="M{x+11} {y+13}l6 6l-6 6"/><path class="k" d="M{x+24} {y+26}h{(26,14,34,20)[i]}" stroke="{PAPER}" stroke-width="3"/></g>')
    card("spawn", "Spawn", ["One hotkey tiles a set of terminals into your", "free screen space, ready for your agents."], AGENTS,
         ".p{animation:p 6s infinite}@keyframes p{0%,6%{transform:translateY(0)}2%{transform:translateY(7px)}}"
         ".s{transform-box:fill-box;transform-origin:center;animation:s 6s cubic-bezier(.2,.9,.3,1.2) infinite both}@keyframes s{0%{opacity:0;transform:scale(.6)}8%,86%{opacity:1;transform:none}94%,100%{opacity:0;transform:scale(.9)}}"
         ".k{animation:k 1.2s steps(2) infinite}@keyframes k{to{opacity:0}}",
         f'<path d="M62 98q0 12 12 12h44q12 0 12-12" opacity=".5"/><g class="p"><rect x="62" y="30" width="68" height="68" rx="12" fill="{AGENTS}" fill-opacity=".2"/>'
         f'<path d="M108 52l-24 24M84 60v16h16" stroke="{PAPER}" stroke-width="4"/></g>{terms}')

    # Chaos Gym: a pod dies, the heartbeat dips, a replacement comes up.
    def pod(cx, extra=""):
        return f'<path {extra} d="M{cx} 16l21 12v24l-21 12l-21-12V28z" fill="{PLATFORM}" fill-opacity=".22"/>'
    card("chaos-gym", "Chaos Gym", ["A Kubernetes cluster that kills its own pods", "so I can practice diagnosing real failures."], PLATFORM,
         ".x{transform-box:fill-box;transform-origin:center;animation:x 7s ease-in infinite}@keyframes x{0%,30%{opacity:1;transform:none}38%{opacity:0;transform:translateY(26px) rotate(24deg)}39%,58%{opacity:0;transform:scale(.4)}68%,100%{opacity:1;transform:none}}"
         ".e{animation:e 7s infinite;stroke:#FF5A5A}@keyframes e{0%,34%{opacity:0}38%,58%{opacity:.9}68%,100%{opacity:0}}"
         ".m{stroke-dasharray:22 100;animation:m 3.5s linear infinite}@keyframes m{from{stroke-dashoffset:22}to{stroke-dashoffset:-100}}",
         "".join(pod(c) for c in (84, 142, 258, 316)) + pod(200, 'class="x"')
         + '<path class="e" d="M200 16l21 12v24l-21 12l-21-12V28z" stroke-dasharray="4 7"/>'
         + (lambda p: f'<path d="{p}" opacity=".4"/><path class="m" pathLength="100" d="{p}" stroke="{PAPER}" stroke-width="3"/>')(
             "M36 100h58l8-14l10 26l8-12h60l8-8l12 22l10-14h40l8-14l10 26l8-12h88"))

    # Artifact Portal: a file is checked at the gate, then lands in storage.
    card("artifact-portal", "Artifact Portal", ["Role-based file delivery on AWS, built in", "Terraform with approval-gated deploys."], PLATFORM,
         ".v{animation:v 6s cubic-bezier(.6,0,.3,1) infinite}@keyframes v{0%{transform:translateX(0);opacity:0}8%,18%{transform:translateX(0);opacity:1}36%,50%{transform:translateX(119px);opacity:1}72%{transform:translateX(238px);opacity:1}80%,100%{transform:translateX(238px);opacity:0}}"
         ".r{stroke-dasharray:100;animation:r 6s linear infinite}@keyframes r{0%,34%{stroke-dashoffset:100;opacity:1}48%,70%{stroke-dashoffset:0;opacity:1}80%,100%{stroke-dashoffset:0;opacity:0}}"
         ".z{animation:z 6s infinite}@keyframes z{0%,68%{fill-opacity:.1}76%{fill-opacity:.65}100%{fill-opacity:.1}}",
         f'<path d="M50 66h270" opacity=".35" stroke-dasharray="2 8"/><circle cx="200" cy="66" r="38" opacity=".45"/>'
         f'<circle class="r" pathLength="100" cx="200" cy="66" r="38" stroke="{PAPER}" stroke-width="4" transform="rotate(-90 200 66)"/>'
         f'<path class="z" d="M288 40l8 50q24 10 46 0l8-50" fill="{PLATFORM}"/><ellipse cx="319" cy="40" rx="31" ry="9"/>'
         f'<g class="v"><path d="M68 48h18l10 10v26H68z" fill="{INK}" stroke="{PAPER}"/><path d="M75 66h13M75 74h13" stroke="{PAPER}"/></g>')


OUT.mkdir(exist_ok=True)
header("header.svg", 860, 330, [("phone", 70), ("mac", 212), ("agents", 460), ("cluster", 690)], 296, (44, 84, 58),
       [("I build in AI engineering: Mac and iPhone apps, tools for agents,", 122, 21),
        ("and the platforms underneath.", 150, 21)])
header("header-narrow.svg", 440, 340, [("phone", 14), ("mac", 80), ("agents", 230), ("cluster", 353)], 310, (28, 74, 50),
       [("I build in AI engineering: Mac and", 114, 23), ("iPhone apps, tools for agents, and", 144, 23), ("the platforms underneath.", 174, 23)])
cards()
