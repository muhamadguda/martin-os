"""Kvantum widget style from tokens: the theme's language inside every Qt/KDE app.

Corner language per theme: round (squircle-ish arcs), chamfer (cut corners) or square.
Everything is filled geometry in each element's own box (no strokes, no transforms):
Kvantum scales elements by their bounds, so a stroke would bleed past them and leave gaps.
Widget structure (which element each widget uses) comes from Kvantum's KvArcDark.
"""
import configparser
import io
from pathlib import Path

from .util import mix, out_dir

REF = Path("/usr/share/Kvantum/KvArcDark/KvArcDark.kvconfig")
STATES = ("normal", "focused", "pressed", "toggled", "disabled")


class K:
    def __init__(self, t):
        self.t = t
        self.out = []
        self.cur = [0, 0]
        self.corner = t["shape"]["corner"]

    def place(self, w, h):
        x, y = self.cur
        self.cur[0] += w + 4
        if self.cur[0] > 1400:
            self.cur[0] = 0
            self.cur[1] += 48
        return x, y

    def elem(self, eid, w, h, body):
        x, y = self.place(w, h)
        self.out.append(f'<g id="{eid}" transform="translate({x},{y})"><rect width="{w}" height="{h}" fill="none"/>{body}</g>')

    # ---- nine-slice frame -----------------------------------------------------------------
    def frame(self, name, state, F, fill=None, fa=1.0, line=None, la=0.0, r=0, top_bar=None, left_bar=None,
              bottom_bar=None, interior=True, E=10, spec=None, corners=("tl", "tr", "bl", "br")):
        """r: corner size (radius, or chamfer for chamfer themes) applied to `corners`;
        *_bar = (colour, alpha, thickness); spec = (colour, alpha): a 1 px inner light on top."""
        pre = f"{name}-{state}" if state else name
        r = min(r, F)
        cham = self.corner == "chamfer"

        def path(cmds, mx, my):
            d, flip = [], (mx != my)
            for cmd in cmds:
                if cmd[0] == "A":
                    _, rad, x, y, sweep = cmd
                    x, y = (F - x) if mx else x, (F - y) if my else y
                    d.append(f"A{rad:.3f},{rad:.3f} 0 0 {sweep ^ flip} {x:.3f},{y:.3f}")
                else:
                    _, x, y = cmd
                    x, y = (F - x) if mx else x, (F - y) if my else y
                    d.append(f"{cmd[0]}{x:.3f},{y:.3f}")
            return "".join(d) + "Z"

        def shapes(rounded):
            """body and 1 px band for a top-left corner."""
            if not rounded or r <= 0:
                return ([("M", 0, 0), ("L", F, 0), ("L", F, F), ("L", 0, F)],
                        [("M", 0, F), ("L", 0, 0), ("L", F, 0), ("L", F, 1), ("L", 1, 1), ("L", 1, F)])
            if cham:
                k = 0.414
                return ([("M", 0, r), ("L", r, 0), ("L", F, 0), ("L", F, F), ("L", 0, F)],
                        [("M", 0, F), ("L", 0, r), ("L", r, 0), ("L", F, 0), ("L", F, 1), ("L", r + k, 1), ("L", 1, r + k), ("L", 1, F)])
            ri = max(r - 1, 0.01)
            return ([("M", 0, F), ("L", 0, r), ("A", r, r, 0, 1), ("L", F, 0), ("L", F, F)],
                    [("M", 0, F), ("L", 0, r), ("A", r, r, 0, 1), ("L", F, 0), ("L", F, 1), ("L", r, 1),
                     ("A", ri, 1, r, 0), ("L", 1, F)])

        def fl(d):
            return f'<path d="{d}" fill="{fill}" fill-opacity="{fa}"/>' if fill else ""

        def ln(d, col=None, a=None):
            col, a = col or line, la if a is None else a
            return f'<path d="{d}" fill="{col}" fill-opacity="{a}"/>' if col and a > 0 else ""

        def rect(x, y, w, h, b):
            return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{b[0]}" fill-opacity="{b[1]}"/>'
                    if b and w > 0 and h > 0 else "")

        for corner, key in (("topleft", "tl"), ("topright", "tr"), ("bottomleft", "bl"), ("bottomright", "br")):
            mx, my = corner.endswith("right"), corner.startswith("bottom")
            rounded = key in corners
            body, band = shapes(rounded)
            g = f'<rect width="{F}" height="{F}" fill="none"/>' + fl(path(body, mx, my)) + ln(path(band, mx, my))
            ch = r if rounded else 0
            if spec and not my and spec[1] > 0:     # inner specular light along the top edge
                x0 = ch if not mx else 0
                g += rect(x0 if not mx else 0, 1, F - ch, 1, spec)
            if top_bar and not my:
                g += rect(0 if mx else ch, 0, F - ch, top_bar[2], top_bar)
            if bottom_bar and my:
                g += rect(0 if mx else ch, F - bottom_bar[2], F - ch, bottom_bar[2], bottom_bar)
            if left_bar and not mx:
                g += rect(0, 0 if my else ch, left_bar[2], F - ch, left_bar)
            self.elem(f"{pre}-{corner}", F, F, g)
        tb = top_bar[2] if top_bar else 0
        bb = bottom_bar[2] if bottom_bar else 0
        lb = left_bar[2] if left_bar else 0
        sp = rect(0, 1, E, 1, spec) if spec and spec[1] > 0 else ""
        self.elem(f"{pre}-top", E, F, fl(f"M0,0 H{E} V{F} H0 Z") + ln(f"M0,0 H{E} V1 H0 Z") + sp + rect(0, 0, E, tb, top_bar))
        self.elem(f"{pre}-bottom", E, F, fl(f"M0,0 H{E} V{F} H0 Z") + ln(f"M0,{F - 1} H{E} V{F} H0 Z") + rect(0, F - bb, E, bb, bottom_bar))
        self.elem(f"{pre}-left", F, E, fl(f"M0,0 H{F} V{E} H0 Z") + ln(f"M0,0 H1 V{E} H0 Z") + rect(0, 0, lb, E, left_bar))
        self.elem(f"{pre}-right", F, E, fl(f"M0,0 H{F} V{E} H0 Z") + ln(f"M{F - 1},0 H{F} V{E} H{F - 1} Z"))
        if interior:
            self.elem(pre, E, E, fl(f"M0,0 H{E} V{E} H0 Z") or f'<rect width="{E}" height="{E}" fill="none"/>')


