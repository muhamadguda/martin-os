#!/usr/bin/env python3
"""MARTIN OS widget style (Kvantum): the deck's language inside every Qt/KDE app.

  buttons, combos   dark glass with a chamfered top-left and bottom-right corner;
                    hover lights the edge cyan, press fills it
  fields            recessed, chamfered top-left; focus draws a cyan underline
  tabs              flat until chosen; the active tab gets a cyan bar and chamfers
  selection         a cyan wash with a bright bar on the left edge
  focus             bracket corners, like the deck's app cells
  radio / sliders   diamonds (the Island's tether), checkboxes chamfered squares
  menus, tooltips   navy glass with a hairline

Widget structure (which element each widget uses) comes from Kvantum's KvArcDark;
every element is redrawn here and every size/colour is ours.
Writes kvantum/MartinOS/{MartinOS.kvconfig, MartinOS.svg}.
"""

import configparser
import io
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "kvantum" / "MartinOS"
REF = Path("/usr/share/Kvantum/KvArcDark/KvArcDark.kvconfig")

BG = "#0a0d18"
BASE = "#070a14"
ALT = "#0d1222"
BTN = "#111726"
BTN_HI = "#16203a"
LINE = "#8cc8ff"          # used with low alpha
CYAN = "#22d3ee"
VIOLET = "#a855f7"
ROSE = "#fb7185"
INK = "#e6ecff"
SOFT = "#b8c1d9"
DIM = "#8a95b0"
FAINT = "#4f5870"
DARK = "#06121a"

STATES = ("normal", "focused", "pressed", "toggled", "disabled")
PARTS = ("topleft", "top", "topright", "left", "right", "bottomleft", "bottom", "bottomright")

out = []          # svg fragments
cursor = [0, 0]   # layout position (ids matter, positions don't; keep them apart)


def place(w, h):
    x, y = cursor
    cursor[0] += w + 4
    if cursor[0] > 1400:
        cursor[0] = 0
        cursor[1] += 40
    return x, y


def elem(eid, w, h, body):
    x, y = place(w, h)
    out.append(f'<g id="{eid}" transform="translate({x},{y})"><rect width="{w}" height="{h}" fill="none"/>{body}</g>')


# ---- nine-slice frames ------------------------------------------------------------------
def frame(name, state, F, fill=None, fa=1.0, stroke=None, sa=0.0, cham=(), top_bar=None, left_bar=None,
          bottom_bar=None, interior=True, E=10):
    """cham: corners to chamfer ('tl','tr','bl','br'); *_bar: (color, alpha, thickness).
    Everything is filled geometry in the element's own coordinates: no transforms and no
    strokes, so every element's bounds are exactly its box (Kvantum scales by bounds)."""
    c = max(1.0, F - 1.0)
    k = 0.414                       # inset of a 1 px band along a 45° chamfer
    pre = f"{name}-{state}" if state else name
    fl = lambda d: f'<path d="{d}" fill="{fill}" fill-opacity="{fa}"/>' if fill else ""
    ln = lambda d: f'<path d="{d}" fill="{stroke}" fill-opacity="{sa}"/>' if stroke and sa > 0 else ""
    rect = lambda x, y, w, h, b: (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{b[0]}" fill-opacity="{b[1]}"/>'
                                   if b and w > 0 and h > 0 else "")

    def P(pts, mx, my):
        return "M" + " L".join(f"{(F - x) if mx else x:.3f},{(F - y) if my else y:.3f}" for x, y in pts) + " Z"

    for corner, key in (("topleft", "tl"), ("topright", "tr"), ("bottomleft", "bl"), ("bottomright", "br")):
        mx, my = corner.endswith("right"), corner.startswith("bottom")
        if key in cham:
            body = [(0, c), (c, 0), (F, 0), (F, F), (0, F)]
            band = [(0, F), (0, c), (c, 0), (F, 0), (F, 1), (c + k, 1), (1, c + k), (1, F)]
        else:
            body = [(0, 0), (F, 0), (F, F), (0, F)]
            band = [(0, F), (0, 0), (F, 0), (F, 1), (1, 1), (1, F)]
        g = f'<rect width="{F}" height="{F}" fill="none"/>' + fl(P(body, mx, my)) + ln(P(band, mx, my))
        ch = c if key in cham else 0
        if top_bar and not my:
            t = top_bar[2]
            g += rect(0 if mx else ch, 0, F - ch, t, top_bar)
        if bottom_bar and my:
            t = bottom_bar[2]
            g += rect(0 if mx else ch, F - t, F - ch, t, bottom_bar)
        if left_bar and not mx:
            t = left_bar[2]
            g += rect(0, 0 if my else ch, t, F - ch, left_bar)
        elem(f"{pre}-{corner}", F, F, g)
    tb = top_bar[2] if top_bar else 0
    bb = bottom_bar[2] if bottom_bar else 0
    lb = left_bar[2] if left_bar else 0
    elem(f"{pre}-top", E, F, fl(f"M0,0 H{E} V{F} H0 Z") + ln(f"M0,0 H{E} V1 H0 Z") + rect(0, 0, E, tb, top_bar))
    elem(f"{pre}-bottom", E, F, fl(f"M0,0 H{E} V{F} H0 Z") + ln(f"M0,{F - 1} H{E} V{F} H0 Z") + rect(0, F - bb, E, bb, bottom_bar))
    elem(f"{pre}-left", F, E, fl(f"M0,0 H{F} V{E} H0 Z") + ln(f"M0,0 H1 V{E} H0 Z") + rect(0, 0, lb, E, left_bar))
    elem(f"{pre}-right", F, E, fl(f"M0,0 H{F} V{E} H0 Z") + ln(f"M{F - 1},0 H{F} V{E} H{F - 1} Z"))
    if interior:
        elem(pre, E, E, fl(f"M0,0 H{E} V{E} H0 Z") or f'<rect width="{E}" height="{E}" fill="none"/>')


