"""Icon themes per theme: folders, places, drives, trash and the deck's apps, drawn from code
with the glyph set of tools/make_icons.py. Everything else inherits Breeze (dark or light).

  halo      glass squircles tinted by the app's hue, an inner light on top, white glyphs
  monolith  white glyphs on near-black circles with a hairline ring; folders are solid
            light grey with black glyphs; red only on a full trash
  solace    paper tiles with a soft warm shadow and an earthy coloured glyph; terracotta folders
  vanguard  graphite cut-corner tiles, amber glyphs and brackets
"""
import importlib.util
import math
import shutil
from pathlib import Path

from .util import mix, out_dir

_spec = importlib.util.spec_from_file_location("mi", Path(__file__).resolve().parent.parent / "tools" / "make_icons.py")
mi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mi)

HUES = {
    "halo": ["#8ea2ff", "#c9a2ff", "#6fe3ff", "#ff8fb1", "#6fe3b8", "#ffc56b"],
    "solace": ["#e0623f", "#6f9a6a", "#c9962c", "#8a5a9e", "#2f8a86", "#4d6b8a"],
    "monolith": ["#f2f2f2"] * 6,
    "vanguard": ["#ffb000", "#ffb000", "#4fd1c5", "#ff8a5c", "#ffb000", "#ffcf80"],
}
HUES.update(atlas=["#66e3c4", "#eac184", "#89baff", "#e3a0c9", "#a8dd93", "#9ececc"],
            tide=["#176754", "#53735c", "#986045", "#68517c", "#286b73", "#365d8d"],
            observatory=["#d7adff", "#efca8f", "#97b9fa", "#e3a0c9", "#91d7b4", "#95d9ed"])
# icon -> (glyph, hue index)
PLACES = {
    "folder": (None, 0), "inode-directory": (None, 0), "folder-documents": ("docs", 0),
    "folder-download": ("download", 2), "folder-downloads": ("download", 2), "folder-music": ("music", 3),
    "folder-sound": ("music", 3), "folder-pictures": ("pictures", 4), "folder-images": ("pictures", 4),
    "folder-videos": ("videos", 1), "folder-video": ("videos", 1), "user-desktop": ("desktop", 0),
    "folder-desktop": ("desktop", 0), "user-home": ("home", 2), "folder-home": ("home", 2),
    "folder-development": ("dev", 5), "folder-script": ("dev", 5), "folder-code": ("dev", 5),
    "folder-publicshare": ("public", 4), "folder-public": ("public", 4), "folder-templates": ("templates", 0),
    "folder-remote": ("network", 2), "folder-network": ("network", 2), "network-workgroup": ("network", 2),
    "folder-cloud": ("cloud", 0), "folder-favorites": ("star", 5), "user-bookmarks": ("star", 5),
}
APPS = {
    "preferences-system": ("sliders", 0), "systemsettings": ("sliders", 0),
    "plasmadiscover": ("bag", 1), "org.kde.discover": ("bag", 1),
    "org.kde.dolphin": ("folder", 2), "system-file-manager": ("folder", 2),
    "utilities-terminal": ("prompt", 4), "org.kde.konsole": ("prompt", 4), "konsole": ("prompt", 4),
    "kate": ("pen", 5), "org.kde.kate": ("pen", 5), "spectacle": ("frame", 3), "org.kde.spectacle": ("frame", 3),
    "com.visualstudio.code": ("dev", 0), "code": ("dev", 0), "visual-studio-code": ("dev", 0),
}


def glyph(t, name, cx, cy, color, s=1.0):
    g = mi.glyph(name, cx, cy, color, s)
    if t["id"] in ("halo", "solace"):
        g = g.replace('stroke-linecap="square" stroke-linejoin="miter"', 'stroke-linecap="round" stroke-linejoin="round"')
    return g


def sq(x, y, w, h, r):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" ry="{r}"'


