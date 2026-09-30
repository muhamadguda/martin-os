#!/usr/bin/env python3
"""MARTIN OS Plasma Style: every SVG is drawn here, from code.

Plasma slices each frame into nine named elements (topleft, top, ... center) plus
optional prefixes (e.g. "focus-topleft"), hint margins, KWin shadows and blur masks.
We keep those names (that's the contract) but all artwork is ours:

  * body: deep-space glass in ColorScheme-Background (recoloured live by Plasma)
  * a hairline rim, brighter along the TOP edge in the accent colour: surfaces look
    lit from above, like the horizon of MARTIN's orb on the wallpaper
  * soft, wide, low shadows; generous but not bubbly corner radii

Colours come from classes (ColorScheme-*) so the theme follows the colour scheme.
"""
import gzip
import os
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "desktoptheme" / "MartinOS"

STYLE = """<style type="text/css" id="current-color-scheme">
  .ColorScheme-Text { color:#e6ecff; }
  .ColorScheme-Background { color:#0a0d18; }
  .ColorScheme-Highlight { color:#0891b2; }
  .ColorScheme-ButtonFocus { color:#22d3ee; }
  .ColorScheme-ButtonBackground { color:#111626; }
  .ColorScheme-ViewBackground { color:#070912; }
  .ColorScheme-NeutralText { color:#fbbf24; }
  .ColorScheme-NegativeText { color:#fb7185; }
</style>"""

# Semantic paints: (class, opacity)
BG = "ColorScheme-Background"
VIEW = "ColorScheme-ViewBackground"
BTN = "ColorScheme-ButtonBackground"
TEXT = "ColorScheme-Text"
ACC = "ColorScheme-ButtonFocus"
HI = "ColorScheme-Highlight"
WARN = "ColorScheme-NeutralText"


def paint(cls, op):
    if cls is None or op <= 0:
        return 'fill="none"'
    return f'class="{cls}" fill="currentColor" fill-opacity="{op:.3f}"'


def stroke(cls, op, w=1.0):
    if cls is None or op <= 0:
        return 'fill="none" stroke="none"'
    return f'class="{cls}" fill="none" stroke="currentColor" stroke-opacity="{op:.3f}" stroke-width="{w}"'


def box(i, x, y, w, h):
    """Invisible rect that pins an element's bounding box exactly."""
    return f'<rect id="{i}-bbox" x="{x}" y="{y}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>'


class Doc:
    def __init__(self):
        self.parts = []
        self.y = 0            # layout cursor: every frame gets its own row

    def add(self, s):
        self.parts.append(s)

    def write(self, rel):
        w = 1200
        h = self.y + 10
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
               f'<defs>{STYLE}{GRADIENTS}</defs>\n' + "\n".join(self.parts) + "\n</svg>\n")
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        # Plasma loads .svgz (and .svg); ship compressed like upstream themes.
        with gzip.open(str(p) + "z", "wb", compresslevel=9) as f:
            f.write(svg.encode())
        old = Path(str(p))
        if old.exists():
            old.unlink()


GRADIENTS = """
<radialGradient id="sh-corner" cx="0" cy="0" r="1" gradientUnits="objectBoundingBox">
  <stop offset="0" stop-color="#000" stop-opacity="0.34"/>
  <stop offset="0.35" stop-color="#000" stop-opacity="0.16"/>
  <stop offset="0.7" stop-color="#000" stop-opacity="0.05"/>
  <stop offset="1" stop-color="#000" stop-opacity="0"/>
</radialGradient>
"""


def shadow_grad(doc, gid, x1, y1, x2, y2):
    doc.add(f'<defs><linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            '<stop offset="0" stop-color="#000" stop-opacity="0.34"/>'
            '<stop offset="0.35" stop-color="#000" stop-opacity="0.16"/>'
            '<stop offset="0.7" stop-color="#000" stop-opacity="0.05"/>'
            '<stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient></defs>')