# ---- indicators ---------------------------------------------------------------------------
def chevron(direction, color, a=1.0, w=1.6, S=16):
    c, r = S / 2, 3.2
    pts = {"down": [(c - r * 1.4, c - r * 0.6), (c, c + r * 0.8), (c + r * 1.4, c - r * 0.6)],
           "up": [(c - r * 1.4, c + r * 0.6), (c, c - r * 0.8), (c + r * 1.4, c + r * 0.6)],
           "right": [(c - r * 0.6, c - r * 1.4), (c + r * 0.8, c), (c - r * 0.6, c + r * 1.4)],
           "left": [(c + r * 0.6, c - r * 1.4), (c - r * 0.8, c), (c + r * 0.6, c + r * 1.4)]}[direction]
    d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{a}" stroke-width="{w}" stroke-linecap="square"/>'


STATE_INK = {"normal": DIM, "focused": INK, "pressed": CYAN, "toggled": CYAN, "disabled": FAINT}


def check_box(state, checked, tri=False, S=16):
    hot = state in ("focused", "pressed")
    c = 4
    shape = f"M0.75,{c} L{c},0.75 H{S - 0.75} V{S - 0.75} H0.75 Z"
    if checked or tri:
        body = f'<path d="{shape}" fill="{CYAN}" fill-opacity="{1 if hot else 0.9}" stroke="{CYAN}" stroke-width="1.5"/>'
        if tri:
            body += f'<rect x="4" y="{S / 2 - 1}" width="{S - 8}" height="2" fill="{DARK}"/>'
        else:
            body += f'<path d="M4,8.5 L7,11.5 L12.5,5" fill="none" stroke="{DARK}" stroke-width="2" stroke-linecap="square"/>'
    else:
        body = (f'<path d="{shape}" fill="{BASE}" stroke="{CYAN if hot else LINE}" '
                f'stroke-opacity="{0.9 if hot else 0.35}" stroke-width="1.5"/>')
    return body


def diamond(state, checked, S=16):
    hot = state in ("focused", "pressed")
    c = S / 2
    outer = f"M{c},0.9 L{S - 0.9},{c} L{c},{S - 0.9} L0.9,{c} Z"
    body = (f'<path d="{outer}" fill="{BASE}" stroke="{CYAN if (hot or checked) else LINE}" '
            f'stroke-opacity="{0.95 if (hot or checked) else 0.4}" stroke-width="1.5"/>')
    if checked:
        r = 3.6
        body += f'<path d="M{c},{c - r} L{c + r},{c} L{c},{c + r} L{c - r},{c} Z" fill="{CYAN}"/>'
    return body


