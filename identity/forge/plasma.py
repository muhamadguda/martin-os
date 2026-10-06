"""Plasma Style (desktoptheme) from tokens: panels, popups, notifications, OSDs, tooltips,
taskbar, list highlights, buttons, fields and sliders. Every SVG is drawn here.

Nine-slice contract (Plasma): each frame is nine named elements (topleft ... center) with an
optional prefix, plus hint-*-margin rects, optional shadow-* and mask-* sets. Colours come
from ColorScheme-* classes so Plasma recolours them live; a few literal paints (white
specular light, warm shadows) are fixed per theme.
"""
import json

from .util import out_dir, write_svgz

BG, VIEW, BTN, TEXT, ACC, HI, WARN = ("ColorScheme-Background", "ColorScheme-ViewBackground",
                                       "ColorScheme-ButtonBackground", "ColorScheme-Text",
                                       "ColorScheme-ButtonFocus", "ColorScheme-Highlight",
                                       "ColorScheme-NeutralText")


def style_block(t):
    c = t["c"]
    return f"""<style type="text/css" id="current-color-scheme">
  .ColorScheme-Text {{ color:{c['ink']}; }}
  .ColorScheme-Background {{ color:{c['bg']}; }}
  .ColorScheme-Highlight {{ color:{c['select']}; }}
  .ColorScheme-ButtonFocus {{ color:{c['accent']}; }}
  .ColorScheme-ButtonBackground {{ color:{c['button']}; }}
  .ColorScheme-ViewBackground {{ color:{c['view']}; }}
  .ColorScheme-NeutralText {{ color:{c['neu']}; }}
  .ColorScheme-NegativeText {{ color:{c['neg']}; }}
</style>"""


def paint(cls, op):
    if cls is None or op <= 0:
        return 'fill="none"'
    if cls.startswith("#"):
        return f'fill="{cls}" fill-opacity="{op:.3f}"'
    return f'class="{cls}" fill="currentColor" fill-opacity="{op:.3f}"'


def stroke(cls, op, w=1.0):
    if cls is None or op <= 0:
        return 'fill="none" stroke="none"'
    if cls.startswith("#"):
        return f'fill="none" stroke="{cls}" stroke-opacity="{op:.3f}" stroke-width="{w}"'
    return f'class="{cls}" fill="none" stroke="currentColor" stroke-opacity="{op:.3f}" stroke-width="{w}"'


def box(i, x, y, w, h):
    return f'<rect id="{i}-bbox" x="{x}" y="{y}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>'


class Doc:
    def __init__(self, t):
        self.t = t
        self.parts = []
        self.y = 0
        self.n = 0

    def add(self, s):
        self.parts.append(s)

    def write(self, rel):
        h = self.y + 10
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="{h}" viewBox="0 0 1400 {h}">\n'
               f'<defs>{style_block(self.t)}</defs>\n' + "\n".join(self.parts) + "\n</svg>\n")
        write_svgz(out_dir(self.t, "desktoptheme", self.t["kname"]) / (rel + "z"), svg)