def frame(doc, prefix="", r=4, fill=(BG, 0.92), rim=(TEXT, 0.10), top=(ACC, 0.40),
          margins=(8, 8, 8, 8), shadow=0, mask=True, underline=None, inset_fill=None, c=10, glow=None,
          b=None, brackets=None, mask_alpha=1.0):
    """Draw one nine-slice frame at the doc cursor (MARTIN HUD language).

    r         outer corner radius (small: HUD frames are near-square)
    b         border element size (>= r); room for the corner brackets
    fill      body paint
    rim       1 px rim paint for left/right/bottom; top = the top edge (the light line)
    brackets  (paint, length, width): L-shaped marks on each outer corner
    margins   content margins (left, top, right, bottom) -> hint-*-margin
    shadow    KWin shadow size in px (0 = none)
    underline (paint, thickness) bar along the bottom edge; glow = a band above it
    """
    b = max(b or r, r, 2)
    pre = f"{prefix}-" if prefix else ""
    ox, oy = 10 + (shadow or 0), doc.y + 10 + (shadow or 0)
    X = [ox, ox + b, ox + b + c]
    Y = [oy, oy + b, oy + b + c]
    top = top or rim

    def g(name, body, x, y, w, h):
        doc.add(f'<g id="{pre}{name}">{box(pre + name, x, y, w, h)}{body}</g>')

    def corner_body(horiz_paint, fill_paint):
        """Top-left oriented corner in local coords (0..b)."""
        body = ""
        if fill_paint[0] is not None and fill_paint[1] > 0:
            if r > 0:
                body += f'<path d="M{b},0 H{r} A{r},{r} 0 0 0 0,{r} V{b} H{b} Z" {paint(*fill_paint)}/>'
            else:
                body += f'<rect x="0" y="0" width="{b}" height="{b}" {paint(*fill_paint)}/>'
        rr = max(r - 0.5, 0)
        if horiz_paint[0] is not None and horiz_paint[1] > 0:
            if r > 0:
                body += f'<path d="M{b},0.5 H{r} A{rr},{rr} 0 0 0 0.5,{r} V{b}" {stroke(*horiz_paint)}/>'
            else:
                body += f'<path d="M{b},0.5 H0.5 V{b}" {stroke(*horiz_paint)}/>'
        if brackets:
            bp, bl, bw = brackets
            h = bw / 2
            body += (f'<path d="M{h},{bl} V{h} H{bl}" class="{bp[0]}" fill="none" stroke="currentColor" '
                     f'stroke-opacity="{bp[1]:.3f}" stroke-width="{bw}" stroke-linecap="square"/>')
        return body

    for (ci, cj, name) in [(0, 0, "topleft"), (2, 0, "topright"), (0, 2, "bottomleft"), (2, 2, "bottomright")]:
        x, y = X[ci], Y[cj]
        sx = -1 if ci == 2 else 1
        sy = -1 if cj == 2 else 1
        # flip the top-left drawing into place about the element's centre
        tf = f"translate({x + b / 2},{y + b / 2}) scale({sx},{sy}) translate({-b / 2},{-b / 2})"
        body = f'<g transform="{tf}">{corner_body(top if cj == 0 else rim, fill)}</g>'
        g(name, body, x, y, b, b)

    edges = [("top", X[1], Y[0], c, b), ("bottom", X[1], Y[2], c, b),
             ("left", X[0], Y[1], b, c), ("right", X[2], Y[1], b, c)]
    for name, x, y, w, h in edges:
        body = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" {paint(*fill)}/>'
        if name == "top":
            body += f'<line x1="{x}" y1="{y + 0.5}" x2="{x + w}" y2="{y + 0.5}" {stroke(*top)}/>'
        elif name == "bottom":
            body += f'<line x1="{x}" y1="{y + h - 0.5}" x2="{x + w}" y2="{y + h - 0.5}" {stroke(*rim)}/>'
            if underline:
                up, th = underline
                body += f'<rect x="{x}" y="{y + h - th}" width="{w}" height="{th}" {paint(*up)}/>'
                if glow:
                    gp, gh = glow
                    body += f'<rect x="{x}" y="{y + h - th - gh}" width="{w}" height="{gh}" {paint(*gp)}/>'
        elif name == "left":
            body += f'<line x1="{x + 0.5}" y1="{y}" x2="{x + 0.5}" y2="{y + h}" {stroke(*rim)}/>'
        else:
            body += f'<line x1="{x + w - 0.5}" y1="{y}" x2="{x + w - 0.5}" y2="{y + h}" {stroke(*rim)}/>'
        g(name, body, x, y, w, h)
    cfill = inset_fill or fill
    g("center", f'<rect x="{X[1]}" y="{Y[1]}" width="{c}" height="{c}" {paint(*cfill)}/>', X[1], Y[1], c, c)

    L, T, R, B = margins
    mx = ox + 2 * b + c + 20
    for name, w, h in [("hint-left-margin", L, 1), ("hint-top-margin", 1, T),
                       ("hint-right-margin", R, 1), ("hint-bottom-margin", 1, B)]:
        doc.add(f'<rect id="{pre}{name}" x="{mx}" y="{oy}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>')
        mx += 30

    if mask:
        mox = mx + 20
        for (ci, cj, name) in [(0, 0, "topleft"), (2, 0, "topright"), (0, 2, "bottomleft"), (2, 2, "bottomright")]:
            x, y = mox + [0, b, b + c][ci], oy + [0, b, b + c][cj]
            sx = -1 if ci == 2 else 1
            sy = -1 if cj == 2 else 1
            tf = f"translate({x + b / 2},{y + b / 2}) scale({sx},{sy}) translate({-b / 2},{-b / 2})"
            shape = (f'<path d="M{b},0 H{r} A{r},{r} 0 0 0 0,{r} V{b} H{b} Z" fill="#000" fill-opacity="{mask_alpha}"/>' if r > 0
                     else f'<rect x="0" y="0" width="{b}" height="{b}" fill="#000" fill-opacity="{mask_alpha}"/>')
            doc.add(f'<g id="{pre}mask-{name}">{box(pre + "mask-" + name, x, y, b, b)}<g transform="{tf}">{shape}</g></g>')
        for name, x, y, w, h in [("top", mox + b, oy, c, b), ("bottom", mox + b, oy + b + c, c, b),
                                 ("left", mox, oy + b, b, c), ("right", mox + b + c, oy + b, b, c),
                                 ("center", mox + b, oy + b, c, c)]:
            doc.add(f'<rect id="{pre}mask-{name}" x="{x}" y="{y}" width="{w}" height="{h}" fill="#000" fill-opacity="{mask_alpha}"/>')
        mx = mox + 2 * b + c + 20

    if shadow:
        s_ = shadow
        sox, soy = mx + 20, oy
        tag = (prefix or "x").replace("-", "_").replace("+", "_")
        shadow_grad(doc, f"shT{tag}", 0, 1, 0, 0)
        shadow_grad(doc, f"shB{tag}", 0, 0, 0, 1)
        shadow_grad(doc, f"shL{tag}", 1, 0, 0, 0)
        shadow_grad(doc, f"shR{tag}", 0, 0, 1, 0)
        cc = 10
        for (ci, cj, name) in [(0, 0, "topleft"), (2, 0, "topright"), (0, 2, "bottomleft"), (2, 2, "bottomright")]:
            x, y = sox + [0, s_, s_ + cc][ci], soy + [0, s_, s_ + cc][cj]
            fx = x + s_ if ci == 0 else x
            fy = y + s_ if cj == 0 else y
            doc.add(f'<g id="{pre}shadow-{name}">{box(pre + "shadow-" + name, x, y, s_, s_)}'
                    f'<defs><radialGradient id="shc{tag}{name}" cx="{fx}" cy="{fy}" r="{s_}" gradientUnits="userSpaceOnUse">'
                    '<stop offset="0" stop-color="#000" stop-opacity="0.34"/>'
                    '<stop offset="0.35" stop-color="#000" stop-opacity="0.16"/>'
                    '<stop offset="0.7" stop-color="#000" stop-opacity="0.05"/>'
                    '<stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>'
                    f'<rect x="{x}" y="{y}" width="{s_}" height="{s_}" fill="url(#shc{tag}{name})"/></g>')
        for name, gid, x, y, w, h in [("top", f"shT{tag}", sox + s_, soy, cc, s_),
                                      ("bottom", f"shB{tag}", sox + s_, soy + s_ + cc, cc, s_),
                                      ("left", f"shL{tag}", sox, soy + s_, s_, cc),
                                      ("right", f"shR{tag}", sox + s_ + cc, soy + s_, s_, cc)]:
            doc.add(f'<g id="{pre}shadow-{name}">{box(pre + "shadow-" + name, x, y, w, h)}'
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{gid})"/></g>')
        doc.add(f'<rect id="{pre}shadow-center" x="{sox + s_}" y="{soy + s_}" width="{cc}" height="{cc}" fill="#000" fill-opacity="0"/>')
        hx = sox + 2 * s_ + cc + 20
        for name, w, h in [("shadow-hint-left-margin", s_ - 6, 1), ("shadow-hint-top-margin", 1, max(1, s_ - 12)),
                           ("shadow-hint-right-margin", s_ - 6, 1), ("shadow-hint-bottom-margin", 1, s_)]:
            doc.add(f'<rect id="{pre}{name}" x="{hx}" y="{soy}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>')
            hx += 30

    doc.y += 2 * b + c + 20 + 2 * (shadow or 0) + 10