def glyph_cross(color, a=1.0, S=16, r=3.8, w=1.5):
    c = S / 2
    return f'<path d="M{c - r},{c - r} L{c + r},{c + r} M{c + r},{c - r} L{c - r},{c + r}" fill="none" stroke="{color}" stroke-opacity="{a}" stroke-width="{w}"/>'


def glyph_plusminus(plus, color, S=16, r=4, w=1.5):
    c = S / 2
    d = f"M{c - r},{c} H{c + r}" + (f" M{c},{c - r} V{c + r}" if plus else "")
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}"/>'


def build_svg():
    # ---- buttons & combos (chamfered TL + BR) ----
    for name in ("button", "combo"):
        frame(name, "normal", 5, BTN, 1, LINE, 0.20, cham=("tl", "br"))
        frame(name, "focused", 5, BTN_HI, 1, CYAN, 0.70, cham=("tl", "br"))
        frame(name, "pressed", 5, CYAN, 0.30, CYAN, 0.95, cham=("tl", "br"))
        frame(name, "toggled", 5, CYAN, 0.16, CYAN, 0.80, cham=("tl", "br"))
        frame(name, "disabled", 5, BTN, 0.5, LINE, 0.08, cham=("tl", "br"))
    # ---- line edits: recessed, TL chamfer; focus = cyan underline ----
    frame("lineedit", "normal", 5, BASE, 1, LINE, 0.18, cham=("tl",))
    frame("lineedit", "focused", 5, BASE, 1, CYAN, 0.45, cham=("tl",), bottom_bar=(CYAN, 1, 2))
    frame("lineedit", "disabled", 5, BASE, 0.5, LINE, 0.08, cham=("tl",))
    # ---- generic frames, docks, group boxes ----
    frame("common", "normal", 3, None, 0, LINE, 0.14, cham=("tl", "br"), interior=False)
    frame("common", "focused", 3, None, 0, CYAN, 0.45, cham=("tl", "br"), interior=False)
    frame("dock", "normal", 1, BG, 1, LINE, 0.12)
    frame("dock", "focused", 1, BG, 1, CYAN, 0.35)
    frame("tabBarFrame", "normal", 1, None, 0, None, 0, interior=False)
    # ---- tabs ----
    for name in ("tab", "floating-tab"):
        frame(name, "normal", 4, None, 0, None, 0)
        frame(name, "focused", 4, "#ffffff", 0.04, LINE, 0.10, cham=("tl", "tr"))
        frame(name, "pressed", 4, CYAN, 0.12, CYAN, 0.5, cham=("tl", "tr"))
        frame(name, "toggled", 4, BTN, 1, LINE, 0.20, cham=("tl", "tr"), top_bar=(CYAN, 1, 2))
    frame("tabframe", "normal", 3, BG, 1, LINE, 0.14)
    for side in ("top", "bottom", "left", "right"):
        for j in ("leftjunct", "rightjunct"):
            elem(f"tabframe-normal-{side}-{j}", 3, 3, f'<rect width="3" height="3" fill="{BG}"/>')
    elem("tab-tear", 8, 16, f'<path d="M4,0 V16" stroke="{LINE}" stroke-opacity="0.3" stroke-dasharray="2,2"/>')
    # ---- headers (table columns) ----
    frame("header", "normal", 2, ALT, 1, LINE, 0.0, bottom_bar=(LINE, 0.18, 1))
    frame("header", "focused", 2, BTN_HI, 1, LINE, 0.0, bottom_bar=(CYAN, 0.6, 1))
    frame("header", "pressed", 2, CYAN, 0.16, LINE, 0.0, bottom_bar=(CYAN, 0.9, 1))
    frame("header", "toggled", 2, ALT, 1, LINE, 0.0, bottom_bar=(CYAN, 0.9, 2))
    elem("header-separator", 2, 16, f'<rect x="0.5" y="3" width="1" height="10" fill="{LINE}" fill-opacity="0.18"/>')
    # ---- item views: selection wash + left bar ----
    frame("itemview", "focused", 2, CYAN, 0.07, None, 0)
    frame("itemview", "pressed", 2, CYAN, 0.24, None, 0, left_bar=(CYAN, 1, 2))
    frame("itemview", "toggled", 2, CYAN, 0.17, None, 0, left_bar=(CYAN, 1, 2))
    frame("itemview", "normal", 2, None, 0, None, 0)
    # ---- menus ----
    frame("menu", "normal", 5, BG, 0.97, LINE, 0.22, cham=("tl", "br"))
    for s in ("focused", "pressed", "toggled"):
        frame("menuitem", s, 3, CYAN, 0.15, None, 0, left_bar=(CYAN, 1, 2))
        frame("menubaritem", s, 2, CYAN, 0.15, None, 0, bottom_bar=(CYAN, 1, 2))
    frame("menubar", "normal", 1, BG, 1, None, 0)
    for side in ("left", "right"):
        elem(f"menuitem-{side}-focused", 4, 10, f'<rect width="4" height="10" fill="{CYAN}" fill-opacity="0.15"/>')
    elem("menuitem-tearoff-focused", 10, 6, f'<path d="M0,3 H10" stroke="{CYAN}" stroke-dasharray="2,2"/>')
    # ---- tooltips ----
    frame("tooltip", "normal", 3, BG, 0.97, LINE, 0.22, top_bar=(CYAN, 0.8, 1))
    # ---- progress ----
    frame("progress", "normal", 2, BASE, 1, LINE, 0.16)
    frame("progress-pattern", "normal", 2, CYAN, 0.9, None, 0, top_bar=("#a5f3fc", 0.8, 1))
    frame("progress-pattern", "disabled", 2, FAINT, 0.6, None, 0)
    # ---- scrollbars: slim slab, brighter on hover ----
    frame("scrollbarslider", "normal", 3, LINE, 0.22, None, 0)
    frame("scrollbarslider", "focused", 3, CYAN, 0.55, None, 0)
    frame("scrollbarslider", "pressed", 3, CYAN, 0.85, None, 0)
    # ---- sliders: hairline groove, cyan fill, diamond handle ----
    frame("slider", "normal", 2, LINE, 0.16, None, 0)
    frame("slider", "toggled", 2, CYAN, 0.9, None, 0)
    for s in ("normal", "focused", "pressed", "disabled"):
        c, S = 9, 18
        fill, fa = {"normal": (BG, 1), "focused": (CYAN, 0.25), "pressed": (CYAN, 0.6), "disabled": (BG, 1)}[s]
        col = FAINT if s == "disabled" else CYAN
        body = (f'<path d="M{c},1 L{S - 1},{c} L{c},{S - 1} L1,{c} Z" fill="{fill}" fill-opacity="{fa}" stroke="{col}" stroke-width="1.6"/>'
                f'<path d="M{c},{c - 2.2} L{c + 2.2},{c} L{c},{c + 2.2} L{c - 2.2},{c} Z" fill="{col}"/>')
        elem(f"slidercursor-{s}", S, S, body)
    elem("slider-tick-normal", 2, 6, f'<rect width="1" height="6" fill="{LINE}" fill-opacity="0.35"/>')
    # ---- focus: bracket corners (filled L's) ----
    F, t = 6, 1.5
    for corner in ("topleft", "topright", "bottomleft", "bottomright"):
        mx, my = corner.endswith("right"), corner.startswith("bottom")
        x = F - t if mx else 0
        y = F - t if my else 0
        elem(f"focus-{corner}", F, F, f'<rect width="{F}" height="{F}" fill="none"/>'
             f'<rect x="{x}" y="0" width="{t}" height="{F}" fill="{CYAN}"/><rect x="0" y="{y}" width="{F}" height="{t}" fill="{CYAN}"/>')
    for side in ("top", "bottom"):
        elem(f"focus-{side}", 10, F, "")
    for side in ("left", "right"):
        elem(f"focus-{side}", F, 10, "")
    # ---- arrows ----
    for d in ("up", "down", "left", "right"):
        for s in STATES:
            elem(f"arrow-{d}-{s}", 16, 16, chevron(d, STATE_INK[s]))
            elem(f"flat-arrow-{d}-{s}", 16, 16, chevron(d, STATE_INK[s]))
    for s in STATES:
        elem(f"carrow-{s}", 16, 16, chevron("down", CYAN if s in ("focused", "pressed", "toggled") else SOFT))
    # ---- check boxes & radios (also in menus) ----
    for pre in ("", "menu-"):
        for s in ("normal", "focused", "pressed", "disabled"):
            elem(f"{pre}checkbox-{s}", 16, 16, check_box(s, False))
            elem(f"{pre}checkbox-checked-{s}", 16, 16, check_box(s, True))
            elem(f"{pre}checkbox-tristate-{s}", 16, 16, check_box(s, False, tri=True))
            elem(f"{pre}radio-{s}", 16, 16, diamond(s, False))
            elem(f"{pre}radio-checked-{s}", 16, 16, diamond(s, True))
    # ---- spin boxes ----
    for s in STATES:
        col = STATE_INK[s]
        elem(f"spin-up-{s}", 16, 16, chevron("up", col))
        elem(f"spin-down-{s}", 16, 16, chevron("down", col))
        elem(f"spin-plus-{s}", 16, 16, glyph_plusminus(True, col))
        elem(f"spin-minus-{s}", 16, 16, glyph_plusminus(False, col))
    for s in ("normal", "pressed"):
        for n in ("spin-separator", "spin-separator-top", "spin-separator-bottom"):
            elem(f"{n}-{s}", 2, 16, f'<rect x="0.5" y="3" width="1" height="10" fill="{LINE}" fill-opacity="0.2"/>')
    # ---- tab close, tree, mdi ----
    for s in STATES:
        elem(f"tab-close-{s}", 16, 16,
             (f'<rect x="1" y="1" width="14" height="14" fill="{ROSE}" fill-opacity="{0.18 if s == "focused" else 0.35}"/>' if s in ("focused", "pressed") else "")
             + glyph_cross(ROSE if s in ("focused", "pressed") else DIM, 0.4 if s == "disabled" else 1))
        elem(f"tree-plus-{s}", 16, 16, chevron("right", STATE_INK[s], w=1.4))
        elem(f"tree-minus-{s}", 16, 16, chevron("down", CYAN if s != "disabled" else FAINT, w=1.4))
        for m, g in (("close", glyph_cross(STATE_INK[s])), ("minimize", f'<path d="M4,8.5 H12" stroke="{STATE_INK[s]}" stroke-width="1.5"/>'),
                     ("maximize", f'<rect x="4" y="4" width="8" height="8" fill="none" stroke="{STATE_INK[s]}" stroke-width="1.4"/>'),
                     ("restore", f'<rect x="4" y="6" width="6" height="6" fill="none" stroke="{STATE_INK[s]}" stroke-width="1.3"/><path d="M6,4 H12 V10" fill="none" stroke="{STATE_INK[s]}" stroke-width="1.3"/>'),
                     ("shade", f'<path d="M4,6 H12" stroke="{STATE_INK[s]}" stroke-width="1.5"/>')):
            elem(f"mdi-{m}-{s}", 16, 16, g)
    elem("mdi-menu-normal", 16, 16, chevron("down", DIM))
    # ---- grips, handles, title bars ----
    dots = lambda n, col: "".join(f'<rect x="{7}" y="{3 + i * 4}" width="2" height="2" fill="{col}"/>' for i in range(n))
    for s in ("normal", "focused", "pressed"):
        col = CYAN if s != "normal" else FAINT
        elem(f"grip-{s}", 16, 16, dots(3, col))
        elem(f"splitter-grip-{s}", 16, 16, dots(3, col))
    for s in ("normal", "focused"):
        elem(f"resize-grip-{s}", 16, 16, f'<path d="M14,6 L6,14 M14,10 L10,14" stroke="{CYAN if s == "focused" else FAINT}" stroke-width="1.2"/>')
        elem(f"titlebar-{s}", 10, 10, f'<rect width="10" height="10" fill="{ALT}"/>')
    elem("toolbar-handle", 8, 16, dots(3, FAINT))
    elem("button-default-indicator", 8, 8, f'<path d="M8,0 V8 H0 Z" fill="{CYAN}" fill-opacity="0.8"/>')
    # ---- dial ----
    elem("dial", 40, 40, f'<circle cx="20" cy="20" r="18" fill="{BASE}" stroke="{LINE}" stroke-opacity="0.3" stroke-width="1.5"/>')
    elem("dial-handle", 8, 8, f'<path d="M4,0 L8,4 L4,8 L0,4 Z" fill="{CYAN}"/>')
    elem("dial-notches", 40, 40, "")
    # (no expand-* masks: frame.expansion is 0 everywhere; chamfers live in the corners)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="{cursor[1] + 60}">'
            + "".join(out) + "</svg>")


