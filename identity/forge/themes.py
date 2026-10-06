"""MARTIN OS themes: one token set per theme drives every surface.

Each theme is a whole experience, not a palette swap: its own shape language, material,
type, motion, sound, wallpaper and shell layout (how you reach apps, MARTIN and status).

Design notes, from the research pass (docs/THEMES.md has the long version):
  * one accent, used for live state and focus only (Von Restorff: the rare thing is seen)
  * 4.5:1 body text everywhere; dim text never below 3:1
  * edges and corners are infinite targets (Fitts): shells hug an edge or float centred
  * motion is feedback first (<= 200 ms for direct manipulation), personality second
  * the agent is ambient (calm technology): MARTIN lives in the periphery and moves to
    the centre only when he speaks, works or needs you

Colour keys
  bg        window background          surface   raised (cards, header bars)
  surface2  hover / alternate rows     view      text areas, lists
  button    button face                ink       primary text
  soft      secondary text             dim       tertiary (labels)   faint  disabled
  accent    the one live colour        accent2   its partner (thinking, gradients)
  onAccent  text on accent             select    selection fill (with selectInk text)
  pos/neu/neg  semantic                line      hairline colour (used with alpha)
"""

THEMES = {}


def theme(t):
    THEMES[t["id"]] = t
    return t


# ---------------------------------------------------------------------------------------
# HALO: liquid-glass luxury. Light lives in the material: frosted iris glass, squircles,
# a floating dock that magnifies under the pointer (springs, not curves).
# ---------------------------------------------------------------------------------------
theme({
    "id": "halo", "name": "Halo", "kname": "MartinOS-Halo",
    "tagline": "Liquid glass. Light lives in the material.",
    "dark": True,
    "c": {
        "bg": "#10121d", "surface": "#161a29", "surface2": "#1e2335", "view": "#0c0e17",
        "button": "#1d2134", "ink": "#eef0fb", "soft": "#c4c9de", "dim": "#8e95b0",
        "faint": "#5b617a", "accent": "#9aaaff", "accent2": "#d3a8ff", "onAccent": "#0b0e20",
        "select": "#4c5de3", "selectInk": "#ffffff", "pos": "#5fe0a6", "neu": "#ffc56b",
        "neg": "#ff7d8c", "link": "#a6b4ff", "visited": "#cfaaff", "line": "#c8d2ff",
        "shadow": "#03040c",
    },
    "shape": {"corner": "round", "window": 14, "dialog": 18, "button": 9, "field": 9,
              "item": 8, "tooltip": 10, "panel": 24, "check": 6},
    "material": {"alpha": 0.80, "panelAlpha": 0.92, "rim": 0.12, "spec": 0.20, "topAccent": 0.0,
                 "brackets": False, "shadow": 30, "winShadow": 22, "blur": 9, "menuOpacity": 74,
                 "noise": 2},
    "type": {"ui": "Geist", "display": "Geist", "mono": "Geist Mono", "size": 10,
             "displayWeight": 600, "labelCase": "none", "labelSpacing": 0.2, "termSize": 11},
    "motion": {"factor": 0.85, "wobbly": False, "magiclamp": True, "materialize": False,
               "spring": {"stiffness": 4.0, "damping": 0.55}, "fast": 140, "base": 220, "slow": 380},
    "shell": {"layout": "dock", "location": "bottom", "thickness": 68, "floating": True, "icon": 44},
    "sound": "glass",
    "wallpaper": "silk",
    "deco": {"buttons": "orbs", "title": "center"},
})