def only_margins(doc, prefix, margins):
    pre = f"{prefix}-" if prefix else ""
    L, T, R, B = margins
    x = 10
    for name, w, h in [("hint-left-margin", L, 1), ("hint-top-margin", 1, T),
                       ("hint-right-margin", R, 1), ("hint-bottom-margin", 1, B)]:
        doc.add(f'<rect id="{pre}{name}" x="{x}" y="{doc.y + 10}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>')
        x += 30
    doc.y += 40


def slider(doc):
    """widgets/slider: hairline groove, cyan fill up to the handle, and the diamond handle of
    MARTIN's Kvantum sliders (the Island's tether). Filled shapes only, no strokes, so nothing
    bleeds past an element's box when Plasma scales it."""
    b, S, c = 2, 18, 9
    oy = doc.y + 10

    def el(name, body, x, y, w, h):
        doc.add(f'<g id="{name}" transform="translate({x},{y})">{box(name, 0, 0, w, h)}{body}</g>')

    # nine-slice grooves: every piece is a plain filled square, so thickness = 2 * b = 4 px
    for n, (prefix, fill) in enumerate([("groove", (TEXT, 0.16)), ("groove-highlight", (ACC, 0.95))]):
        x0 = 10 + n * 40
        cells = {"topleft": (0, 0), "top": (b, 0), "topright": (2 * b, 0), "left": (0, b), "center": (b, b),
                 "right": (2 * b, b), "bottomleft": (0, 2 * b), "bottom": (b, 2 * b), "bottomright": (2 * b, 2 * b)}
        for part, (x, y) in cells.items():
            el(f"{prefix}-{part}", f'<rect width="{b}" height="{b}" {paint(*fill)}/>', x0 + x, oy + y, b, b)
    for n, (pre, (ring, rop), (face, fop), halo) in enumerate([
            ("handle", (ACC, 1.0), (BG, 1.0), None),
            ("hover", (ACC, 1.0), (ACC, 0.22), None),
            ("focus", (ACC, 1.0), (BG, 1.0), (ACC, 0.30)),
            ("shadow", (None, 0), (None, 0), None)]):
        body = ""
        if halo:          # a faint outer diamond for keyboard focus
            body += f'<path d="M{c},-2 L{S + 2},{c} L{c},{S + 2} L-2,{c} Z" {paint(*halo)}/>'
        if ring:
            body += (f'<path d="M{c},1 L{S - 1},{c} L{c},{S - 1} L1,{c} Z" {paint(ring, rop)}/>'
                     f'<path d="M{c},3.2 L{S - 3.2},{c} L{c},{S - 3.2} L3.2,{c} Z" {paint(BG, 1.0)}/>')
            if fop:
                body += f'<path d="M{c},3.2 L{S - 3.2},{c} L{c},{S - 3.2} L3.2,{c} Z" {paint(face, fop)}/>'
            body += f'<path d="M{c},{c - 2.2} L{c + 2.2},{c} L{c},{c + 2.2} L{c - 2.2},{c} Z" {paint(ACC, 1.0)}/>'
        for k, orient in enumerate(("horizontal", "vertical")):
            el(f"{orient}-slider-{pre}", body, 120 + n * 50, oy + k * 26, S, S)
    el("hint-handle-size", "", 340, oy, S, S)
    doc.y += 70