def tile(t, gname, hue):
    tid = t["id"]
    if tid == "halo":
        g, gd = mi.grad(mix(hue, "#ffffff", 0.18), mix(hue, "#1b1f3a", 0.55))
        hl, hld = mi.grad("#ffffff", "#ffffff")
        body = (f'{sq(4, 4, 56, 56, 15)} fill="url(#{g})"/>'
                f'{sq(4, 4, 56, 56, 15)} fill="#0b0e20" fill-opacity="0.18"/>'
                f'<path d="M10,6.5 H54" stroke="#ffffff" stroke-opacity="0.55" stroke-width="1.2" stroke-linecap="round"/>'
                f'{sq(4.5, 4.5, 55, 55, 14.5)} fill="none" stroke="#ffffff" stroke-opacity="0.22"/>'
                + glyph(t, gname, 32, 33, "#ffffff", 1.45))
        return mi.svg(body, gd + hld)
    if tid == "monolith":
        body = (f'<circle cx="32" cy="32" r="28" fill="#141414"/>'
                f'<circle cx="32" cy="32" r="27.5" fill="none" stroke="#ffffff" stroke-opacity="0.28"/>'
                + glyph(t, gname, 32, 32, "#f2f2f2", 1.3))
        return mi.svg(body)
    if tid == "solace":
        sh = mi.uid("s")
        d = (f'<filter id="{sh}" x="-20%" y="-20%" width="140%" height="150%"><feGaussianBlur stdDeviation="1.6"/></filter>')
        body = (f'{sq(6, 8, 52, 52, 15)} fill="#5a3a24" fill-opacity="0.22" filter="url(#{sh})"/>'
                f'{sq(5, 4, 54, 54, 15)} fill="#fffaf3"/>'
                f'{sq(5.5, 4.5, 53, 53, 14.5)} fill="none" stroke="#3a2a20" stroke-opacity="0.10"/>'
                + glyph(t, gname, 32, 31, hue, 1.4))
        return mi.svg(body, d)
    # vanguard
    g, gd = mi.grad("#221d15", "#0f0d0a")
    body = (f'<path d="{mi.chamfer(4, 4, 56, 56, 12)}" fill="url(#{g})" stroke="{hue}" stroke-opacity="0.55" stroke-width="1.6"/>'
            f'<path d="M4,50 V60 H14 M50,4 H60 V14" fill="none" stroke="{hue}" stroke-width="2.4"/>'
            + glyph(t, gname, 32, 33, hue, 1.5))
    return mi.svg(body, gd)


def folder(t, gname, hue, open_=False):
    tid = t["id"]
    if tid == "monolith":
        body = ('<path d="M6,12 H24 L29,17 H58 V54 H6 Z" fill="#9a9a9a"/>'
                + ('<path d="M6,22 H58 V54 H6 Z" fill="#e8e8e8"/>' if not open_ else '<path d="M12,24 H62 L56,54 H6 Z" fill="#e8e8e8"/>'))
        if gname:
            body += glyph(t, gname, 32, 39, "#000000", 1.0)
        return mi.svg(body)
    if tid == "vanguard":
        g, gd = mi.grad("#2a2318", "#14110c")
        tab = "M6,10 H24 L29,15 H58 V52 L52,58 H6 Z"
        front = mi.chamfer(6, 22, 52, 36, 7) if not open_ else "M13,22 H62 L55,58 H6 Z"
        body = (f'<path d="{tab}" fill="#14110c" stroke="{hue}" stroke-opacity="0.4" stroke-width="1.5"/>'
                f'<path d="{front}" fill="url(#{g})" stroke="{hue}" stroke-opacity="0.9" stroke-width="1.8"/>'
                f'<path d="M14,22 H50" stroke="{hue}" stroke-width="1.6"/>')
        if gname:
            body += glyph(t, gname, 32, 40, hue, 1.0)
        return mi.svg(body, gd)
    if tid == "halo":
        back, front = mix(hue, "#1b1f3a", 0.45), mix(hue, "#ffffff", 0.08)
        g, gd = mi.grad(front, mix(hue, "#2a2f5a", 0.45))
        ink = "#ffffff"
    else:   # solace
        back, front = "#b8573a", "#e0774f"
        g, gd = mi.grad("#ec8a62", "#c95e3c")
        ink = "#fff6ec"
    body = (f'<path d="M7,12 Q7,9 10,9 H23 Q25,9 26.5,10.5 L29,13 H54 Q57,13 57,16 V50 H7 Z" fill="{back}"/>'
            + (f'{sq(5, 20, 54, 37, 6)} fill="url(#{g})"/>' if not open_ else
               f'<path d="M12,22 H60 Q62,22 61.5,24 L56,55 Q55.5,57 53,57 H7 Q5,57 5.4,55 Z" fill="url(#{g})"/>')
            + f'<path d="M10,22 H54" stroke="#ffffff" stroke-opacity="{0.5 if tid == "halo" else 0.35}" stroke-width="1.2" stroke-linecap="round"/>')
    if gname:
        body += glyph(t, gname, 32, 39, ink, 1.0)
    return mi.svg(body, gd)


def trash(t, full=False):
    H = HUES[t["id"]]
    c = H[0] if t["id"] != "solace" else "#76675d"
    if t["id"] == "monolith":
        c = "#f2f2f2"
    st = mi.stroke(c, 3).replace("square", "round" if t["id"] in ("halo", "solace") else "square")
    body = (f'<path d="M15,16 H49 L45.5,57 H18.5 Z" fill="{c}" fill-opacity="0.16" stroke="{c}" stroke-width="2"/>'
            f'<path d="M9,11 H55 M25,11 V6 H39 V11" {st}/>'
            f'<path d="M26,25 V49 M32,25 V49 M38,25 V49" stroke="{c}" stroke-opacity="0.55" stroke-width="2.4"/>')
    if full:
        red = t["c"]["accent"] if t["id"] == "monolith" else t["c"]["accent2"]
        body += f'<circle cx="46" cy="10" r="7" fill="{red}"/>'
    return mi.svg(body)