# ---------------------------------------------------------------------------------------
# MONOLITH: industrial mono (after Nothing / Teenage Engineering / Swiss type). OLED black,
# white ink, dot-matrix numerals, uppercase mono labels, ONE signal red for live state.
# The shell is a vertical rail: on a 16:9 laptop height is the scarce axis.
# ---------------------------------------------------------------------------------------
theme({
    "id": "monolith", "name": "Monolith", "kname": "MartinOS-Monolith",
    "tagline": "Black, white, one red signal. Nothing else.",
    "dark": True,
    "c": {
        "bg": "#000000", "surface": "#0c0c0c", "surface2": "#171717", "view": "#000000",
        "button": "#111111", "ink": "#f2f2f2", "soft": "#c2c2c2", "dim": "#8c8c8c",
        "faint": "#4e4e4e", "accent": "#ff3b30", "accent2": "#f2f2f2", "onAccent": "#000000",
        "select": "#f2f2f2", "selectInk": "#000000", "pos": "#a6e3a1", "neu": "#ffd166",
        "neg": "#ff3b30", "link": "#f2f2f2", "visited": "#bdbdbd", "line": "#ffffff",
        "shadow": "#000000",
    },
    "shape": {"corner": "round", "window": 0, "dialog": 2, "button": 0, "field": 0,
              "item": 0, "tooltip": 0, "panel": 0, "check": 0},
    "material": {"alpha": 0.97, "panelAlpha": 1.0, "rim": 0.20, "spec": 0.0, "topAccent": 0.0,
                 "brackets": False, "shadow": 0, "winShadow": 0, "blur": 0, "menuOpacity": 100,
                 "noise": 0, "dots": True},
    "type": {"ui": "Space Grotesk", "display": "Doto", "mono": "Space Mono", "size": 10,
             "displayWeight": 800, "labelCase": "upper", "labelSpacing": 1.6, "termSize": 10},
    "motion": {"factor": 0.5, "wobbly": False, "magiclamp": False, "materialize": False,
               "spring": {"stiffness": 9, "damping": 1.0}, "fast": 90, "base": 140, "slow": 220},
    "shell": {"layout": "rail", "location": "left", "thickness": 60, "floating": False, "icon": 30},
    "sound": "click",
    "wallpaper": "halftone",
    "deco": {"buttons": "glyph", "title": "left"},
})

# ---------------------------------------------------------------------------------------
# SOLACE: the warm OS (after "Her"). Cream paper, coral light, a serif voice. The desktop is
# quiet; MARTIN speaks in sentences on a soft pill. Light theme, generous space.
# ---------------------------------------------------------------------------------------
theme({
    "id": "solace", "name": "Solace", "kname": "MartinOS-Solace",
    "tagline": "Warm paper, coral light. Calm by default.",
    "dark": False,
    "c": {
        "bg": "#f4eee6", "surface": "#fbf7f1", "surface2": "#ebe2d6", "view": "#fffcf8",
        "button": "#fffaf4", "ink": "#2a211d", "soft": "#4f433c", "dim": "#76675d",
        "faint": "#b2a499", "accent": "#a9462f", "accent2": "#f0a35e", "onAccent": "#ffffff",
        "select": "#c6502f", "selectInk": "#ffffff", "pos": "#3f8a5c", "neu": "#b57a12",
        "neg": "#c2402f", "link": "#b4452a", "visited": "#87559c", "line": "#3a2a20",
        "shadow": "#5a3a24",
    },
    "shape": {"corner": "round", "window": 16, "dialog": 22, "button": 12, "field": 12,
              "item": 10, "tooltip": 12, "panel": 30, "check": 6},
    "material": {"alpha": 0.94, "panelAlpha": 0.86, "rim": 0.09, "spec": 0.55, "topAccent": 0.0,
                 "brackets": False, "shadow": 30, "winShadow": 26, "blur": 7, "menuOpacity": 92,
                 "noise": 1, "shadowAlpha": 0.20},
    "type": {"ui": "Instrument Sans", "display": "Fraunces", "mono": "IBM Plex Mono", "size": 10,
             "displayWeight": 400, "labelCase": "none", "labelSpacing": 0.3, "termSize": 11},
    "motion": {"factor": 1.0, "wobbly": True, "magiclamp": True, "materialize": False,
               "spring": {"stiffness": 3.0, "damping": 0.6}, "fast": 180, "base": 300, "slow": 520},
    "shell": {"layout": "pill", "location": "bottom", "thickness": 62, "floating": True, "icon": 34},
    "sound": "wood",
    "wallpaper": "dawn",
    "deco": {"buttons": "dots", "title": "center"},
})