def frame(doc, prefix="", r=4, fill=(BG, 0.92), rim=(TEXT, 0.10), top=None, margins=(8, 8, 8, 8),
          shadow=0, mask=True, underline=None, c=10, glow=None, b=None, brackets=None,
          mask_alpha=1.0, cham=False, inset_fill=None, shade=("#000000", 0.34), glass=False):
    """One nine-slice frame. r = corner radius (or chamfer size with cham=True); top = the
    paint of the top edge (glass specular light / HUD accent); brackets = (paint, len, width)."""
    b = max(b or r, r, 2)
    pre = f"{prefix}-" if prefix else ""
    sh = shadow or 0
    ox, oy = 10 + sh, doc.y + 10 + sh
    X = [ox, ox + b, ox + b + c]
    Y = [oy, oy + b, oy + b + c]
    top = top or rim
    doc.n += 1
    uid = f"f{doc.n}"

    def g(name, body, x, y, w, h):
        doc.add(f'<g id="{pre}{name}">{box(pre + name, x, y, w, h)}{body}</g>')

    def corner_shape():
        if r <= 0:
            return f'M0,0 H{b} V{b} H0 Z'
        if cham:
            return f'M{b},0 H{r} L0,{r} V{b} H{b} Z'
        return f'M{b},0 H{r} A{r},{r} 0 0 0 0,{r} V{b} H{b} Z'

    def corner_line():
        if r <= 0:
            return f'M{b},0.5 H0.5 V{b}'
        if cham:
            return f'M{b},0.5 H{r + 0.2} L0.5,{r + 0.2} V{b}'
        rr = max(r - 0.5, 0)
        return f'M{b},0.5 H{r} A{rr},{rr} 0 0 0 0.5,{r} V{b}'

    def corner_body(line_paint, fill_paint):
        body = ""
        if fill_paint[0] is not None and fill_paint[1] > 0:
            body += f'<path d="{corner_shape()}" {paint(*fill_paint)}/>'
        if line_paint[0] is not None and line_paint[1] > 0:
            body += f'<path d="{corner_line()}" {stroke(*line_paint)}/>'
        if brackets:
            bp, bl, bw = brackets
            h = bw / 2
            body += (f'<path d="M{h},{bl} V{h} H{bl}" {stroke(bp[0], bp[1], bw)} stroke-linecap="square"/>')
        return body

    for (ci, cj, name) in [(0, 0, "topleft"), (2, 0, "topright"), (0, 2, "bottomleft"), (2, 2, "bottomright")]:
        x, y = X[ci], Y[cj]
        sx = -1 if ci == 2 else 1
        sy = -1 if cj == 2 else 1
        tf = f"translate({x + b / 2},{y + b / 2}) scale({sx},{sy}) translate({-b / 2},{-b / 2})"
        g(name, f'<g transform="{tf}">{corner_body(top if cj == 0 else rim, fill)}</g>', x, y, b, b)

    for name, x, y, w, h in [("top", X[1], Y[0], c, b), ("bottom", X[1], Y[2], c, b),
                             ("left", X[0], Y[1], b, c), ("right", X[2], Y[1], b, c)]:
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
    cf = inset_fill or fill
    g("center", f'<rect x="{X[1]}" y="{Y[1]}" width="{c}" height="{c}" {paint(*cf)}/>', X[1], Y[1], c, c)

    L, T, R, B = margins
    mx = ox + 2 * b + c + 20
    doc.add(f'<rect id="{pre}hint-stretch-borders" x="{mx}" y="{oy + 20}" width="1" height="1" fill="#000" fill-opacity="0"/>')
    for name, w, h in [("hint-left-margin", L, 1), ("hint-top-margin", 1, T),
                       ("hint-right-margin", R, 1), ("hint-bottom-margin", 1, B)]:
        doc.add(f'<rect id="{pre}{name}" x="{mx}" y="{oy}" width="{max(w, 1)}" height="{max(h, 1)}" fill="#000" fill-opacity="0"/>')
        mx += 30

    if mask:
        mox = mx + 20
        for (ci, cj, name) in [(0, 0, "topleft"), (2, 0, "topright"), (0, 2, "bottomleft"), (2, 2, "bottomright")]:
            x, y = mox + [0, b, b + c][ci], oy + [0, b, b + c][cj]
            sx = -1 if ci == 2 else 1
            sy = -1 if cj == 2 else 1
            tf = f"translate({x + b / 2},{y + b / 2}) scale({sx},{sy}) translate({-b / 2},{-b / 2})"
            doc.add(f'<g id="{pre}mask-{name}">{box(pre + "mask-" + name, x, y, b, b)}<g transform="{tf}">'
                    f'<path d="{corner_shape()}" fill="#000" fill-opacity="{mask_alpha}"/></g></g>')
        for name, x, y, w, h in [("top", mox + b, oy, c, b), ("bottom", mox + b, oy + b + c, c, b),
                                 ("left", mox, oy + b, b, c), ("right", mox + b + c, oy + b, b, c),
                                 ("center", mox + b, oy + b, c, c)]:
            doc.add(f'<rect id="{pre}mask-{name}" x="{x}" y="{y}" width="{w}" height="{h}" fill="#000" fill-opacity="{mask_alpha}"/>')
        mx = mox + 2 * b + c + 20

    if sh:
        # KWin places shadow tiles around the window *rectangle*: the corners must carry a
        # ring that hugs the rounded curve, or the transparent corner reads as a pale square.
        # Edge tiles are exactly as thick as their padding, so nothing darkens the glass.
        col, a = shade
        P = {"left": max(1, sh - 6), "top": max(1, sh - 12), "right": max(1, sh - 6), "bottom": sh}

        def stops(r0, R):
            k = lambda v: f"{min(1.0, max(0.0, v / R)):.4f}"
            return (f'<stop offset="{k(max(0, r0 - 1))}" stop-color="{col}" stop-opacity="0"/>'
                    f'<stop offset="{k(r0)}" stop-color="{col}" stop-opacity="{a:.3f}"/>'
                    f'<stop offset="{k(r0 + 0.35 * sh)}" stop-color="{col}" stop-opacity="{a * 0.47:.3f}"/>'
                    f'<stop offset="{k(r0 + 0.7 * sh)}" stop-color="{col}" stop-opacity="{a * 0.15:.3f}"/>'
                    f'<stop offset="{k(r0 + sh)}" stop-color="{col}" stop-opacity="0"/>')
        lin = (f'<stop offset="0" stop-color="{col}" stop-opacity="{a:.3f}"/>'
               f'<stop offset="0.35" stop-color="{col}" stop-opacity="{a * 0.47:.3f}"/>'
               f'<stop offset="0.7" stop-color="{col}" stop-opacity="{a * 0.15:.3f}"/>'
               f'<stop offset="1" stop-color="{col}" stop-opacity="0"/>')
        rr = 0 if cham else r
        sox, soy = mx + 20, oy
        cx0 = sox
        for name, hs, vs in [("topleft", "left", "top"), ("topright", "right", "top"),
                             ("bottomleft", "left", "bottom"), ("bottomright", "right", "bottom")]:
            w, h = P[hs] + rr, P[vs] + rr
            x, y = cx0, soy
            cx = x + (P[hs] + rr if hs == "left" else w - P[hs] - rr)
            cy = y + (P[vs] + rr if vs == "top" else h - P[vs] - rr)
            R = rr + sh + 2
            doc.add(f'<g id="{pre}shadow-{name}">{box(pre + "shadow-" + name, x, y, w, h)}'
                    f'<defs><radialGradient id="{uid}c{name}" cx="{cx}" cy="{cy}" r="{R}" gradientUnits="userSpaceOnUse">{stops(rr, R)}</radialGradient></defs>'
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{uid}c{name})"/></g>')
            cx0 += w + 10
        cc = 10
        # edges: padding outside the window + rr inside it (transparent there: no dark glass)
        for name in ("top", "bottom", "left", "right"):
            th = P[name] + rr
            w, h = (cc, th) if name in ("top", "bottom") else (th, cc)
            x, y = cx0, soy
            # gradient runs from the window edge (alpha a) outward to 0
            if name == "top":
                g0, g1 = (0, y + P[name]), (0, y)
            elif name == "bottom":
                g0, g1 = (0, y + rr), (0, y + th)
            elif name == "left":
                g0, g1 = (x + P[name], 0), (x, 0)
            else:
                g0, g1 = (x + rr, 0), (x + th, 0)
            doc.add(f'<defs><linearGradient id="{uid}sh{name}" gradientUnits="userSpaceOnUse" x1="{g0[0] or x}" y1="{g0[1] or y}" '
                    f'x2="{g1[0] or x}" y2="{g1[1] or y}">{lin}</linearGradient></defs>')
            if name in ("top", "bottom"):
                ox_, oy_ = (y, y + P[name]) if name == "top" else (y + rr, y + th)
                shade_rect = f'<rect x="{x}" y="{ox_}" width="{w}" height="{P[name]}" fill="url(#{uid}sh{name})"/>'
            else:
                ox_ = x if name == "left" else x + rr
                shade_rect = f'<rect x="{ox_}" y="{y}" width="{P[name]}" height="{h}" fill="url(#{uid}sh{name})"/>'
            doc.add(f'<g id="{pre}shadow-{name}">{box(pre + "shadow-" + name, x, y, w, h)}{shade_rect}</g>')
            cx0 += w + 10
        doc.add(f'<rect id="{pre}shadow-center" x="{cx0}" y="{soy}" width="{cc}" height="{cc}" fill="#000" fill-opacity="0"/>')
        hx = cx0 + 30
        for name, side in [("left", "left"), ("top", "top"), ("right", "right"), ("bottom", "bottom")]:
            w, h = (P[side], 1) if side in ("left", "right") else (1, P[side])
            doc.add(f'<rect id="{pre}shadow-hint-{name}-margin" x="{hx}" y="{soy}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>')
            hx += 30
            if rr:
                w, h = (rr, 1) if side in ("left", "right") else (1, rr)
                doc.add(f'<rect id="{pre}shadow-hint-{name}-inset" x="{hx}" y="{soy}" width="{w}" height="{h}" fill="#000" fill-opacity="0"/>')
                hx += 30

    doc.y += 2 * b + c + 20 + 2 * sh + 2 * b + 10


