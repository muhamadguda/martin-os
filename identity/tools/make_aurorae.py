#!/usr/bin/env python3
"""MARTIN OS window decoration (Aurorae): the deck's language on every window.

  titlebar  one piece with the window (same navy), chamfered top corners with cyan
            accent strokes, a hairline along the top that brightens toward the title
  buttons   quiet glyphs; hover blooms a bracketed plate (cyan, close in rose)
  shadow    none by default (SHADOW = False); if on: soft, heavier below, drawn in the
            padding (QtSvg has no blur)

Writes aurorae/MartinOS/. Nine-slice notes: the corner/edge slices are wider than the
visible 1 px border (the extra is hidden under the client), which leaves room in the
top corners for the chamfer.
"""

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "aurorae" / "MartinOS"

BG = "#0a0d18"          # Colors:Window BackgroundNormal / WM activeBackground
BG_IN = "#070912"
CYAN = "#22d3ee"
ROSE = "#fb7185"
INK = "#e6ecff"
DIM = "#8a95b0"
FAINT = "#4f5870"
LINE = "rgb(140,200,255)"

SHADOW = False                      # the user asked for no halo behind windows
PL, PR, PT, PB = (16, 16, 12, 22) if SHADOW else (0, 0, 0, 0)     # shadow padding
B = 1                               # visible side/bottom border
TITLE = 32                          # title band (edge top + title + edge bottom)
CH = 10                             # chamfer
LW = RW = PL + B + 14               # slice widths (extra hidden under the client)
TH = PT + TITLE                     # top slice height
BH = PB + B + 8                     # bottom slice height
EW = 40                             # length of the stretched edge slices


def shadow_stops(gid, maxa, x1, y1, x2, y2):
    return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="#000" stop-opacity="0"/>'
            f'<stop offset="0.6" stop-color="#000" stop-opacity="{maxa * 0.45:.3f}"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="{maxa:.3f}"/></linearGradient>')


def radial(gid, cx, cy, r, maxa):
    return (f'<radialGradient id="{gid}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{r}">'
            f'<stop offset="0" stop-color="#000" stop-opacity="{maxa:.3f}"/>'
            f'<stop offset="0.4" stop-color="#000" stop-opacity="{maxa * 0.45:.3f}"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>')


