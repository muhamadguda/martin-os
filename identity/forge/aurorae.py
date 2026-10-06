"""Window decoration (Aurorae) from tokens: title bar, frame, optional soft shadow, buttons.

Title bar is one piece with the window (same colour as the header), rounded or cut top
corners, and the theme's light: a glass specular line (Halo, Solace), a hairline (Monolith)
or a lit amber edge with cut-corner accents (Vanguard). Buttons per theme:
  orbs    quiet glass circles; hover fills (close: rose)          Halo
  glyph   bare square-cap glyphs; hover inverts to a white plate  Monolith
  dots    small warm dots that reveal their glyph on hover         Solace
  plates  bracketed plates in amber (close: red-orange)            Vanguard
"""
from .util import csv, mix, out_dir

TITLE = {"halo": 34, "monolith": 28, "solace": 38, "vanguard": 30, "atlas": 32, "tide": 38, "observatory": 36}
BTN = {"halo": 18, "monolith": 18, "solace": 16, "vanguard": 20, "atlas": 18, "tide": 16, "observatory": 18}


def build(t):
    c, m = t["c"], t["material"]
    tid = t["id"]
    dark = t["dark"]
    R = t["shape"]["window"]
    cham = t["shape"]["corner"] == "chamfer"
    SH = m["winShadow"]
    PL = PR = SH
    PT = max(0, SH - 10) if SH else 0
    PB = SH + 6 if SH else 0
    B = 1
    T = TITLE[tid]
    CW = max(R, 10) + PL + B + 4                 # corner slice width
    TH = PT + T
    BH = PB + B + 8
    EW = 40
    bg = c["bg"] if dark else c["surface"]
    bg_in = mix(bg, c["view"], 0.5) if dark else mix(bg, c["bg"], 0.6)
    shade_col = c["shadow"]
    shade_a = 0.42 if dark else 0.16
    line = c["line"]
    line_a = m["rim"] * (1.1 if dark else 1.4)
    spec_col, spec_a = "#ffffff", (m["spec"] * (0.45 if dark else 1.0))
    acc = c["accent"]

    def lin(gid, x1, y1, x2, y2, col, a):
        return (f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
                f'<stop offset="0" stop-color="{col}" stop-opacity="0"/>'
                f'<stop offset="0.6" stop-color="{col}" stop-opacity="{a * 0.45:.3f}"/>'
                f'<stop offset="1" stop-color="{col}" stop-opacity="{a:.3f}"/></linearGradient>')

    def rad(gid, cx, cy, r, a):
        return (f'<radialGradient id="{gid}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{r}">'
                f'<stop offset="0" stop-color="{shade_col}" stop-opacity="{a:.3f}"/>'
                f'<stop offset="0.45" stop-color="{shade_col}" stop-opacity="{a * 0.4:.3f}"/>'
                f'<stop offset="1" stop-color="{shade_col}" stop-opacity="0"/></radialGradient>')

    def frame_set(prefix, bgc, active):
        s, d = [], []
        ox = [0]
        p = prefix.replace("-", "")

        def g(name, w, h, body):
            s.append(f'<g id="{prefix}{name}" transform="translate({ox[0]},0)"><rect width="{w}" height="{h}" fill="none"/>{body}</g>')
            ox[0] += w + 10

        a_sh = shade_a if active else shade_a * 0.6
        la = line_a if active else line_a * 0.7
        top_light = ""
        # top-left corner body path (frame edge at x=PL, y=PT)
        if cham:
            body_tl = f'M{PL},{PT + R} L{PL + R},{PT} H{CW} V{TH} H{PL} Z'
        else:
            body_tl = f'M{PL},{TH} V{PT + R} A{R},{R} 0 0 1 {PL + R},{PT} H{CW} V{TH} Z' if R else f'M{PL},{PT} H{CW} V{TH} H{PL} Z'
        rim_tl = (f'M{PL + 0.5},{TH} V{PT + R} ' + (f'L{PL + R},{PT + 0.5}' if cham else (f'A{R - 0.5},{R - 0.5} 0 0 1 {PL + R},{PT + 0.5}' if R else '')) + f' H{CW}')
        if SH:
            d.append(rad(f"{p}stl", PL + R, PT + R, PL + R + 4, a_sh * 0.7))
            d.append(lin(f"{p}sl", 0, 0, PL, 0, shade_col, a_sh))
            d.append(lin(f"{p}st", 0, 0, 0, PT, shade_col, a_sh * 0.6))
        # the light along the top edge
        if tid == "vanguard":
            light_col, light_a = acc, (0.9 if active else 0.3)
        elif tid == "monolith":
            light_col, light_a = line, (0.22 if active else 0.12)
        else:
            light_col, light_a = spec_col, (spec_a if active else spec_a * 0.5)
        d.append(f'<linearGradient id="{p}hair" x1="0" y1="0" x2="1" y2="0">'
                 f'<stop offset="0" stop-color="{light_col}" stop-opacity="{light_a * (0.35 if tid == "vanguard" else 0.8):.3f}"/>'
                 f'<stop offset="0.5" stop-color="{light_col}" stop-opacity="{light_a:.3f}"/>'
                 f'<stop offset="1" stop-color="{light_col}" stop-opacity="{light_a * (0.35 if tid == "vanguard" else 0.8):.3f}"/></linearGradient>')
        if tid == "halo" and active:     # faint iris wash under the specular line
            d.append(f'<linearGradient id="{p}wash" gradientUnits="userSpaceOnUse" x1="0" y1="{PT}" x2="0" y2="{PT + T}">'
                     f'<stop offset="0" stop-color="{acc}" stop-opacity="0.06"/><stop offset="1" stop-color="{acc}" stop-opacity="0"/></linearGradient>')
            wash = True
        else:
            wash = False
        shadow_tl = f'<path d="M0,0 H{CW} V{PT} H{PL + R} L{PL},{PT + R} V{TH} H0 Z" fill="url(#{p}stl)"/>' if SH else ""
        corner_light = (f'<path d="{rim_tl}" fill="none" stroke="{light_col}" stroke-opacity="{light_a * 0.8:.3f}" stroke-width="1"/>'
                        if tid != "vanguard" else
                        f'<path d="M{PL + 0.75},{PT + R + 8} V{PT + R} L{PL + R},{PT + 0.75} H{PL + R + 6}" fill="none" '
                        f'stroke="{acc}" stroke-opacity="{0.95 if active else 0.35}" stroke-width="1.5"/>')
        body = (shadow_tl + f'<path d="{body_tl}" fill="{bgc}"/>' +
                (f'<path d="{body_tl}" fill="url(#{p}wash)"/>' if wash else "") + corner_light +
                f'<rect x="{PL}" y="{PT + R + 8}" width="1" height="{max(0, TH - PT - R - 8)}" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>')
        g("topleft", CW, TH, body)
        body = ((f'<rect width="{EW}" height="{PT}" fill="url(#{p}st)"/>' if SH else "") +
                f'<rect y="{PT}" width="{EW}" height="{T}" fill="{bgc}"/>' +
                (f'<rect y="{PT}" width="{EW}" height="{T}" fill="url(#{p}wash)"/>' if wash else "") +
                f'<rect y="{PT}" width="{EW}" height="{1.5 if tid == "vanguard" else 1}" fill="url(#{p}hair)"/>')
        g("top", EW, TH, body)
        # top-right: mirror of top-left
        mirror = f'transform="translate({CW},0) scale(-1,1)"'
        if SH:
            d.append(rad(f"{p}str", PL + R, PT + R, PL + R + 4, a_sh * 0.7))
        shadow_tr = f'<path d="M0,0 H{CW} V{PT} H{PL + R} L{PL},{PT + R} V{TH} H0 Z" fill="url(#{p}str)"/>' if SH else ""
        g("topright", CW, TH, f'<g {mirror}>{shadow_tr}<path d="{body_tl}" fill="{bgc}"/>' +
          (f'<path d="{body_tl}" fill="url(#{p}wash)"/>' if wash else "") + corner_light +
          f'<rect x="{PL}" y="{PT + R + 8}" width="1" height="{max(0, TH - PT - R - 8)}" fill="{line}" fill-opacity="{la * 0.6:.3f}"/></g>')
        # sides
        g("left", CW, EW, (f'<rect width="{PL}" height="{EW}" fill="url(#{p}sl)"/>' if SH else "") +
          f'<rect x="{PL}" width="1" height="{EW}" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>'
          f'<rect x="{PL + 1}" width="{CW - PL - 1}" height="{EW}" fill="{bgc}"/>')
        g("right", CW, EW, f'<g {mirror}>' + (f'<rect width="{PL}" height="{EW}" fill="url(#{p}sl)"/>' if SH else "") +
          f'<rect x="{PL}" width="1" height="{EW}" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>'
          f'<rect x="{PL + 1}" width="{CW - PL - 1}" height="{EW}" fill="{bgc}"/></g>')
        by = BH - PB
        if SH:
            d.append(lin(f"{p}sb", 0, BH, 0, by, shade_col, a_sh * 1.15))
            d.append(rad(f"{p}sbl", PL, by, max(PL, PB) + 4, a_sh * 1.0))
        g("bottom", EW, BH, f'<rect width="{EW}" height="{by - 1}" fill="{bgc}"/>'
          f'<rect y="{by - 1}" width="{EW}" height="1" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>' +
          (f'<rect y="{by}" width="{EW}" height="{PB}" fill="url(#{p}sb)"/>' if SH else ""))
        bl = ((f'<path d="M0,0 H{PL} V{by} H{CW} V{BH} H0 Z" fill="url(#{p}sbl)"/>' if SH else "") +
              f'<rect x="{PL}" width="1" height="{by}" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>'
              f'<rect x="{PL}" y="{by - 1}" width="{CW - PL}" height="1" fill="{line}" fill-opacity="{la * 0.6:.3f}"/>'
              f'<rect x="{PL + 1}" width="{CW - PL - 1}" height="{by - 1}" fill="{bgc}"/>')
        g("bottomleft", CW, BH, bl)
        g("bottomright", CW, BH, f'<g {mirror}>{bl}</g>')
        g("center", EW, EW, f'<rect width="{EW}" height="{EW}" fill="{bgc}"/>')
        return s, d

    def maximized(prefix, bgc):
        s, ox = [], [3000]

        def g(name, w, h, body):
            s.append(f'<g id="{prefix}{name}" transform="translate({ox[0]},0)"><rect width="{w}" height="{h}" fill="none"/>{body}</g>')
            ox[0] += w + 10
        for n in ("topleft", "topright", "left", "right", "bottomleft", "bottomright", "bottom"):
            g(n, 1, 1, f'<rect width="1" height="1" fill="{bgc}"/>')
        g("top", EW, T, f'<rect width="{EW}" height="{T}" fill="{bgc}"/>')
        g("center", EW, EW, f'<rect width="{EW}" height="{EW}" fill="{bgc}"/>')
        return s

    a_s, a_d = frame_set("decoration-", bg, True)
    i_s, i_d = frame_set("decoration-inactive-", bg_in, False)
    mx = maximized("decoration-maximized-", bg) + maximized("decoration-maximized-inactive-", bg_in)
    out = out_dir(t, "aurorae", t["kname"])
    (out / "decoration.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="3400" height="{TH + BH + 40}"><defs>'
                                        + "".join(a_d + i_d) + "</defs>" + "".join(a_s + i_s + mx) + "</svg>")

    S = BTN[tid]
    INK, DIM, FAINT, NEG = c["ink"], c["dim"], c["faint"], c["neg"]
    cap = "square" if tid in ("monolith", "vanguard") else "round"

    def glyph(kind, col, a=1.0, w=1.4, sc=1.0):
        cc = S / 2
        st = f'fill="none" stroke="{col}" stroke-opacity="{a}" stroke-width="{w}" stroke-linecap="{cap}" stroke-linejoin="{"round" if cap == "round" else "miter"}"'
        r = 3.6 * sc
        if kind == "close":
            return f'<path d="M{cc - r},{cc - r} L{cc + r},{cc + r} M{cc + r},{cc - r} L{cc - r},{cc + r}" {st}/>'
        if kind == "minimize":
            return f'<path d="M{cc - r - 0.6},{cc + 0.5} H{cc + r + 0.6}" {st}/>'
        if kind == "maximize":
            if tid == "vanguard":
                k = 2
                return f'<path d="M{cc - r + k},{cc - r} H{cc + r} V{cc + r} H{cc - r} V{cc - r + k} Z" {st}/>'
            if tid in ("halo", "solace"):    # two corner chevrons: "expand"
                q = r * 0.9
                return (f'<path d="M{cc - q},{cc - q + 3} V{cc - q} H{cc - q + 3} M{cc + q},{cc + q - 3} V{cc + q} H{cc + q - 3}" {st}/>')
            return f'<rect x="{cc - r}" y="{cc - r}" width="{2 * r}" height="{2 * r}" {st}/>'
        if kind == "restore":
            if tid in ("halo", "solace"):
                q = r * 0.9
                return (f'<path d="M{cc - 1},{cc - q} V{cc - 1} H{cc - q} M{cc + 1},{cc + q} V{cc + 1} H{cc + q}" {st}/>')
            rr = r * 0.9
            return (f'<rect x="{cc - rr - 1}" y="{cc - rr + 2}" width="{2 * rr}" height="{2 * rr - 1}" {st}/>'
                    f'<path d="M{cc - rr + 1.5},{cc - rr - 0.5} H{cc + rr + 1.5} V{cc + rr - 1.5}" {st}/>')
        raise ValueError(kind)

    def plate(kind, state, active=True):
        hot = NEG if kind == "close" else (acc if tid != "monolith" else INK)
        cc = S / 2
        if tid == "halo":
            base = f'<circle cx="{cc}" cy="{cc}" r="{cc - 1}" fill="{INK}" fill-opacity="{0.08 if active else 0.04}"/>'
            if state == "normal":
                return base + glyph(kind, INK if active else FAINT, 0.75 if active else 0.6, sc=0.85)
            fa = 0.9 if kind == "close" else (0.28 if state == "hover" else 0.45)
            ink = "#ffffff" if kind == "close" else INK
            return f'<circle cx="{cc}" cy="{cc}" r="{cc - 1}" fill="{hot}" fill-opacity="{fa}"/>' + glyph(kind, ink, 1, sc=0.85)
        if tid == "solace":
            dotc = {"close": c["accent"], "maximize": c["accent2"], "minimize": mix(c["dim"], c["bg"], 0.35),
                    "restore": c["accent2"]}[kind]
            if state == "normal":
                col = dotc if active else mix(c["faint"], c["bg"], 0.2)
                return f'<circle cx="{cc}" cy="{cc}" r="{cc - 2.5}" fill="{col}"/>'
            return (f'<circle cx="{cc}" cy="{cc}" r="{cc - 1}" fill="{dotc}"/>' +
                    glyph(kind, "#ffffff", 1, w=1.5, sc=0.72))
        if tid == "monolith":
            if state == "normal":
                return glyph(kind, INK if active else FAINT, 0.9 if active else 0.6, w=1.5)
            fill = NEG if kind == "close" else INK
            return f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{fill}"/>' + glyph(kind, "#000000" if kind != "close" else "#ffffff", 1, w=1.5)
        # vanguard: bracketed plates
        L, th, e = 5, 1.3, 1
        br = (f'<path d="M{e},{e + L} V{e} H{e + L} M{S - e - L},{e} H{S - e} V{e + L} M{S - e},{S - e - L} V{S - e} '
              f'H{S - e - L} M{e + L},{S - e} H{e} V{S - e - L}" fill="none" stroke="{hot}" stroke-width="{th}"/>')
        if state == "normal":
            return glyph(kind, DIM if active else FAINT)
        return (f'<rect x="1" y="1" width="{S - 2}" height="{S - 2}" fill="{hot}" fill-opacity="{0.16 if state == "hover" else 0.34}"/>'
                + br + glyph(kind, INK))

    for kind in ("close", "minimize", "maximize", "restore"):
        parts, ox = [], 0
        for name, state, active in [("active-center", "normal", True), ("hover-center", "hover", True),
                                    ("pressed-center", "pressed", True), ("inactive-center", "normal", False),
                                    ("deactivated-center", "normal", False), ("deactivated-inactive-center", "normal", False),
                                    ("hover-inactive-center", "hover", False), ("pressed-inactive-center", "pressed", False)]:
            parts.append(f'<g id="{name}" transform="translate({ox},0)"><rect width="{S}" height="{S}" fill="none"/>{plate(kind, state, active)}</g>')
            ox += S + 6
        (out / f"{kind}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{ox}" height="{S}">' + "".join(parts) + "</svg>")

    align = t["deco"]["title"]
    left, right = ("M", "IAX") if tid != "solace" else ("XIA", "M")   # Solace: dots on the left, like a letter's margin
    if tid == "halo":
        left, right = ("M", "IAX")
    (out / f"{t['kname']}rc").write_text(f"""[General]
ActiveTextColor={csv(c['ink'])}
InactiveTextColor={csv(c['dim'])}
UseTextShadow=false
TitleAlignment={"Center" if align == "center" else "Left"}
TitleVerticalAlignment=Center
Animation={t['motion']['fast']}
LeftButtons={left}
RightButtons={right}
Shadow={"true" if SH else "false"}
DecorationPosition=0

[Layout]
PaddingLeft={PL}
PaddingRight={PR}
PaddingTop={PT}
PaddingBottom={PB}
BorderLeft={B}
BorderRight={B}
BorderBottom={B}
TitleEdgeTop={(T - 20) // 2}
TitleEdgeBottom={(T - 20) - (T - 20) // 2}
TitleEdgeLeft={14 if tid != "solace" else 16}
TitleEdgeRight={14 if tid != "solace" else 16}
TitleEdgeTopMaximized={(T - 20) // 2}
TitleEdgeBottomMaximized={(T - 20) - (T - 20) // 2}
TitleEdgeLeftMaximized=10
TitleEdgeRightMaximized=10
TitleBorderLeft=10
TitleBorderRight=10
TitleHeight=20
ButtonWidth={S}
ButtonHeight={S}
ButtonSpacing={6 if tid in ("halo", "solace") else 4}
ButtonMarginTop={(20 - S) // 2}
ExplicitButtonSpacer=8
""")
    (out / "metadata.desktop").write_text(f"""[Desktop Entry]
Name=MARTIN OS · {t['name']}
Comment={t['tagline']}
X-KDE-PluginInfo-Author=MARTIN OS
X-KDE-PluginInfo-Name={t['kname']}
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-License=MIT
X-KDE-PluginInfo-EnabledByDefault=true
""")
    return out