# ---- config -------------------------------------------------------------------------------
FRAMES = {   # section -> frame width (all sides), expansion off everywhere
    "PanelButtonCommand": 5, "Dock": 1, "GenericFrame": 3, "LineEdit": 5, "Tab": 4, "TabFrame": 3,
    "HeaderSection": 2, "Slider": 2, "Progressbar": 2, "ProgressbarContents": 2, "ItemView": 2,
    "ScrollbarSlider": 3, "MenuItem": 3, "MenuBarItem": 2, "Menu": 5, "TabBarFrame": 1, "ToolTip": 3,
    "Focus": 6,
}
TEXT = {     # section -> (normal, focus, press, toggle)
    "PanelButtonCommand": (INK, "#ffffff", "#ffffff", "#ffffff"),
    "Tab": (DIM, INK, "#ffffff", "#ffffff"),
    "MenuItem": (INK, "#ffffff", "#ffffff", "#ffffff"),
    "MenuBarItem": (SOFT, "#ffffff", "#ffffff", "#ffffff"),
    "HeaderSection": (DIM, INK, "#ffffff", "#ffffff"),
    "ItemView": (INK, "#ffffff", "#ffffff", "#ffffff"),
    "ToolTip": (INK, INK, INK, INK),
    "Menu": (INK, INK, INK, INK),
    "DockTitle": (DIM, INK, INK, INK),
    "GroupBox": (SOFT, INK, INK, INK),
    "TitleBar": (DIM, INK, INK, INK),
    "ComboBox": (INK, "#ffffff", INK, "#ffffff"),
}