def drive(t, usb=False):
    H = HUES[t["id"]]
    c = H[2]
    base = "#141414" if t["id"] == "monolith" else "#fffaf3" if t["id"] == "solace" else "#161a29" if t["id"] == "halo" else "#18150f"
    r = 8 if t["id"] in ("halo", "solace") else 0
    if usb:
        body = (f'{sq(24, 4, 16, 14, 2)} fill="none" stroke="{c}" stroke-width="2.4"/>'
                f'{sq(18, 18, 28, 42, r)} fill="{base}" stroke="{c}" stroke-width="1.8"/>')
    else:
        body = (f'{sq(4, 18, 56, 30, r)} fill="{base}" stroke="{c}" stroke-width="1.8"/>'
                f'<path d="M12,38 H36" stroke="{c}" stroke-opacity="0.55" stroke-width="2.4" stroke-linecap="round"/>'
                f'<circle cx="49" cy="37" r="3.5" fill="{t["c"]["pos"]}"/>')
    return mi.svg(body)


def browser(t):
    H = HUES[t["id"]]
    cols = (H[0], H[2], H[1]) if t["id"] != "monolith" else ("#f2f2f2", "#9a9a9a", "#5a5a5a")
    if t["id"] == "solace":
        cols = ("#e0623f", "#c9962c", "#6f9a6a")
    bg = tile(t, "public", H[0])
    arcs = ""
    for i, col in enumerate(cols):
        a0, a1 = -90 + i * 120 + 6, -90 + (i + 1) * 120 - 6
        p0 = (32 + 17 * math.cos(math.radians(a0)), 33 + 17 * math.sin(math.radians(a0)))
        p1 = (32 + 17 * math.cos(math.radians(a1)), 33 + 17 * math.sin(math.radians(a1)))
        arcs += (f'<path d="M{p0[0]:.2f},{p0[1]:.2f} A17,17 0 0 1 {p1[0]:.2f},{p1[1]:.2f}" fill="none" '
                 f'stroke="{col}" stroke-width="6" stroke-linecap="{"round" if t["id"] in ("halo", "solace") else "butt"}"/>')
    face = {"halo": "#1b2040", "monolith": "#141414", "solace": "#fffaf3", "vanguard": "#18150f"}.get(t["id"], t["c"]["surface"])
    shape = (f'{sq(4, 4, 56, 56, 15)} fill="{face}"/>' if t["id"] in ("halo", "solace") else
             '<circle cx="32" cy="32" r="28" fill="#141414"/><circle cx="32" cy="32" r="27.5" fill="none" stroke="#fff" stroke-opacity="0.28"/>'
             if t["id"] == "monolith" else f'<path d="{mi.chamfer(4, 4, 56, 56, 12)}" fill="{face}" stroke="{cols[0]}" stroke-opacity="0.55" stroke-width="1.6"/>')
    body = shape + arcs + f'<circle cx="32" cy="33" r="7" fill="{cols[0]}"/><circle cx="32" cy="33" r="3.5" fill="{face}"/>'
    del bg
    return mi.svg(body)


def build(t):
    name = f"{t['kname']}-Icons"
    out = out_dir(t, "icons", name)
    shutil.rmtree(out)
    out.mkdir(parents=True)
    H = HUES[t["id"]]
    files = {}
    for icon, (g, h) in PLACES.items():
        files[f"places/scalable/{icon}.svg"] = folder(t, g, H[h])
    files["places/scalable/folder-open.svg"] = folder(t, None, H[0], open_=True)
    files["places/scalable/user-trash.svg"] = trash(t)
    files["places/scalable/user-trash-full.svg"] = trash(t, True)
    files["devices/scalable/drive-harddisk.svg"] = drive(t)
    files["devices/scalable/drive-harddisk-root.svg"] = drive(t)
    for n in ("drive-removable-media", "drive-removable-media-usb", "drive-removable-media-usb-pendrive"):
        files[f"devices/scalable/{n}.svg"] = drive(t, usb=True)
    for icon, (g, h) in APPS.items():
        files[f"apps/scalable/{icon}.svg"] = tile(t, g, H[h])
    files["apps/scalable/chromium.svg"] = browser(t)
    files["apps/scalable/chromium-browser.svg"] = browser(t)
    for rel, content in files.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    # MARTIN's own icons stay the orb (shared with every theme)
    src = Path(__file__).resolve().parent.parent / "icons" / "MartinOS-Icons" / "apps" / "scalable"
    for n in ("martin.svg", "martin-calibrate.svg"):
        if (src / n).exists():
            shutil.copy(src / n, out / "apps" / "scalable" / n)
    inherits = "breeze-dark,breeze,hicolor" if t["dark"] else "breeze,hicolor"
    dirs = ["places/scalable", "apps/scalable", "devices/scalable"]
    ctx = {"places": "Places", "apps": "Applications", "devices": "Devices"}
    index = ["[Icon Theme]", f"Name=MARTIN OS · {t['name']}", f"Comment={t['tagline']}", f"Inherits={inherits}",
             "DisplayDepth=32", "Directories=" + ",".join(dirs), ""]
    for d in dirs:
        index += [f"[{d}]", "Size=64", "MinSize=8", "MaxSize=512", "Type=Scalable", f"Context={ctx[d.split('/')[0]]}", ""]
    (out / "index.theme").write_text("\n".join(index))
    return out