PANEL_INSET = 17


def build():
    BR = lambda op, ln=10, w=1.5: ((ACC, op), ln, w)
    for flavour, alpha in [("", 0.93), ("translucent/", 0.90), ("opaque/", 1.0), ("solid/", 1.0)]:
        d = Doc()   # panel: invisible. The Horizon plasmoid draws the planet and its rim itself.
        # Top/bottom insets: applets get 84 - 2*17 = 50 px, so the system tray keeps one row of
        # icons inside the deck's wing (it fits floor(thickness / 26) rows). The deck itself
        # still spans the full panel height (Horizon draws into the insets).
        frame(d, "", r=0, b=4, fill=(None, 0), rim=(None, 0), top=(None, 0),
              margins=(0, PANEL_INSET, 0, PANEL_INSET), shadow=0, mask=True, mask_alpha=0.0)
        d.write(f"{flavour}widgets/panel-background.svg")

        d = Doc()   # popups / dialogs
        frame(d, "", r=3, b=14, fill=(BG, alpha), rim=(TEXT, 0.10), top=(ACC, 0.40),
              margins=(10, 10, 10, 10), shadow=34, brackets=BR(0.85, 12))
        d.write(f"{flavour}dialogs/background.svg")

        d = Doc()   # tooltips
        frame(d, "", r=2, b=9, fill=(BG, min(1.0, alpha + 0.06)), rim=(TEXT, 0.10), top=(ACC, 0.35),
              margins=(8, 6, 8, 6), shadow=22, brackets=BR(0.7, 7, 1.2))
        d.write(f"{flavour}widgets/tooltip.svg")

        d = Doc()   # desktop widget cards
        frame(d, "", r=3, b=14, fill=(BG, alpha * 0.85), rim=(TEXT, 0.08), top=(ACC, 0.28),
              margins=(12, 12, 12, 12), shadow=0, brackets=BR(0.6, 12))
        d.write(f"{flavour}widgets/background.svg")

    # Taskbar: running = short bar; hover = faint frame + dim brackets; focus = cyan
    # brackets + light bar with glow; attention = amber.
    d = Doc()
    frame(d, "normal", r=0, b=9, fill=(None, 0), rim=(None, 0), top=(None, 0), margins=(5, 5, 5, 5),
          mask=False, underline=((TEXT, 0.40), 2))
    frame(d, "hover", r=2, b=9, fill=(TEXT, 0.05), rim=(None, 0), top=(None, 0), margins=(5, 5, 5, 5),
          mask=False, underline=((TEXT, 0.55), 2), brackets=((TEXT, 0.45), 6, 1.2))
    frame(d, "focus", r=2, b=9, fill=(ACC, 0.09), rim=(None, 0), top=(None, 0), margins=(5, 5, 5, 5),
          mask=False, underline=((ACC, 1.0), 2), glow=((ACC, 0.25), 3), brackets=((ACC, 0.95), 6, 1.5))
    frame(d, "attention", r=2, b=9, fill=(WARN, 0.10), rim=(None, 0), top=(None, 0), margins=(5, 5, 5, 5),
          mask=False, underline=((WARN, 1.0), 2), glow=((WARN, 0.25), 3), brackets=((WARN, 0.9), 6, 1.5))
    frame(d, "minimized", r=0, b=9, fill=(None, 0), rim=(None, 0), top=(None, 0), margins=(5, 5, 5, 5),
          mask=False, underline=((TEXT, 0.18), 2))
    d.write("widgets/tasks.svg")

    d = Doc()   # list / menu highlights in popups
    frame(d, "hover", r=2, b=7, fill=(TEXT, 0.05), rim=(TEXT, 0.06), top=(TEXT, 0.06), margins=(6, 4, 6, 4), mask=False)
    frame(d, "selected", r=2, b=7, fill=(ACC, 0.12), rim=(ACC, 0.25), top=(ACC, 0.30), margins=(6, 4, 6, 4),
          mask=False, brackets=((ACC, 0.9), 5, 1.3))
    frame(d, "selected+hover", r=2, b=7, fill=(ACC, 0.17), rim=(ACC, 0.35), top=(ACC, 0.40), margins=(6, 4, 6, 4),
          mask=False, brackets=((ACC, 1.0), 5, 1.3))
    frame(d, "normal", r=0, b=7, fill=(None, 0), rim=(None, 0), top=(None, 0), margins=(6, 4, 6, 4), mask=False)
    d.write("widgets/viewitem.svg")

    d = Doc()   # buttons
    frame(d, "normal", r=2, b=7, fill=(BTN, 1.0), rim=(TEXT, 0.12), top=(TEXT, 0.16), margins=(8, 5, 8, 5), mask=False)
    frame(d, "pressed", r=2, b=7, fill=(ACC, 0.20), rim=(ACC, 0.50), top=(ACC, 0.50), margins=(8, 5, 8, 5),
          mask=False, brackets=((ACC, 1.0), 5, 1.3))
    frame(d, "hover", r=2, b=7, fill=(None, 0), rim=(ACC, 0.45), top=(ACC, 0.55), margins=(8, 5, 8, 5),
          mask=False, brackets=((ACC, 0.9), 5, 1.3))
    frame(d, "focus", r=2, b=7, fill=(None, 0), rim=(ACC, 0.80), top=(ACC, 0.80), margins=(8, 5, 8, 5),
          mask=False, brackets=((ACC, 1.0), 5, 1.3))
    frame(d, "shadow", r=2, b=7, fill=(None, 0), rim=(None, 0), top=(None, 0), margins=(8, 5, 8, 5), mask=False)
    frame(d, "toolbutton-hover", r=2, b=7, fill=(TEXT, 0.06), rim=(TEXT, 0.08), top=(TEXT, 0.10), margins=(6, 4, 6, 4),
          mask=False, brackets=((ACC, 0.7), 5, 1.2))
    frame(d, "toolbutton-pressed", r=2, b=7, fill=(ACC, 0.18), rim=(ACC, 0.40), top=(ACC, 0.45), margins=(6, 4, 6, 4),
          mask=False, brackets=((ACC, 1.0), 5, 1.2))
    frame(d, "toolbutton-focus", r=2, b=7, fill=(None, 0), rim=(ACC, 0.65), top=(ACC, 0.65), margins=(6, 4, 6, 4), mask=False)
    d.write("widgets/button.svg")

    d = Doc()   # text fields
    frame(d, "base", r=2, b=7, fill=(VIEW, 0.85), rim=(TEXT, 0.12), top=(TEXT, 0.12), margins=(8, 5, 8, 5), mask=False)
    frame(d, "hover", r=2, b=7, fill=(None, 0), rim=(ACC, 0.40), top=(ACC, 0.40), margins=(8, 5, 8, 5), mask=False)
    frame(d, "focus", r=2, b=7, fill=(None, 0), rim=(ACC, 0.85), top=(ACC, 0.85), margins=(8, 5, 8, 5),
          mask=False, brackets=((ACC, 1.0), 5, 1.3))
    d.write("widgets/lineedit.svg")

    d = Doc()   # sliders (volume, brightness, ...)
    slider(d)
    d.write("widgets/slider.svg")

    print("plasma style svgs ok ->", OUT)


if __name__ == "__main__":
    build()
