#!/usr/bin/env python3
"""MARTIN OS icon theme, drawn from code: folders, places and the deck's apps.

Look: the deck's language. Chamfered shapes (top-left and bottom-right corners cut),
dark glass bodies, a lit cyan edge along the top, one glyph per icon in its accent colour.
Everything else falls through to breeze-dark (Inherits).

Output: <identity>/icons/MartinOS-Icons/{places,apps,devices}/scalable/*.svg + index.theme
Each icon is one 64x64 scalable SVG; shapes are kept bold so they still read at 16 px.
"""
import shutil
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "icons" / "MartinOS-Icons"

CYAN, BLUE, VIOLET, TEAL, AMBER, ROSE, GREEN, PINK = (
    "#22d3ee", "#60a5fa", "#a855f7", "#2dd4bf", "#fbbf24", "#fb7185", "#34d399", "#ec4899")

_ids = [0]


def uid(p):
    _ids[0] += 1
    return f"{p}{_ids[0]}"


def svg(body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
            f'<defs>{defs}</defs>{body}</svg>\n')


def chamfer(x, y, w, h, c):
    """Rectangle with the top-left and bottom-right corners cut (the deck's chips)."""
    return f"M{x + c},{y} H{x + w} V{y + h - c} L{x + w - c},{y + h} H{x} V{y + c} Z"