def slider(doc, t):
    """Groove + filled part + handle. Filled shapes only (no strokes) so nothing bleeds when scaled."""
    shape = {"halo": "circle", "solace": "circle", "monolith": "square", "vanguard": "diamond"}.get(t["id"], "circle")
    b, S = 2, 18
    c = S / 2
    oy = doc.y + 10

    def el(name, body, x, y, w, h):
        doc.add(f'<g id="{name}" transform="translate({x},{y})">{box(name, 0, 0, w, h)}{body}</g>')

    groove_a = 0.18 if t["dark"] else 0.16
    for n, (prefix, fill) in enumerate([("groove", (TEXT, groove_a)), ("groove-highlight", (ACC, 0.95))]):
        x0 = 10 + n * 40
        cells = {"topleft": (0, 0), "top": (b, 0), "topright": (2 * b, 0), "left": (0, b), "center": (b, b),
                 "right": (2 * b, b), "bottomleft": (0, 2 * b), "bottom": (b, 2 * b), "bottomright": (2 * b, 2 * b)}
        for part, (x, y) in cells.items():
            el(f"{prefix}-{part}", f'<rect width="{b}" height="{b}" {paint(*fill)}/>', x0 + x, oy + y, b, b)

    def shp(inset):
        if shape == "circle":
            return f'<circle cx="{c}" cy="{c}" r="{c - inset}" '
        if shape == "square":
            return f'<rect x="{inset}" y="{inset}" width="{S - 2 * inset}" height="{S - 2 * inset}" '
        return f'<path d="M{c},{inset} L{S - inset},{c} L{c},{S - inset} L{inset},{c} Z" '

    face = "#ffffff" if shape == "circle" else BG
    for n, (pre, ring, halo, inner) in enumerate([("handle", 1.0, None, 0.0), ("hover", 1.0, None, 0.25),
                                                  ("focus", 1.0, 0.30, 0.0), ("shadow", 0, None, 0)]):
        body = ""
        if ring:
            if halo:
                body += shp(-1.5) + paint(ACC, halo) + "/>"
            if shape == "circle":     # glass/paper knob: white face with an accent ring
                body += shp(1) + paint(ACC, 1.0) + "/>" + shp(3) + paint(face, 1.0) + "/>"
                if inner:
                    body += shp(3) + paint(ACC, inner) + "/>"
            else:
                body += shp(1) + paint(ACC, 1.0) + "/>" + shp(3.2) + paint(BG, 1.0) + "/>"
                body += shp(c - 2.4) + paint(ACC, 1.0) + "/>"
                if inner:
                    body += shp(3.2) + paint(ACC, inner) + "/>"
        for k, orient in enumerate(("horizontal", "vertical")):
            el(f"{orient}-slider-{pre}", body, 120 + n * 50, oy + k * 26, S, S)
    el("hint-handle-size", "", 340, oy, S, S)
    doc.y += 70