def chevron(direction, color, a=1.0, w=1.6, S=16, cap="round"):
    c, r = S / 2, 3.2
    pts = {"down": [(c - r * 1.4, c - r * 0.6), (c, c + r * 0.8), (c + r * 1.4, c - r * 0.6)],
           "up": [(c - r * 1.4, c + r * 0.6), (c, c - r * 0.8), (c + r * 1.4, c + r * 0.6)],
           "right": [(c - r * 0.6, c - r * 1.4), (c + r * 0.8, c), (c - r * 0.6, c + r * 1.4)],
           "left": [(c + r * 0.6, c - r * 1.4), (c - r * 0.8, c), (c + r * 0.6, c + r * 1.4)]}[direction]
    d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{a}" stroke-width="{w}" '
            f'stroke-linecap="{cap}" stroke-linejoin="{"round" if cap == "round" else "miter"}"/>')


def build_svg(t):
    c, s, m = t["c"], t["shape"], t["material"]
    k = K(t)
    tid = t["id"]
    dark = t["dark"]
    INK, SOFT, DIM, FAINT = c["ink"], c["soft"], c["dim"], c["faint"]
    ACC, SEL, BG, BASE = c["accent"], c["select"], c["bg"], c["view"]
    BTN = c["button"]
    BTN_HI = mix(BTN, INK, 0.07 if dark else 0.03)
    ALT = c["surface"]
    LINE = c["line"]
    NEG = c["neg"]
    mono = tid == "monolith"
    cap = "square" if tid in ("monolith", "vanguard") else "round"
    HOT = INK if mono else ACC                       # Monolith: focus is white; red stays for live state
    spec = ("#ffffff", m["spec"] * (0.35 if dark else 0.9)) if m["spec"] else None
    br, fr = s["button"], s["field"]
    Fb = max(4, br if tid != "vanguard" else 5)
    Ff = max(4, fr if tid != "vanguard" else 5)
    cham2 = ("tl", "br") if tid == "vanguard" else ("tl", "tr", "bl", "br")
    cham1 = ("tl",) if tid == "vanguard" else ("tl", "tr", "bl", "br")
    line_a = 0.22 if dark else 0.16
    INK_STATE = {"normal": DIM, "focused": INK, "pressed": HOT, "toggled": HOT, "disabled": FAINT}

    # ---- buttons & combos ----
    for name in ("button", "combo"):
        k.frame(name, "normal", Fb, BTN, 1, LINE, line_a, r=br, corners=cham2, spec=spec)
        k.frame(name, "focused", Fb, BTN_HI, 1, HOT, 0.7, r=br, corners=cham2, spec=spec)
        k.frame(name, "pressed", Fb, HOT, 0.28 if not mono else 0.2, HOT, 0.95, r=br, corners=cham2)
        k.frame(name, "toggled", Fb, HOT, 0.18 if not mono else 0.14, HOT, 0.8, r=br, corners=cham2)
        k.frame(name, "disabled", Fb, BTN, 0.5, LINE, 0.08, r=br, corners=cham2)
    # ---- line edits ----
    under = (HOT, 1, 2) if tid in ("vanguard", "monolith") else None
    k.frame("lineedit", "normal", Ff, BASE, 1, LINE, line_a * 0.9, r=fr, corners=cham1)
    k.frame("lineedit", "focused", Ff, BASE, 1, HOT, 0.75 if under is None else 0.4, r=fr, corners=cham1, bottom_bar=under)
    k.frame("lineedit", "disabled", Ff, BASE, 0.5, LINE, 0.08, r=fr, corners=cham1)
    # ---- generic frames, docks, group boxes ----
    rf = min(s["item"] + 2, 8) if tid != "vanguard" else 3
    Fg = max(3, rf)
    k.frame("common", "normal", Fg, None, 0, LINE, line_a * 0.7, r=rf, corners=cham2, interior=False)
    k.frame("common", "focused", Fg, None, 0, HOT, 0.45, r=rf, corners=cham2, interior=False)
    k.frame("dock", "normal", 1, BG, 1, LINE, 0.12)
    k.frame("dock", "focused", 1, BG, 1, HOT, 0.35)
    k.frame("tabBarFrame", "normal", 1, None, 0, None, 0, interior=False)
    # ---- tabs: flat until chosen ----
    rt = min(br, 8)
    Ft = max(4, rt)
    for name in ("tab", "floating-tab"):
        k.frame(name, "normal", Ft, None, 0, None, 0)
        k.frame(name, "focused", Ft, INK, 0.05, LINE, 0.10, r=rt, corners=("tl", "tr"))
        k.frame(name, "pressed", Ft, HOT, 0.14, HOT, 0.5, r=rt, corners=("tl", "tr"))
        if tid in ("halo", "solace"):   # a raised chip
            k.frame(name, "toggled", Ft, BTN if dark else "#ffffff", 1, LINE, line_a, r=rt, spec=spec)
        else:                          # an underline bar (mono) or a lit top bar (cockpit)
            k.frame(name, "toggled", Ft, BTN, 1, LINE, line_a, r=rt, corners=("tl", "tr"),
                    top_bar=(HOT, 1, 2) if tid == "vanguard" else None,
                    bottom_bar=(HOT, 1, 2) if mono else None)
    k.frame("tabframe", "normal", 3, BG, 1, LINE, line_a * 0.6)
    for side in ("top", "bottom", "left", "right"):
        for j in ("leftjunct", "rightjunct"):
            k.elem(f"tabframe-normal-{side}-{j}", 3, 3, f'<rect width="3" height="3" fill="{BG}"/>')
    k.elem("tab-tear", 8, 16, f'<rect x="3.5" y="0" width="1" height="16" fill="{LINE}" fill-opacity="0.3"/>')
    # ---- headers ----
    k.frame("header", "normal", 2, ALT, 1, LINE, 0.0, bottom_bar=(LINE, 0.16, 1))
    k.frame("header", "focused", 2, BTN_HI, 1, LINE, 0.0, bottom_bar=(HOT, 0.6, 1))
    k.frame("header", "pressed", 2, HOT, 0.16, LINE, 0.0, bottom_bar=(HOT, 0.9, 1))
    k.frame("header", "toggled", 2, ALT, 1, LINE, 0.0, bottom_bar=(HOT, 0.9, 2))
    k.elem("header-separator", 2, 16, f'<rect x="0.5" y="3" width="1" height="10" fill="{LINE}" fill-opacity="0.18"/>')
    # ---- item views ----
    ri = s["item"]
    Fi = max(2, ri)
    bar = (HOT, 1, 2) if tid in ("vanguard", "monolith") else None
    wash = SEL if not mono else INK
    k.frame("itemview", "focused", Fi, INK, 0.06, None, 0, r=ri)
    k.frame("itemview", "pressed", Fi, wash, 0.30 if not mono else 0.2, None, 0, r=ri, left_bar=bar)
    k.frame("itemview", "toggled", Fi, wash, 0.22 if not mono else 0.14, None, 0, r=ri, left_bar=bar)
    k.frame("itemview", "normal", Fi, None, 0, None, 0)
    # ---- menus ----
    rm = s["dialog"] if tid != "vanguard" else 5
    rm = min(rm, 12)
    Fm = max(5, rm)
    mal = {"halo": 0.86, "solace": 0.97, "monolith": 1.0, "vanguard": 0.96}.get(tid, m["alpha"])
    k.frame("menu", "normal", Fm, BG if dark else c["surface"], mal, LINE, line_a, r=rm, corners=cham2, spec=spec)
    for st in ("focused", "pressed", "toggled"):
        k.frame("menuitem", st, max(3, min(ri, 7)), wash, 0.22 if not mono else 0.14, None, 0, r=min(ri, 7), left_bar=bar)
        k.frame("menubaritem", st, 2, wash, 0.18, None, 0, bottom_bar=(HOT, 1, 2))
    k.frame("menubar", "normal", 1, BG, 1, None, 0)
    for side in ("left", "right"):
        k.elem(f"menuitem-{side}-focused", 4, 10, f'<rect width="4" height="10" fill="{wash}" fill-opacity="0.2"/>')
    k.elem("menuitem-tearoff-focused", 10, 6, f'<rect y="2.5" width="10" height="1" fill="{HOT}"/>')
    # ---- tooltips ----
    rtt = min(s["tooltip"], 10)
    k.frame("tooltip", "normal", max(3, rtt), BG if dark else c["surface"], 0.97, LINE, line_a, r=rtt,
            top_bar=(ACC, 0.8, 1) if tid == "vanguard" else None)
    # ---- progress ----
    rp = 2 if tid in ("monolith", "vanguard") else 3
    k.frame("progress", "normal", 3, BASE, 1, LINE, line_a * 0.8, r=rp if tid != "monolith" else 0)
    k.frame("progress-pattern", "normal", 3, ACC if not mono else INK, 0.95, None, 0, r=rp if tid != "monolith" else 0)
    k.frame("progress-pattern", "disabled", 3, FAINT, 0.6, None, 0)
    # ---- scrollbars ----
    rs = 3 if tid in ("halo", "solace") else 0
    k.frame("scrollbarslider", "normal", 3, LINE if dark else c["ink"], 0.24 if dark else 0.22, None, 0, r=rs)
    k.frame("scrollbarslider", "focused", 3, HOT, 0.6, None, 0, r=rs)
    k.frame("scrollbarslider", "pressed", 3, HOT, 0.88, None, 0, r=rs)
    # ---- sliders ----
    k.frame("slider", "normal", 2, LINE if dark else c["ink"], 0.18, None, 0)
    k.frame("slider", "toggled", 2, ACC if not mono else INK, 0.95, None, 0)
    S = 18
    cc = S / 2
    for st in ("normal", "focused", "pressed", "disabled"):
        col = FAINT if st == "disabled" else (ACC if not mono else INK)
        if tid in ("halo", "solace"):
            face = "#ffffff"
            body = (f'<circle cx="{cc}" cy="{cc}" r="{cc - 0.5}" fill="{c["shadow"]}" fill-opacity="0.25"/>'
                    f'<circle cx="{cc}" cy="{cc - 0.5}" r="{cc - 1.5}" fill="{face}"/>'
                    + (f'<circle cx="{cc}" cy="{cc - 0.5}" r="{cc - 1.5}" fill="{col}" fill-opacity="{0.18 if st == "focused" else 0.35}"/>'
                       if st in ("focused", "pressed") else ""))
        elif mono:
            fill = {"normal": BG, "focused": INK, "pressed": INK, "disabled": BG}[st]
            body = (f'<rect x="2" y="2" width="{S - 4}" height="{S - 4}" fill="{col}"/>'
                    f'<rect x="4" y="4" width="{S - 8}" height="{S - 8}" fill="{fill}"/>')
        else:
            fill, fa = {"normal": (BG, 1), "focused": (ACC, 0.25), "pressed": (ACC, 0.6), "disabled": (BG, 1)}[st]
            body = (f'<path d="M{cc},0.5 L{S - 0.5},{cc} L{cc},{S - 0.5} L0.5,{cc} Z" fill="{col}"/>'
                    f'<path d="M{cc},2.6 L{S - 2.6},{cc} L{cc},{S - 2.6} L2.6,{cc} Z" fill="{BG}"/>'
                    f'<path d="M{cc},2.6 L{S - 2.6},{cc} L{cc},{S - 2.6} L2.6,{cc} Z" fill="{fill}" fill-opacity="{fa}"/>'
                    f'<path d="M{cc},{cc - 2.2} L{cc + 2.2},{cc} L{cc},{cc + 2.2} L{cc - 2.2},{cc} Z" fill="{col}"/>')
        k.elem(f"slidercursor-{st}", S, S, body)
    k.elem("slider-tick-normal", 2, 6, f'<rect width="1" height="6" fill="{LINE}" fill-opacity="0.35"/>')
    # ---- focus ring ----
    F, th = 6, 1.5
    if m["brackets"]:
        for corner in ("topleft", "topright", "bottomleft", "bottomright"):
            mx, my = corner.endswith("right"), corner.startswith("bottom")
            x = F - th if mx else 0
            y = F - th if my else 0
            k.elem(f"focus-{corner}", F, F, f'<rect width="{F}" height="{F}" fill="none"/>'
                   f'<rect x="{x}" y="0" width="{th}" height="{F}" fill="{HOT}"/><rect x="0" y="{y}" width="{F}" height="{th}" fill="{HOT}"/>')
        for side in ("top", "bottom"):
            k.elem(f"focus-{side}", 10, F, "")
        for side in ("left", "right"):
            k.elem(f"focus-{side}", F, 10, "")
    else:   # a soft continuous ring in the accent (keyboard users must always see focus)
        k.frame("focus", "", F, None, 0, HOT, 0.85, r=min(5, s["button"]) if tid != "monolith" else 0, interior=False)
    # ---- arrows ----
    for d in ("up", "down", "left", "right"):
        for st in STATES:
            k.elem(f"arrow-{d}-{st}", 16, 16, chevron(d, INK_STATE[st], cap=cap))
            k.elem(f"flat-arrow-{d}-{st}", 16, 16, chevron(d, INK_STATE[st], cap=cap))
    for st in STATES:
        k.elem(f"carrow-{st}", 16, 16, chevron("down", HOT if st in ("focused", "pressed", "toggled") else SOFT, cap=cap))

    # ---- check boxes & radios ----
    def check(st, checked, tri=False, S=16):
        hot = st in ("focused", "pressed")
        on_ink = c["onAccent"] if not mono else "#000000"
        fillc = ACC if not mono else INK
        if tid == "vanguard":
            ch = 4
            shape = f"M0,{ch} L{ch},0 H{S} V{S} H0 Z"
        else:
            rr = {"halo": 4.5, "solace": 5, "monolith": 0}.get(tid, s["check"])
            shape = (f"M{rr},0 H{S - rr} A{rr},{rr} 0 0 1 {S},{rr} V{S - rr} A{rr},{rr} 0 0 1 {S - rr},{S} H{rr} "
                     f"A{rr},{rr} 0 0 1 0,{S - rr} V{rr} A{rr},{rr} 0 0 1 {rr},0 Z") if rr else f"M0,0 H{S} V{S} H0 Z"
        if checked or tri:
            body = f'<path d="{shape}" fill="{fillc}" fill-opacity="{1 if hot else 0.95}"/>'
            if tri:
                body += f'<rect x="4" y="{S / 2 - 1}" width="{S - 8}" height="2" fill="{on_ink}"/>'
            else:
                body += (f'<path d="M3.6,8.4 L6.6,11.4 L12.4,5.2 L11.2,4 L6.6,8.9 L4.8,7.2 Z" fill="{on_ink}"/>')
        else:
            ring = HOT if hot else LINE if dark else c["ink"]
            ra = 0.95 if hot else (0.42 if dark else 0.38)
            body = f'<path d="{shape}" fill="{ring}" fill-opacity="{ra}"/>'
            inner = shape  # inset by 1.5 px using a scale about the centre (fills only)
            body += (f'<g transform="translate(1.5,1.5) scale({(S - 3) / S:.4f})"><path d="{inner}" '
                     f'fill="{BASE if dark else "#ffffff"}"/></g>')
        return body

    def radio(st, checked, S=16):
        hot = st in ("focused", "pressed")
        cc = S / 2
        fillc = ACC if not mono else INK
        if tid == "vanguard":
            outer = lambda i: f'<path d="M{cc},{i} L{S - i},{cc} L{cc},{S - i} L{i},{cc} Z" '
        else:
            outer = lambda i: f'<circle cx="{cc}" cy="{cc}" r="{cc - i}" '
        if checked:
            body = outer(0) + f'fill="{fillc}"/>' + outer(3.6 if tid != "vanguard" else 4.4) + \
                f'fill="{c["onAccent"] if not mono else "#000000"}"/>'
            if tid in ("halo", "solace"):
                body = outer(0) + f'fill="{fillc}"/>' + outer(5) + 'fill="#ffffff"/>'
        else:
            ring = HOT if hot else LINE if dark else c["ink"]
            body = outer(0) + f'fill="{ring}" fill-opacity="{0.95 if hot else (0.42 if dark else 0.38)}"/>' + \
                outer(1.5) + f'fill="{BASE if dark else "#ffffff"}"/>'
        return body

    for pre in ("", "menu-"):
        for st in ("normal", "focused", "pressed", "disabled"):
            k.elem(f"{pre}checkbox-{st}", 16, 16, check(st, False))
            k.elem(f"{pre}checkbox-checked-{st}", 16, 16, check(st, True))
            k.elem(f"{pre}checkbox-tristate-{st}", 16, 16, check(st, False, tri=True))
            k.elem(f"{pre}radio-{st}", 16, 16, radio(st, False))
            k.elem(f"{pre}radio-checked-{st}", 16, 16, radio(st, True))

    def plusminus(plus, col, S=16, r=4, w=1.5):
        cc = S / 2
        d = f'<rect x="{cc - r}" y="{cc - w / 2}" width="{2 * r}" height="{w}" fill="{col}"/>'
        if plus:
            d += f'<rect x="{cc - w / 2}" y="{cc - r}" width="{w}" height="{2 * r}" fill="{col}"/>'
        return d

    def cross(col, a=1.0, S=16, r=3.8, w=1.5):
        cc = S / 2
        return (f'<path d="M{cc - r},{cc - r} L{cc + r},{cc + r} M{cc + r},{cc - r} L{cc - r},{cc + r}" fill="none" '
                f'stroke="{col}" stroke-opacity="{a}" stroke-width="{w}" stroke-linecap="{cap}"/>')

    for st in STATES:
        col = INK_STATE[st]
        k.elem(f"spin-up-{st}", 16, 16, chevron("up", col, cap=cap))
        k.elem(f"spin-down-{st}", 16, 16, chevron("down", col, cap=cap))
        k.elem(f"spin-plus-{st}", 16, 16, plusminus(True, col))
        k.elem(f"spin-minus-{st}", 16, 16, plusminus(False, col))
    for st in ("normal", "pressed"):
        for n in ("spin-separator", "spin-separator-top", "spin-separator-bottom"):
            k.elem(f"{n}-{st}", 2, 16, f'<rect x="0.5" y="3" width="1" height="10" fill="{LINE}" fill-opacity="0.2"/>')
    for st in STATES:
        plate = ""
        if st in ("focused", "pressed"):
            if tid in ("halo", "solace"):
                plate = f'<circle cx="8" cy="8" r="7.5" fill="{NEG}" fill-opacity="{0.2 if st == "focused" else 0.38}"/>'
            else:
                plate = f'<rect x="1" y="1" width="14" height="14" fill="{NEG}" fill-opacity="{0.2 if st == "focused" else 0.38}"/>'
        k.elem(f"tab-close-{st}", 16, 16, plate + cross(NEG if st in ("focused", "pressed") else DIM, 0.4 if st == "disabled" else 1))
        k.elem(f"tree-plus-{st}", 16, 16, chevron("right", INK_STATE[st], w=1.4, cap=cap))
        k.elem(f"tree-minus-{st}", 16, 16, chevron("down", HOT if st != "disabled" else FAINT, w=1.4, cap=cap))
        sc = INK_STATE[st]
        for mdi, g in (("close", cross(sc)), ("minimize", f'<rect x="4" y="7.75" width="8" height="1.5" fill="{sc}"/>'),
                       ("maximize", f'<path d="M4,4 H12 V12 H4 Z M5.4,5.4 V10.6 H10.6 V5.4 Z" fill="{sc}" fill-rule="evenodd"/>'),
                       ("restore", f'<path d="M4,6 H10 V12 H4 Z M5.3,7.3 V10.7 H8.7 V7.3 Z" fill="{sc}" fill-rule="evenodd"/>'
                                   f'<path d="M6,4 H12 V10 H10.7 V5.3 H6 Z" fill="{sc}"/>'),
                       ("shade", f'<rect x="4" y="5.25" width="8" height="1.5" fill="{sc}"/>')):
            k.elem(f"mdi-{mdi}-{st}", 16, 16, g)
    k.elem("mdi-menu-normal", 16, 16, chevron("down", DIM, cap=cap))

    def dots(n, col):
        if tid in ("halo", "solace"):
            return "".join(f'<circle cx="8" cy="{4 + i * 4}" r="1.1" fill="{col}"/>' for i in range(n))
        return "".join(f'<rect x="7" y="{3 + i * 4}" width="2" height="2" fill="{col}"/>' for i in range(n))
    for st in ("normal", "focused", "pressed"):
        col = HOT if st != "normal" else FAINT
        k.elem(f"grip-{st}", 16, 16, dots(3, col))
        k.elem(f"splitter-grip-{st}", 16, 16, dots(3, col))
    for st in ("normal", "focused"):
        col = HOT if st == "focused" else FAINT
        k.elem(f"resize-grip-{st}", 16, 16, f'<path d="M14,6 L6,14 M14,10 L10,14" stroke="{col}" stroke-width="1.2" stroke-linecap="{cap}"/>')
        k.elem(f"titlebar-{st}", 10, 10, f'<rect width="10" height="10" fill="{ALT}"/>')
    k.elem("toolbar-handle", 8, 16, dots(3, FAINT))
    k.elem("button-default-indicator", 8, 8, f'<path d="M8,0 V8 H0 Z" fill="{HOT}" fill-opacity="0.8"/>')
    k.elem("dial", 40, 40, f'<circle cx="20" cy="20" r="18" fill="{BASE}"/><circle cx="20" cy="20" r="18" fill="none" stroke="{LINE}" stroke-opacity="0.3" stroke-width="1.5"/>')
    k.elem("dial-handle", 8, 8, f'<circle cx="4" cy="4" r="4" fill="{HOT}"/>')
    k.elem("dial-notches", 40, 40, "")
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="{k.cur[1] + 60}">' + "".join(k.out) + "</svg>"