# ---------------------------------------------------------------------------------------
# VANGUARD: retro-futurist cockpit (after Alien's MU/TH/UR, 2049's Wallace amber, flight
# decks). Amber phosphor on warm graphite, cut corners, tasks as named channels, telemetry.
# ---------------------------------------------------------------------------------------
theme({
    "id": "vanguard", "name": "Vanguard", "kname": "MartinOS-Vanguard",
    "tagline": "Amber phosphor cockpit. Every channel named.",
    "dark": True,
    "c": {
        "bg": "#100e0b", "surface": "#18150f", "surface2": "#221d15", "view": "#0b0a07",
        "button": "#1c1812", "ink": "#f3e7d3", "soft": "#cdbfa6", "dim": "#9a8c74",
        "faint": "#5c5242", "accent": "#ffb000", "accent2": "#ff6a2b", "onAccent": "#140d00",
        "select": "#ffb000", "selectInk": "#140d00", "pos": "#9bd46a", "neu": "#ffb000",
        "neg": "#ff4d2e", "link": "#ffc94d", "visited": "#ff9a5c", "line": "#ffcf80",
        "shadow": "#000000",
    },
    "shape": {"corner": "chamfer", "window": 9, "dialog": 10, "button": 5, "field": 5,
              "item": 2, "tooltip": 4, "panel": 0, "check": 0},
    "material": {"alpha": 0.95, "panelAlpha": 0.94, "rim": 0.16, "spec": 0.0, "topAccent": 0.55,
                 "brackets": True, "shadow": 24, "winShadow": 0, "blur": 5, "menuOpacity": 92,
                 "noise": 3, "scan": True},
    "type": {"ui": "Inter Variable", "display": "Share Tech Mono", "mono": "IBM Plex Mono",
             "size": 10, "displayWeight": 400, "labelCase": "upper", "labelSpacing": 2.0, "termSize": 11},
    "motion": {"factor": 0.6, "wobbly": False, "magiclamp": False, "materialize": True,
               "spring": {"stiffness": 6, "damping": 0.8}, "fast": 110, "base": 180, "slow": 300},
    "shell": {"layout": "cockpit", "location": "bottom", "thickness": 50, "floating": False, "icon": 18},
    "sound": "relay",
    "wallpaper": "terrain",
    "deco": {"buttons": "plates", "title": "left"},
})


from copy import deepcopy

atlas = deepcopy(THEMES["halo"])
atlas.update(id="atlas", name="Atlas", kname="MartinOS-Atlas", tagline="Your work has a geography.", wallpaper="atlas", sound="glass")
atlas["c"].update(bg="#0b1d24", surface="#102830", surface2="#19363e", view="#07161c", button="#102830",
                  ink="#ecf5ef", soft="#c0d7d0", dim="#90b7ac", faint="#557e73", accent="#66e3c4", accent2="#eac184",
                  onAccent="#092820", select="#66e3c4", selectInk="#092820", line="#a5d7c8", shadow="#031015")
atlas["type"].update(ui="Space Grotesk", display="Space Grotesk", mono="IBM Plex Mono", displayWeight=500)
atlas["shell"].update(layout="map", thickness=58, icon=36)
atlas["shape"].update(window=12, panel=16, dialog=16)
atlas["motion"].update(fast=140, base=280, slow=480)
theme(atlas)

tide = deepcopy(THEMES["solace"])
tide.update(id="tide", name="Tide", kname="MartinOS-Tide", tagline="One intention. Room to breathe.", wallpaper="tide", sound="wood")
tide["c"].update(bg="#e9f1ed", surface="#f6faf7", surface2="#dce8e0", view="#f9fcfa", button="#f6faf7",
                 ink="#153b34", soft="#355b51", dim="#557369", faint="#94afa4", accent="#176754", accent2="#986045",
                 onAccent="#ffffff", select="#176754", selectInk="#ffffff", line="#315c4f", shadow="#163d32",
                 pos="#176754", neu="#8b5828", neg="#b33f39", link="#176754", visited="#68517c")
tide["type"].update(ui="Instrument Sans", display="Fraunces", mono="IBM Plex Mono", displayWeight=300)
tide["shell"].update(layout="shore", thickness=58, icon=34)
tide["shape"].update(window=28, panel=40, dialog=30)
tide["motion"].update(fast=180, base=320, slow=700)
theme(tide)

observatory = deepcopy(THEMES["halo"])
observatory.update(id="observatory", name="Observatory", kname="MartinOS-Observatory", tagline="A constellation of things becoming.", wallpaper="observatory", sound="glass")
observatory["c"].update(bg="#0c0c18", surface="#171728", surface2="#22223a", view="#080812", button="#171728",
                        ink="#f5f0e9", soft="#d2c6e4", dim="#a79bbd", faint="#605774", accent="#d7adff", accent2="#efca8f",
                        onAccent="#21122f", select="#d7adff", selectInk="#21122f", line="#c2a5df", shadow="#02020a")
observatory["type"].update(ui="Geist", display="Fraunces", mono="Space Mono", displayWeight=400)
observatory["shell"].update(layout="constellation", thickness=58, icon=32)
observatory["shape"].update(window=16, panel=28)
observatory["motion"].update(fast=140, base=260, slow=600)
theme(observatory)


def get(tid):
    if tid not in THEMES:
        raise SystemExit(f"unknown theme {tid!r}; have: {', '.join(THEMES)}")
    return THEMES[tid]