PANEL = {   # layout -> (radius, margins, fill alpha key, rim, top)
    "dock": dict(margins=(12, 12, 12, 12)),
    "rail": dict(margins=(6, 10, 6, 10)),
    "pill": dict(margins=(14, 11, 14, 11)),
    "cockpit": dict(margins=(4, 6, 4, 4)),
}


def build(t):
    c, s, m = t["c"], t["shape"], t["material"]
    lay = t["shell"]["layout"]
    lay = {"map": "dock", "shore": "pill", "constellation": "dock"}.get(lay, lay)
    cham = s["corner"] == "chamfer"
    spec = ("#ffffff", m["spec"]) if m["spec"] > 0 else None
    accent_top = (ACC, m["topAccent"]) if m["topAccent"] > 0 else None
    rim = (TEXT, m["rim"])
    top = accent_top or spec or rim
    shade = (c["shadow"], m.get("shadowAlpha", 0.34 if t["dark"] else 0.2))
    BR = (lambda op, ln=10, w=1.5: ((ACC, op), ln, w)) if m["brackets"] else (lambda *a, **k: None)

    for flavour, alpha in [("", m["alpha"]), ("translucent/", m["alpha"]), ("opaque/", 1.0), ("solid/", 1.0)]:
        # ---- panel: the shell's body (the shell plasmoid draws only content) ----
        d = Doc(t)
        pa = m["panelAlpha"] if flavour in ("", "translucent/") else 1.0
        mg = PANEL[lay]["margins"]
        if lay == "dock":    # liquid glass: thin bright rim all round, a brighter specular top
            frame(d, "", r=s["panel"], fill=(BG, pa), rim=("#ffffff", 0.14), top=("#ffffff", 0.34), margins=mg,
                  shadow=0, shade=shade, mask=False)
        elif lay == "pill":
            frame(d, "", r=s["panel"], fill=(BG, pa), rim=rim, top=spec or rim, margins=mg, shadow=m["shadow"], shade=shade)
        elif lay == "rail":
            frame(d, "", r=0, b=2, fill=(BG, pa), rim=(TEXT, 0.16), top=(TEXT, 0.16), margins=mg, shadow=0)
        else:   # cockpit: a full-width strip with a lit top edge
            frame(d, "", r=0, b=3, fill=(BG, pa), rim=(TEXT, 0.08), top=(ACC, 0.65), margins=mg, shadow=0)
        d.write(f"{flavour}widgets/panel-background.svg")

        d = Doc(t)    # popups, notifications, OSD, krunner
        frame(d, "", r=s["dialog"], b=max(s["dialog"], 14), fill=(BG, alpha), rim=rim, top=top,
              margins=(12, 12, 12, 12), shadow=m["shadow"] or 0, brackets=BR(0.85, 12), cham=cham, shade=shade)
        d.write(f"{flavour}dialogs/background.svg")

        d = Doc(t)    # tooltips
        frame(d, "", r=s["tooltip"], b=max(s["tooltip"], 9), fill=(BG, min(1.0, alpha + 0.06)), rim=rim, top=top,
              margins=(9, 6, 9, 6), shadow=min(22, m["shadow"]) if m["shadow"] else 0, brackets=BR(0.7, 7, 1.2),
              cham=cham, shade=shade)
        d.write(f"{flavour}widgets/tooltip.svg")

        d = Doc(t)    # desktop widget cards
        frame(d, "", r=s["dialog"], b=max(s["dialog"], 14), fill=(BG, alpha * 0.85), rim=rim, top=top,
              margins=(14, 14, 14, 14), shadow=0, brackets=BR(0.6, 12), cham=cham)
        d.write(f"{flavour}widgets/background.svg")

    # ---- taskbar (used by the stock task manager if someone adds it) ----
    r = s["item"]
    d = Doc(t)
    frame(d, "normal", r=r, b=max(r, 8), fill=(None, 0), rim=(None, 0), margins=(5, 5, 5, 5), mask=False,
          underline=((TEXT, 0.35), 2))
    frame(d, "hover", r=r, b=max(r, 8), fill=(TEXT, 0.07), rim=(None, 0), margins=(5, 5, 5, 5), mask=False,
          underline=((TEXT, 0.5), 2), brackets=((TEXT, 0.45), 6, 1.2) if m["brackets"] else None, cham=cham)
    frame(d, "focus", r=r, b=max(r, 8), fill=(ACC, 0.12), rim=(None, 0), margins=(5, 5, 5, 5), mask=False,
          underline=((ACC, 1.0), 2), brackets=((ACC, 0.95), 6, 1.5) if m["brackets"] else None, cham=cham)
    frame(d, "attention", r=r, b=max(r, 8), fill=(WARN, 0.12), rim=(None, 0), margins=(5, 5, 5, 5), mask=False,
          underline=((WARN, 1.0), 2), cham=cham)
    frame(d, "minimized", r=r, b=max(r, 8), fill=(None, 0), rim=(None, 0), margins=(5, 5, 5, 5), mask=False,
          underline=((TEXT, 0.18), 2))
    d.write("widgets/tasks.svg")

    # ---- list / menu highlights in popups ----
    mono = t["id"] == "monolith"
    d = Doc(t)
    frame(d, "hover", r=r, b=max(r, 7), fill=(TEXT, 0.07), rim=(None, 0), margins=(7, 5, 7, 5), mask=False, cham=cham)
    sel_fill = (TEXT, 0.14) if mono else (ACC, 0.16)
    frame(d, "selected", r=r, b=max(r, 7), fill=sel_fill, rim=(TEXT, 0.45) if mono else (ACC, 0.28), margins=(7, 5, 7, 5),
          mask=False, brackets=((ACC, 0.9), 5, 1.3) if m["brackets"] else None, cham=cham)
    frame(d, "selected+hover", r=r, b=max(r, 7), fill=(TEXT, 0.2) if mono else (ACC, 0.22),
          rim=(TEXT, 0.6) if mono else (ACC, 0.38), margins=(7, 5, 7, 5), mask=False,
          brackets=((ACC, 1.0), 5, 1.3) if m["brackets"] else None, cham=cham)
    frame(d, "normal", r=0, b=7, fill=(None, 0), rim=(None, 0), margins=(7, 5, 7, 5), mask=False)
    d.write("widgets/viewitem.svg")

    # ---- buttons ----
    r = s["button"]
    bb = max(r, 7)
    d = Doc(t)
    frame(d, "normal", r=r, b=bb, fill=(BTN, 1.0), rim=(TEXT, 0.14 if t["dark"] else 0.12),
          top=spec or (TEXT, 0.18), margins=(9, 6, 9, 6), mask=False, cham=cham)
    frame(d, "pressed", r=r, b=bb, fill=(TEXT, 0.22) if mono else (ACC, 0.24), rim=(TEXT, 0.9) if mono else (ACC, 0.55), margins=(9, 6, 9, 6),
          mask=False, brackets=((ACC, 1.0), 5, 1.3) if m["brackets"] else None, cham=cham)
    frame(d, "hover", r=r, b=bb, fill=(TEXT, 0.05), rim=(ACC, 0.5) if not mono else (TEXT, 0.6),
          margins=(9, 6, 9, 6), mask=False, brackets=((ACC, 0.9), 5, 1.3) if m["brackets"] else None, cham=cham)
    frame(d, "focus", r=r, b=bb, fill=(None, 0), rim=(ACC, 0.85) if not mono else (TEXT, 0.9),
          margins=(9, 6, 9, 6), mask=False, cham=cham)
    frame(d, "shadow", r=r, b=bb, fill=(None, 0), rim=(None, 0), margins=(9, 6, 9, 6), mask=False)
    frame(d, "toolbutton-hover", r=r, b=bb, fill=(TEXT, 0.08), rim=(None, 0), margins=(6, 4, 6, 4), mask=False, cham=cham)
    frame(d, "toolbutton-pressed", r=r, b=bb, fill=(TEXT, 0.2) if mono else (ACC, 0.22), rim=(TEXT, 0.7) if mono else (ACC, 0.4),
          margins=(6, 4, 6, 4), mask=False, cham=cham)
    frame(d, "toolbutton-focus", r=r, b=bb, fill=(None, 0), rim=(ACC, 0.7), margins=(6, 4, 6, 4), mask=False, cham=cham)
    d.write("widgets/button.svg")

    # ---- text fields ----
    r = s["field"]
    d = Doc(t)
    frame(d, "base", r=r, b=max(r, 7), fill=(VIEW, 0.9), rim=(TEXT, 0.16 if t["dark"] else 0.14),
          margins=(9, 6, 9, 6), mask=False, cham=cham)
    frame(d, "hover", r=r, b=max(r, 7), fill=(None, 0), rim=(ACC, 0.45) if not mono else (TEXT, 0.5),
          margins=(9, 6, 9, 6), mask=False, cham=cham)
    frame(d, "focus", r=r, b=max(r, 7), fill=(None, 0), rim=(ACC, 0.9) if not mono else (TEXT, 0.95),
          margins=(9, 6, 9, 6), mask=False, brackets=((ACC, 1.0), 5, 1.3) if m["brackets"] else None, cham=cham)
    d.write("widgets/lineedit.svg")

    d = Doc(t)
    slider(d, t)
    d.write("widgets/slider.svg")

    root = out_dir(t, "desktoptheme", t["kname"])
    (root / "metadata.json").write_text(json.dumps({
        "KPlugin": {"Authors": [{"Name": "MARTIN"}], "Category": "",
                    "Description": f"MARTIN OS {t['name']}: {t['tagline']}", "EnabledByDefault": True,
                    "Id": t["kname"], "License": "LGPL", "Name": f"MARTIN OS · {t['name']}", "Version": "1.0"},
        "X-Plasma-API": "5.0"}, indent=4))
    blur = "true" if m["blur"] else "false"
    (root / "plasmarc").write_text(
        "[Wallpaper]\ndefaultWallpaperTheme=" + t["kname"] + "\ndefaultFileSuffix=.png\ndefaultWidth=1920\n"
        "defaultHeight=1080\n\n[AdaptiveTransparency]\nenabled=" + ("false" if t["id"] == "monolith" else "true") +
        f"\n\n[ContrastEffect]\nenabled={blur}\ncontrast=0.9\nintensity={1.0 if t['dark'] else 1.05}\nsaturation=1.6\n\n"
        f"[BlurBehindEffect]\nenabled={blur}\n")
    return root