def build_config(t):
    c, s = t["c"], t["shape"]
    tid = t["id"]
    dark = t["dark"]
    mono = tid == "monolith"
    INK, SOFT, DIM, FAINT = c["ink"], c["soft"], c["dim"], c["faint"]
    BRIGHT = "#ffffff" if dark else INK            # text on hover / press over a wash
    br = max(4, s["button"] if tid != "vanguard" else 5)
    fr = max(4, s["field"] if tid != "vanguard" else 5)
    ri = max(2, s["item"])
    rm = max(5, min(s["dialog"] if tid != "vanguard" else 5, 12))
    rt = max(4, min(s["button"], 8))
    FR = {"PanelButtonCommand": br, "PanelButtonTool": br, "ComboBox": br, "Dock": 1,
          "GenericFrame": max(3, min(s["item"] + 2, 8) if tid != "vanguard" else 3), "LineEdit": fr, "Tab": rt,
          "TabFrame": 3, "HeaderSection": 2, "Slider": 2, "Progressbar": 3, "ProgressbarContents": 3,
          "ItemView": ri, "ScrollbarSlider": 3, "MenuItem": max(3, min(ri, 7)), "MenuBarItem": 2, "Menu": rm,
          "TabBarFrame": 1, "ToolTip": max(3, min(s["tooltip"], 10)), "Focus": 6}
    on_toggle = INK if not dark else BRIGHT
    TX = {
        "PanelButtonCommand": (INK, BRIGHT, BRIGHT, on_toggle),
        "Tab": (DIM, INK, BRIGHT, INK),
        "MenuItem": (INK, BRIGHT, BRIGHT, BRIGHT),
        "MenuBarItem": (SOFT, BRIGHT, BRIGHT, BRIGHT),
        "HeaderSection": (DIM, INK, BRIGHT, BRIGHT),
        "ItemView": (INK, BRIGHT, BRIGHT, BRIGHT),
        "ToolTip": (INK, INK, INK, INK), "Menu": (INK, INK, INK, INK),
        "DockTitle": (DIM, INK, INK, INK), "GroupBox": (SOFT, INK, INK, INK),
        "TitleBar": (DIM, INK, INK, INK), "ComboBox": (INK, BRIGHT, INK, BRIGHT),
    }
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    cp.read_string(REF.read_text())
    g = cp["%General"]
    g["author"] = "MARTIN OS"
    g["comment"] = f"MARTIN OS {t['name']}: {t['tagline']}"
    g.update({"composite": "true", "menu_shadow_depth": "0", "tooltip_shadow_depth": "0",
              "translucent_windows": "false", "blurring": "false",
              "popup_blurring": "true" if t["material"]["blur"] else "false",
              "animate_states": "true", "scroll_width": "8" if not mono else "6", "slider_width": "4",
              "slider_handle_width": "18", "slider_handle_length": "18", "check_size": "16",
              "progressbar_thickness": "4" if tid != "solace" else "6", "transient_scrollbar": "true",
              "transient_groove": "true", "layout_spacing": "6" if tid != "solace" else "8",
              "layout_margin": "9" if tid != "solace" else "11", "spin_button_width": "24",
              "tooltip_delay": "-1", "submenu_overlap": "0", "menu_separator_height": "9",
              "button_icon_size": "16", "toolbar_icon_size": "22", "small_icon_size": "16",
              "scrollbar_in_view": "true", "combo_menu": "true", "spread_menuitems": "true" if tid == "solace" else "false"})
    hl, hl_ink = c["select"], c["selectInk"]
    cg = cp["GeneralColors"]
    cg.update({"window.color": c["bg"], "base.color": c["view"], "alt.base.color": mix(c["view"], INK, 0.035),
               "button.color": c["button"], "light.color": mix(c["button"], INK, 0.12),
               "mid.light.color": mix(c["button"], INK, 0.06), "dark.color": mix(c["bg"], "#000000", 0.5),
               "mid.color": mix(c["bg"], "#000000", 0.2), "highlight.color": hl,
               "inactive.highlight.color": mix(hl, c["bg"], 0.35), "text.color": INK, "window.text.color": INK,
               "button.text.color": INK, "disabled.text.color": FAINT, "tooltip.text.color": INK,
               "highlight.text.color": hl_ink, "link.color": c["link"], "link.visited.color": c["visited"],
               "progress.indicator.text.color": INK})
    for sec in cp.sections():
        sx = cp[sec]
        if "frame.expansion" in sx or sec in FR:
            sx["frame.expansion"] = "0"
        if sec in FR:
            for side in ("top", "bottom", "left", "right"):
                sx[f"frame.{side}"] = str(FR[sec])
        if sec in TX:
            n, f, p, tt = TX[sec]
            sx["text.normal.color"], sx["text.focus.color"], sx["text.press.color"], sx["text.toggle.color"] = n, f, p, tt
        for kk in list(sx.keys()):
            if kk.startswith("text.") and kk.endswith(".color") and sec not in TX:
                sx[kk] = DIM if "disabled" in kk else BRIGHT if any(state in kk for state in ("focus", "press", "toggle")) else INK
    if mono:
        for sec in ("PanelButtonCommand", "PanelButtonTool", "Tab", "HeaderSection", "MenuBarItem"):
            if sec in cp:
                cp[sec]["text.bold"] = "false"
    cp["ScrollbarSlider"]["interior"] = "true"
    cp["ScrollbarSlider"]["interior.element"] = "scrollbarslider"
    cp["Slider"]["interior"] = "true"
    cp["Menu"]["interior"] = "true"
    cp["Focus"]["frame.patternsize"] = "0"
    cp["Focus"]["frame.element"] = "focus"
    buf = io.StringIO()
    cp.write(buf, space_around_delimiters=False)
    return buf.getvalue()


def build(t):
    d = out_dir(t, "kvantum", t["kname"])
    (d / f"{t['kname']}.svg").write_text(build_svg(t))
    (d / f"{t['kname']}.kvconfig").write_text(build_config(t))
    return d