def frame_set(prefix, bg, accent, accent_a, line_a, glow_a, shade):
    """Nine slices laid out side by side (ids are what matters, not positions)."""
    s, d = [], []
    ox = 0

    def g(name, w, h, body):
        nonlocal ox
        s.append(f'<g id="{prefix}{name}" transform="translate({ox},0)">'
                 f'<rect width="{w}" height="{h}" fill="none"/>{body}</g>')
        ox += w + 10

    p = prefix.replace("-", "")
    # The glow and hairline must continue through the corner slices (no seams).
    d.append(f'<linearGradient id="{p}glowu" gradientUnits="userSpaceOnUse" x1="0" y1="{PT}" x2="0" y2="{PT + TITLE * 0.6:.1f}">'
             f'<stop offset="0" stop-color="{accent}" stop-opacity="{glow_a:.3f}"/>'
             f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></linearGradient>')
    hair_end = accent_a * 0.35
    # ---- top-left: shadow, chamfered body, accent stroke
    d.append(radial(f"{p}stl", PL + CH / 2, PT + CH / 2, PL + CH, shade * 0.8))
    d.append(shadow_stops(f"{p}sl", shade, 0, 0, PL, 0))
    body = (f'<path d="M0,0 H{LW} V{PT} H{PL + CH} L{PL},{PT + CH} V{TH} H0 Z" fill="url(#{p}stl)"/>'
            f'<path d="M{PL},{PT + CH} L{PL + CH},{PT} H{LW} V{TH} H{PL} Z" fill="{bg}"/>'
            f'<path d="M{PL},{PT + CH} L{PL + CH},{PT} H{LW} V{TH} H{PL} Z" fill="url(#{p}glowu)"/>'
            f'<rect x="{PL + CH}" y="{PT}" width="{LW - PL - CH}" height="1.5" fill="{accent}" fill-opacity="{hair_end:.3f}"/>'
            f'<path d="M{PL + 0.75},{PT + CH + 9} V{PT + CH} L{PL + CH},{PT + 0.75} H{PL + CH + 6}" fill="none" '
            f'stroke="{accent}" stroke-opacity="{accent_a}" stroke-width="1.5"/>'
            f'<rect x="{PL}" y="{PT + CH + 9}" width="1" height="{TH - PT - CH - 9}" fill="{LINE}" fill-opacity="{line_a}"/>')
    g("topleft", LW, TH, body)
    # ---- top: shadow above, body, the hairline brightening toward the middle
    d.append(shadow_stops(f"{p}st", shade * 0.8, 0, 0, 0, PT))
    d.append(f'<linearGradient id="{p}hair" x1="0" y1="0" x2="1" y2="0">'
             f'<stop offset="0" stop-color="{accent}" stop-opacity="{accent_a * 0.35:.3f}"/>'
             f'<stop offset="0.5" stop-color="{accent}" stop-opacity="{accent_a * 0.95:.3f}"/>'
             f'<stop offset="1" stop-color="{accent}" stop-opacity="{accent_a * 0.35:.3f}"/></linearGradient>')
    d.append(f'<linearGradient id="{p}glow" x1="0" y1="0" x2="0" y2="1">'
             f'<stop offset="0" stop-color="{accent}" stop-opacity="{glow_a:.3f}"/>'
             f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></linearGradient>')
    body = (f'<rect width="{EW}" height="{PT}" fill="url(#{p}st)"/>'
            f'<rect y="{PT}" width="{EW}" height="{TITLE}" fill="{bg}"/>'
            f'<rect y="{PT}" width="{EW}" height="{TITLE * 0.6:.1f}" fill="url(#{p}glowu)"/>'
            f'<rect y="{PT}" width="{EW}" height="1.5" fill="url(#{p}hair)"/>')
    g("top", EW, TH, body)
    # ---- top-right: mirror of top-left
    d.append(radial(f"{p}str", RW - PR - CH / 2, PT + CH / 2, PR + CH, shade * 0.8))
    x0 = RW - PR   # frame edge
    body = (f'<path d="M0,0 H{RW} V{TH} H{x0} V{PT + CH} L{x0 - CH},{PT} H0 Z" fill="url(#{p}str)"/>'
            f'<path d="M{x0},{PT + CH} L{x0 - CH},{PT} H0 V{TH} H{x0} Z" fill="{bg}"/>'
            f'<path d="M{x0},{PT + CH} L{x0 - CH},{PT} H0 V{TH} H{x0} Z" fill="url(#{p}glowu)"/>'
            f'<rect x="0" y="{PT}" width="{x0 - CH}" height="1.5" fill="{accent}" fill-opacity="{hair_end:.3f}"/>'
            f'<path d="M{x0 - 0.75},{PT + CH + 9} V{PT + CH} L{x0 - CH},{PT + 0.75} H{x0 - CH - 6}" fill="none" '
            f'stroke="{accent}" stroke-opacity="{accent_a}" stroke-width="1.5"/>'
            f'<rect x="{x0 - 1}" y="{PT + CH + 9}" width="1" height="{TH - PT - CH - 9}" fill="{LINE}" fill-opacity="{line_a}"/>')
    g("topright", RW, TH, body)
    # ---- left / right edges
    body = (f'<rect width="{PL}" height="{EW}" fill="url(#{p}sl)"/>'
            f'<rect x="{PL}" width="1" height="{EW}" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect x="{PL + 1}" width="{LW - PL - 1}" height="{EW}" fill="{bg}"/>')
    g("left", LW, EW, body)
    d.append(shadow_stops(f"{p}sr", shade, RW, 0, RW - PR, 0))
    body = (f'<rect x="{RW - PR}" width="{PR}" height="{EW}" fill="url(#{p}sr)"/>'
            f'<rect x="{RW - PR - 1}" width="1" height="{EW}" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect width="{RW - PR - 1}" height="{EW}" fill="{bg}"/>')
    g("right", RW, EW, body)
    # ---- bottom: heavier shadow
    by = BH - PB     # frame bottom edge
    d.append(shadow_stops(f"{p}sb", shade * 1.25, 0, BH, 0, by))
    body = (f'<rect width="{EW}" height="{by - 1}" fill="{bg}"/>'
            f'<rect y="{by - 1}" width="{EW}" height="1" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect y="{by}" width="{EW}" height="{PB}" fill="url(#{p}sb)"/>')
    g("bottom", EW, BH, body)
    d.append(radial(f"{p}sbl", PL, by, max(PL, PB) + 4, shade * 1.1))
    body = (f'<path d="M0,0 H{PL} V{by} H{LW} V{BH} H0 Z" fill="url(#{p}sbl)"/>'
            f'<rect x="{PL}" width="1" height="{by}" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect x="{PL}" y="{by - 1}" width="{LW - PL}" height="1" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect x="{PL + 1}" width="{LW - PL - 1}" height="{by - 1}" fill="{bg}"/>')
    g("bottomleft", LW, BH, body)
    d.append(radial(f"{p}sbr", RW - PR, by, max(PR, PB) + 4, shade * 1.1))
    body = (f'<path d="M{RW - PR},0 H{RW} V{BH} H0 V{by} H{RW - PR} Z" fill="url(#{p}sbr)"/>'
            f'<rect x="{RW - PR - 1}" width="1" height="{by}" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect y="{by - 1}" width="{RW - PR}" height="1" fill="{LINE}" fill-opacity="{line_a}"/>'
            f'<rect width="{RW - PR - 1}" height="{by - 1}" fill="{bg}"/>')
    g("bottomright", RW, BH, body)
    g("center", EW, EW, f'<rect width="{EW}" height="{EW}" fill="{bg}"/>')
    return s, d


def maximized_set(prefix, bg, accent, accent_a):
    """Maximized: no shadow, no chamfer; just the band and a faint hairline."""
    s = []
    ox = 2000

    def g(name, w, h, body):
        nonlocal ox
        s.append(f'<g id="{prefix}{name}" transform="translate({ox},0)"><rect width="{w}" height="{h}" fill="none"/>{body}</g>')
        ox += w + 10
    for n in ("topleft", "topright", "left", "right", "bottomleft", "bottomright", "bottom"):
        g(n, 1, 1, f'<rect width="1" height="1" fill="{bg}"/>')
    g("top", EW, TITLE, f'<rect width="{EW}" height="{TITLE}" fill="{bg}"/>')
    g("center", EW, EW, f'<rect width="{EW}" height="{EW}" fill="{bg}"/>')
    return s


def decoration_svg():
    a_s, a_d = frame_set("decoration-", BG, CYAN, 0.9, 0.16, 0.07, 0.42)
    i_s, i_d = frame_set("decoration-inactive-", BG_IN, "#7f8aa6", 0.35, 0.10, 0.0, 0.26)
    m = maximized_set("decoration-maximized-", BG, CYAN, 0.6) + maximized_set("decoration-maximized-inactive-", BG_IN, "#7f8aa6", 0.3)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="2600" height="100"><defs>'
            + "".join(a_d + i_d) + "</defs>" + "".join(a_s + i_s + m) + "</svg>")


# ---- buttons --------------------------------------------------------------------------
S = 20


def brackets(color, a):
    L, t, e = 5, 1.3, 1
    p = (f"M{e},{e + L} V{e} H{e + L} M{S - e - L},{e} H{S - e} V{e + L} "
         f"M{S - e},{S - e - L} V{S - e} H{S - e - L} M{e + L},{S - e} H{e} V{S - e - L}")
    return f'<path d="{p}" fill="none" stroke="{color}" stroke-opacity="{a}" stroke-width="{t}"/>'


def glyph(kind, color, a=1.0, w=1.4):
    c = S / 2
    st = f'fill="none" stroke="{color}" stroke-opacity="{a}" stroke-width="{w}" stroke-linecap="square"'
    if kind == "close":
        r = 4
        return f'<path d="M{c - r},{c - r} L{c + r},{c + r} M{c + r},{c - r} L{c - r},{c + r}" {st}/>'
    if kind == "minimize":
        return f'<path d="M{c - 4.5},{c + 0.5} H{c + 4.5}" {st}/>'
    if kind == "maximize":   # a chamfered square
        r, k = 4.5, 2
        return f'<path d="M{c - r + k},{c - r} H{c + r} V{c + r} H{c - r} V{c - r + k} Z" {st}/>'
    if kind == "restore":
        r = 3.5
        return (f'<path d="M{c - r - 1},{c - r + 2} H{c + r - 1} V{c + r + 1} H{c - r - 1} Z" {st}/>'
                f'<path d="M{c - r + 1.5},{c - r - 0.5} H{c + r + 1.5} V{c + r - 1.5}" {st}/>')
    raise ValueError(kind)


def button_svg(kind):
    hot = ROSE if kind == "close" else CYAN
    parts = []
    ox = 0

    def g(name, body):
        nonlocal ox
        parts.append(f'<g id="{name}" transform="translate({ox},0)"><rect width="{S}" height="{S}" fill="none"/>{body}</g>')
        ox += S + 6
    g("active-center", glyph(kind, DIM))
    g("hover-center", f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{hot}" fill-opacity="0.14"/>'
                      + brackets(hot, 0.95) + glyph(kind, INK))
    g("pressed-center", f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{hot}" fill-opacity="0.32"/>'
                        + brackets(hot, 1) + glyph(kind, "#ffffff"))
    g("inactive-center", glyph(kind, FAINT))
    g("deactivated-center", glyph(kind, FAINT, 0.4))
    g("deactivated-inactive-center", glyph(kind, FAINT, 0.3))
    g("hover-inactive-center", f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{hot}" fill-opacity="0.10"/>'
                               + brackets(hot, 0.7) + glyph(kind, INK))
    g("pressed-inactive-center", f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{hot}" fill-opacity="0.28"/>'
                                 + brackets(hot, 1) + glyph(kind, "#ffffff"))
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{ox}" height="{S}">' + "".join(parts) + "</svg>"


RC = f"""[General]
ActiveTextColor=230,236,255
InactiveTextColor=108,116,138
UseTextShadow=false
TitleAlignment=Center
TitleVerticalAlignment=Center
Animation=140
LeftButtons=M
RightButtons=IAX
Shadow={"true" if SHADOW else "false"}
DecorationPosition=0

[Layout]
PaddingLeft={PL}
PaddingRight={PR}
PaddingTop={PT}
PaddingBottom={PB}
BorderLeft={B}
BorderRight={B}
BorderBottom={B}
TitleEdgeTop=6
TitleEdgeBottom=6
TitleEdgeLeft=18
TitleEdgeRight=18
TitleEdgeTopMaximized=6
TitleEdgeBottomMaximized=6
TitleEdgeLeftMaximized=10
TitleEdgeRightMaximized=10
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight=20
ButtonWidth={S}
ButtonHeight={S}
ButtonSpacing=4
ButtonMarginTop=0
ExplicitButtonSpacer=8
"""

META = """[Desktop Entry]
Name=MARTIN OS
Comment=The Command Deck's language on every window
X-KDE-PluginInfo-Author=MARTIN OS
X-KDE-PluginInfo-Name=MartinOS
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-License=MIT
X-KDE-PluginInfo-EnabledByDefault=true
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "decoration.svg").write_text(decoration_svg())
    for k in ("close", "minimize", "maximize", "restore"):
        (OUT / f"{k}.svg").write_text(button_svg(k))
    (OUT / "MartinOSrc").write_text(RC)
    (OUT / "metadata.desktop").write_text(META)
    print("aurorae:", OUT)


if __name__ == "__main__":
    main()