def grad(top, bottom):
    g = uid("g")
    return g, (f'<linearGradient id="{g}" x1="0" y1="0" x2="0" y2="1">'
               f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>')


def edge(x1, x2, y, color):
    """The lit edge: a light line brightest in the middle."""
    g = uid("e")
    d = (f'<linearGradient id="{g}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{color}" stop-opacity="0"/>'
         f'<stop offset="0.5" stop-color="{color}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient>')
    return f'<rect x="{x1}" y="{y}" width="{x2 - x1}" height="1.6" fill="url(#{g})"/>', d


def stroke(color, w=3.2):
    return f'fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="square" stroke-linejoin="miter"'


# ---- glyphs, drawn in a 20x20 box centred on (cx, cy) --------------------------------------
def glyph(name, cx, cy, color, s=1.0):
    t = f'transform="translate({cx - 10 * s},{cy - 10 * s}) scale({s})"'
    st = stroke(color, 3.0)
    g = {
        "docs": f'<path {st} d="M3,4 H17 M3,10 H17 M3,16 H11"/>',
        "download": f'<path {st} d="M10,1 V13 M4,8 L10,14 L16,8 M3,19 H17"/>',
        "music": f'<path {st} d="M7,16 V3 L17,1 V13"/><circle cx="5" cy="16" r="3" fill="{color}"/><circle cx="15" cy="13" r="3" fill="{color}"/>',
        "pictures": f'<path {st} d="M1,18 L7,10 L11,14 L14,11 L19,18 Z"/><rect x="13" y="1" width="5" height="5" fill="{color}" transform="rotate(45 15.5 3.5)"/>',
        "videos": f'<path fill="{color}" d="M5,2 L18,10 L5,18 Z"/>',
        "desktop": f'<path {st} d="M1,2 H19 V13 H1 Z M7,18 H13"/>',
        "home": f'<path {st} d="M2,10 L10,2 L18,10 M5,8 V18 H15 V8"/>',
        "dev": f'<path {st} d="M6,4 L1,10 L6,16 M14,4 L19,10 L14,16"/>',
        "public": f'<circle cx="10" cy="10" r="8" {st}/><path {st} d="M2,10 H18"/>',
        "templates": f'<path {st} d="M3,2 H17 V18 H3 Z M3,8 H17"/>',
        "network": f'<path {st} d="M10,4 L3,16 H17 Z"/><rect x="7" y="1" width="6" height="6" fill="{color}"/><rect x="0" y="13" width="6" height="6" fill="{color}"/><rect x="14" y="13" width="6" height="6" fill="{color}"/>',
        "cloud": f'<path {st} d="M5,16 H15 A4,4 0 0 0 15,8 A6,6 0 0 0 4,9 A3.5,3.5 0 0 0 5,16 Z"/>',
        "star": f'<path fill="{color}" d="M10,1 L12.6,7.2 L19,7.6 L14,11.8 L15.6,18.4 L10,14.8 L4.4,18.4 L6,11.8 L1,7.6 L7.4,7.2 Z"/>',
        "diamond": f'<rect x="6" y="6" width="8" height="8" fill="{color}" transform="rotate(45 10 10)"/>',
        "sliders": f'<path {st} d="M1,4 H19 M1,10 H19 M1,16 H19"/>'
                   f'<rect x="10" y="1" width="6" height="6" fill="{color}" transform="rotate(45 13 4)"/>'
                   f'<rect x="3" y="7" width="6" height="6" fill="{color}" transform="rotate(45 6 10)"/>'
                   f'<rect x="12" y="13" width="6" height="6" fill="{color}" transform="rotate(45 15 16)"/>',
        "bag": f'<path {st} d="M3,7 H17 L16,19 H4 Z M7,7 V4 A3,3 0 0 1 13,4 V7"/>',
        "prompt": f'<path {st} d="M2,4 L8,10 L2,16 M11,17 H19"/>',
        "folder": f'<path {st} d="M1,4 H8 L10,6 H19 V17 H1 Z"/>',
        "pen": f'<path {st} d="M3,17 L4,12 L14,2 L18,6 L8,16 Z M12,4 L16,8"/>',
        "frame": f'<path {st} d="M1,6 V1 H6 M14,1 H19 V6 M19,14 V19 H14 M6,19 H1 V14"/><rect x="7" y="7" width="6" height="6" fill="{color}"/>',
        "wave": f'<path {st} d="M1,10 H4 L6,4 L9,16 L12,2 L15,14 L17,10 H19"/>',
    }[name]
    return f'<g {t}>{g}</g>'


# ---- folders -------------------------------------------------------------------------------
def folder(glyph_name=None, accent=CYAN, open_=False):
    back_id, back = grad("#1a2744", "#0b1122")
    front_id, front = grad("#1f3358", "#0d1628")
    lit, lit_d = edge(14, 58, 22, accent)
    tab = "M6,10 H24 L29,15 H58 V52 L52,58 H6 Z"
    front_path = chamfer(6, 22, 52, 36, 7) if not open_ else "M13,22 H62 L55,58 H6 Z"
    body = (f'<path d="{tab}" fill="url(#{back_id})" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.5"/>'
            f'<path d="M8,12 H23" stroke="{accent}" stroke-opacity="0.8" stroke-width="1.6"/>'
            f'<path d="{front_path}" fill="url(#{front_id})" stroke="{accent}" stroke-opacity="0.9" stroke-width="1.8"/>'
            f'{lit}')
    if glyph_name:
        body += glyph(glyph_name, 32, 40, accent, 1.05)
    return svg(body, back + front + lit_d)


# ---- app tiles -----------------------------------------------------------------------------
def tile(glyph_name, accent, glyph_scale=1.55):
    body_id, body_d = grad("#17223d", "#080c18")
    lit, lit_d = edge(14, 50, 4, accent)
    glow = uid("r")
    glow_d = (f'<radialGradient id="{glow}" cx="0.5" cy="0.55" r="0.5"><stop offset="0" stop-color="{accent}" stop-opacity="0.22"/>'
              f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>')
    body = (f'<path d="{chamfer(4, 4, 56, 56, 12)}" fill="url(#{body_id})" stroke="{accent}" stroke-opacity="0.7" stroke-width="1.8"/>'
            f'<path d="{chamfer(4, 4, 56, 56, 12)}" fill="url(#{glow})"/>'
            f'{lit}'
            f'<path d="M4,50 V60 H14 M50,4 H60 V14" fill="none" stroke="{accent}" stroke-width="2.4"/>'  # corner brackets
            + glyph(glyph_name, 32, 33, accent, glyph_scale))
    return svg(body, body_d + lit_d + glow_d)


def chromium():
    """A three-segment ring (the browser), in the deck's cyan/blue/violet."""
    body_id, body_d = grad("#17223d", "#080c18")
    lit, lit_d = edge(14, 50, 4, CYAN)
    arcs = ""
    for i, col in enumerate((CYAN, BLUE, VIOLET)):
        a0, a1 = -90 + i * 120 + 6, -90 + (i + 1) * 120 - 6
        import math
        p0 = (32 + 17 * math.cos(math.radians(a0)), 33 + 17 * math.sin(math.radians(a0)))
        p1 = (32 + 17 * math.cos(math.radians(a1)), 33 + 17 * math.sin(math.radians(a1)))
        arcs += (f'<path d="M{p0[0]:.2f},{p0[1]:.2f} A17,17 0 0 1 {p1[0]:.2f},{p1[1]:.2f}" fill="none" '
                 f'stroke="{col}" stroke-width="6"/>')
    body = (f'<path d="{chamfer(4, 4, 56, 56, 12)}" fill="url(#{body_id})" stroke="{CYAN}" stroke-opacity="0.7" stroke-width="1.8"/>'
            f'{lit}<path d="M4,50 V60 H14 M50,4 H60 V14" fill="none" stroke="{CYAN}" stroke-width="2.4"/>'
            f'{arcs}<circle cx="32" cy="33" r="7" fill="{CYAN}"/><circle cx="32" cy="33" r="3.5" fill="#0b1122"/>')
    return svg(body, body_d + lit_d)


def orb(extra=""):
    """MARTIN himself: the orb in a socket ring."""
    g = uid("o")
    d = (f'<radialGradient id="{g}" cx="0.38" cy="0.32" r="0.75"><stop offset="0" stop-color="#e0f7ff"/>'
         f'<stop offset="0.25" stop-color="{CYAN}"/><stop offset="0.65" stop-color="#3b5bdb"/>'
         f'<stop offset="1" stop-color="#1e1147"/></radialGradient>')
    body = (f'<circle cx="32" cy="32" r="29" fill="#070a14" stroke="{CYAN}" stroke-opacity="0.55" stroke-width="1.8"/>'
            f'<path d="M32,3 A29,29 0 0 1 61,32" fill="none" stroke="{CYAN}" stroke-width="2.6"/>'
            f'<circle cx="32" cy="32" r="21" fill="url(#{g})"/>'
            f'<ellipse cx="25" cy="23" rx="7" ry="4" fill="#fff" fill-opacity="0.35" transform="rotate(-30 25 23)"/>' + extra)
    return svg(body, d)


def trash(full=False):
    body_id, body_d = grad("#1a2744", "#0b1122")
    lit, lit_d = edge(14, 50, 16, CYAN)
    body = (f'<path d="M14,16 H50 L46,58 H18 Z" fill="url(#{body_id})" stroke="{CYAN}" stroke-opacity="0.9" stroke-width="1.8"/>'
            f'{lit}<path d="M9,11 H55 M25,11 V6 H39 V11" {stroke(CYAN, 3)}/>'
            f'<path d="M26,24 V50 M32,24 V50 M38,24 V50" stroke="{CYAN}" stroke-opacity="0.45" stroke-width="2.4"/>')
    if full:
        body += (f'<rect x="20" y="1" width="12" height="12" fill="{AMBER}" transform="rotate(20 26 7)"/>'
                 f'<rect x="33" y="0" width="10" height="10" fill="{ROSE}" transform="rotate(-15 38 5)"/>')
    return svg(body, body_d + lit_d)


def drive(kind="disk"):
    body_id, body_d = grad("#1a2744", "#0b1122")
    if kind == "usb":
        lit, lit_d = edge(20, 44, 18, TEAL)
        body = (f'<path d="M24,4 H40 V18 H24 Z" {stroke(TEAL, 2.4)}/>'
                f'<path d="{chamfer(18, 18, 28, 42, 7)}" fill="url(#{body_id})" stroke="{TEAL}" stroke-width="1.8"/>{lit}'
                f'<rect x="29" y="8" width="3" height="4" fill="{TEAL}"/><rect x="34" y="8" width="3" height="4" fill="{TEAL}"/>')
    else:
        lit, lit_d = edge(10, 54, 18, CYAN)
        body = (f'<path d="{chamfer(4, 18, 56, 30, 8)}" fill="url(#{body_id})" stroke="{CYAN}" stroke-width="1.8"/>{lit}'
                f'<path d="M12,38 H36" stroke="{CYAN}" stroke-opacity="0.5" stroke-width="2.4"/>'
                f'<rect x="46" y="34" width="6" height="6" fill="{GREEN}" transform="rotate(45 49 37)"/>')
    return svg(body, body_d + lit_d)


# ---- the set -------------------------------------------------------------------------------
PLACES = {  # icon name -> (glyph, accent)
    "folder": (None, CYAN), "inode-directory": (None, CYAN),
    "folder-documents": ("docs", BLUE), "folder-download": ("download", CYAN), "folder-downloads": ("download", CYAN),
    "folder-music": ("music", PINK), "folder-sound": ("music", PINK),
    "folder-pictures": ("pictures", GREEN), "folder-images": ("pictures", GREEN),
    "folder-videos": ("videos", VIOLET), "folder-video": ("videos", VIOLET),
    "user-desktop": ("desktop", BLUE), "folder-desktop": ("desktop", BLUE),
    "user-home": ("home", CYAN), "folder-home": ("home", CYAN),
    "folder-development": ("dev", AMBER), "folder-script": ("dev", AMBER), "folder-code": ("dev", AMBER),
    "folder-publicshare": ("public", TEAL), "folder-public": ("public", TEAL),
    "folder-templates": ("templates", BLUE),
    "folder-remote": ("network", TEAL), "folder-network": ("network", TEAL), "network-workgroup": ("network", TEAL),
    "folder-cloud": ("cloud", BLUE), "folder-favorites": ("star", AMBER), "user-bookmarks": ("star", AMBER),
}
APPS = {
    "preferences-system": ("sliders", CYAN), "systemsettings": ("sliders", CYAN),
    "plasmadiscover": ("bag", VIOLET), "org.kde.discover": ("bag", VIOLET),
    "org.kde.dolphin": ("folder", CYAN), "system-file-manager": ("folder", CYAN),
    "utilities-terminal": ("prompt", TEAL), "org.kde.konsole": ("prompt", TEAL), "konsole": ("prompt", TEAL),
    "kate": ("pen", AMBER), "org.kde.kate": ("pen", AMBER),
    "spectacle": ("frame", ROSE), "org.kde.spectacle": ("frame", ROSE),
    "com.visualstudio.code": ("dev", BLUE), "code": ("dev", BLUE), "visual-studio-code": ("dev", BLUE),
}


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    files = {}
    for name, (g, accent) in PLACES.items():
        files[f"places/scalable/{name}.svg"] = folder(g, accent)
    files["places/scalable/folder-open.svg"] = folder(None, CYAN, open_=True)
    files["places/scalable/user-trash.svg"] = trash()
    files["places/scalable/user-trash-full.svg"] = trash(full=True)
    files["devices/scalable/drive-harddisk.svg"] = drive("disk")
    files["devices/scalable/drive-harddisk-root.svg"] = drive("disk")
    for n in ("drive-removable-media", "drive-removable-media-usb", "drive-removable-media-usb-pendrive"):
        files[f"devices/scalable/{n}.svg"] = drive("usb")
    for name, (g, accent) in APPS.items():
        files[f"apps/scalable/{name}.svg"] = tile(g, accent)
    files["apps/scalable/chromium.svg"] = chromium()
    files["apps/scalable/chromium-browser.svg"] = chromium()
    files["apps/scalable/martin.svg"] = orb()
    files["apps/scalable/martin-calibrate.svg"] = orb(glyph("wave", 32, 32, "#ffffff", 1.2))
    for rel, content in files.items():
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    dirs = ["places/scalable", "apps/scalable", "devices/scalable"]
    ctx = {"places": "Places", "apps": "Applications", "devices": "Devices"}
    index = ["[Icon Theme]", "Name=MARTIN OS", "Comment=MARTIN OS folders, places and apps over Breeze Dark",
             "Inherits=breeze-dark,breeze,hicolor", "DisplayDepth=32", "Directories=" + ",".join(dirs), ""]
    for d in dirs:
        index += [f"[{d}]", "Size=64", "MinSize=8", "MaxSize=512", "Type=Scalable",
                  f"Context={ctx[d.split('/')[0]]}", ""]
    (OUT / "index.theme").write_text("\n".join(index))
    print(f"icons: {len(files)} in {OUT}")


if __name__ == "__main__":
    main()