def build_config():
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    cp.read_string(REF.read_text())
    g = cp["%General"]
    g["author"] = "MARTIN OS"
    g["comment"] = "The Command Deck's language inside every Qt and KDE app"
    g.update({"composite": "true", "menu_shadow_depth": "0", "tooltip_shadow_depth": "0",
              "translucent_windows": "false", "blurring": "false", "popup_blurring": "true",
              "animate_states": "true", "scroll_width": "8", "slider_width": "4",
              "slider_handle_width": "18", "slider_handle_length": "18", "check_size": "16",
              "progressbar_thickness": "4", "transient_scrollbar": "true", "transient_groove": "true",
              "layout_spacing": "6", "layout_margin": "9", "spin_button_width": "24",
              "tooltip_delay": "-1", "submenu_overlap": "0", "menu_separator_height": "7",
              "button_icon_size": "16", "toolbar_icon_size": "22", "small_icon_size": "16"})
    c = cp["GeneralColors"]
    c.update({"window.color": BG, "base.color": BASE, "alt.base.color": ALT, "button.color": BTN,
              "light.color": "#1e2946", "mid.light.color": "#161d33", "dark.color": "#03050b",
              "mid.color": "#0b0f1d", "highlight.color": CYAN, "inactive.highlight.color": "#1a8aa0",
              "text.color": INK, "window.text.color": INK, "button.text.color": INK,
              "disabled.text.color": FAINT, "tooltip.text.color": INK, "highlight.text.color": DARK,
              "link.color": CYAN, "link.visited.color": VIOLET, "progress.indicator.text.color": INK})
    for sec in cp.sections():
        s = cp[sec]
        if "frame.expansion" in s or sec in FRAMES:
            s["frame.expansion"] = "0"
        if sec in FRAMES:
            w = str(FRAMES[sec])
            for side in ("top", "bottom", "left", "right"):
                s[f"frame.{side}"] = w
        if sec in TEXT:
            n, f, p, t = TEXT[sec]
            s["text.normal.color"], s["text.focus.color"], s["text.press.color"], s["text.toggle.color"] = n, f, p, t
        for k in list(s.keys()):
            if k.startswith("text.") and k.endswith(".color") and s[k].startswith("#000"):
                s[k] = INK
    # sliders / scrollbars / item views get interiors from their frames
    cp["ScrollbarSlider"]["interior"] = "true"
    cp["ScrollbarSlider"]["interior.element"] = "scrollbarslider"
    cp["Slider"]["interior"] = "true"
    cp["Menu"]["interior"] = "true"
    cp["Focus"]["frame.patternsize"] = "0"
    buf = io.StringIO()
    cp.write(buf, space_around_delimiters=False)
    return buf.getvalue()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "MartinOS.svg").write_text(build_svg())
    (OUT / "MartinOS.kvconfig").write_text(build_config())
    print("kvantum:", OUT)


if __name__ == "__main__":
    main()
