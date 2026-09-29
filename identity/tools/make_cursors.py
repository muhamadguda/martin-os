#!/usr/bin/env python3
"""MARTIN OS cursor theme, drawn from code.

Look: dark glass body, crisp light outline, a cyan light line on the arrow's inner
edge (the same "lit edge" as the panel), soft shadow for contrast on light pages.
Busy cursors: a cyan arc sweeping a ring, like the orb's HUD.

Outputs, in <identity>/cursors/MartinOS/:
  cursors_scalable/<name>/  SVG + metadata.json  (Plasma 6: sharp at any scale)
  cursors/<name>            Xcursor binaries at 24/32/48/64 (GTK, Xwayland, others)
  + every alias name apps ask for, as symlinks.
Needs rsvg-convert and ImageMagick (magick) for the Xcursor rasters.
"""
import json
import math
import os
import shutil
import struct
import subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "cursors" / "MartinOS"
BODY = "#0b0f1c"
LINE = "#eef3ff"
CYAN = "#22d3ee"
RED = "#fb7185"
NOMINAL = 24          # design canvas is 32x32 for a nominal 24 px cursor (like Breeze)
SIZES = [24, 32, 48, 64]


def svg(content):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
            f'{content}</svg>')


def solid(shapes, outline=1.5, fill=BODY, line=LINE, shadow=True):
    """Union-outlined body: shadow, then thick light stroke, then the fill on top."""
    s = ""
    if shadow:
        s += (f'<g transform="translate(0,1)" fill="#000" fill-opacity="0.28" stroke="#000" stroke-opacity="0.28" '
              f'stroke-width="{outline * 2 + 2.2}" stroke-linejoin="round" stroke-linecap="round">{shapes}</g>')
    s += (f'<g fill="{line}" stroke="{line}" stroke-width="{outline * 2}" stroke-linejoin="round" '
          f'stroke-linecap="round">{shapes}</g>')
    s += f'<g fill="{fill}" stroke="none">{shapes}</g>'
    return s


def strokes(paths, width=2.0, color=BODY, outline=1.4, shadow=True):
    """Line art (I-beam, crosshair): a light casing around a dark stroke."""
    s = ""
    if shadow:
        s += (f'<g transform="translate(0,1)" fill="none" stroke="#000" stroke-opacity="0.28" '
              f'stroke-width="{width + outline * 2 + 2}" stroke-linecap="round" stroke-linejoin="round">{paths}</g>')
    s += (f'<g fill="none" stroke="{LINE}" stroke-width="{width + outline * 2}" stroke-linecap="round" '
          f'stroke-linejoin="round">{paths}</g>')
    s += (f'<g fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
          f'stroke-linejoin="round">{paths}</g>')
    return s


# ---- shapes ---------------------------------------------------------------------------
ARROW = '<path d="M5,4 L5,24.5 L10.2,19.6 L13.9,27.8 L17.4,26.2 L13.8,18.4 L20.6,18.2 Z"/>'
ARROW_ACCENT = f'<path d="M6.9,8.2 L6.9,20.2" stroke="{CYAN}" stroke-width="1.3" stroke-linecap="round" fill="none"/>'


def arrow(extra=""):
    return solid(ARROW) + ARROW_ACCENT + extra


def badge(glyph, color=CYAN, cx=23.5, cy=23.5, r=5.6):
    return (f'<circle cx="{cx}" cy="{cy + 0.8}" r="{r + 1.6}" fill="#000" fill-opacity="0.25"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r + 1.1}" fill="{LINE}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>{glyph}')


def g_plus(cx=23.5, cy=23.5, s=2.8):
    return (f'<path d="M{cx - s},{cy} H{cx + s} M{cx},{cy - s} V{cy + s}" stroke="{BODY}" '
            f'stroke-width="1.8" stroke-linecap="round" fill="none"/>')


def g_minus(cx=23.5, cy=23.5, s=2.8):
    return f'<path d="M{cx - s},{cy} H{cx + s}" stroke="{BODY}" stroke-width="1.8" stroke-linecap="round"/>'


def g_q(cx=23.5, cy=23.5):
    return (f'<path d="M{cx - 2},{cy - 1.6} Q{cx - 2},{cy - 3.6} {cx},{cy - 3.6} Q{cx + 2.2},{cy - 3.6} {cx + 2.2},{cy - 1.5} '
            f'Q{cx + 2.2},{cy - 0.2} {cx},{cy + 0.6} L{cx},{cy + 1.2}" stroke="{BODY}" stroke-width="1.6" '
            f'stroke-linecap="round" fill="none"/><circle cx="{cx}" cy="{cy + 3.3}" r="1" fill="{BODY}"/>')


def g_link(cx=23.5, cy=23.5):
    return (f'<path d="M{cx - 2.8},{cy + 2.4} Q{cx - 2.8},{cy - 2.2} {cx + 1.6},{cy - 2.2}" stroke="{BODY}" '
            f'stroke-width="1.7" stroke-linecap="round" fill="none"/>'
            f'<path d="M{cx + 0.4},{cy - 4.2} L{cx + 2.9},{cy - 2.2} L{cx + 0.4},{cy - 0.2}" stroke="{BODY}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')


def g_menu(cx=23.5, cy=23.5):
    return "".join(f'<path d="M{cx - 2.8},{cy + dy} H{cx + 2.8}" stroke="{BODY}" stroke-width="1.5" stroke-linecap="round"/>'
                   for dy in (-2.2, 0, 2.2))


def g_forbid(cx=23.5, cy=23.5):
    return (f'<circle cx="{cx}" cy="{cy}" r="3" stroke="{BODY}" stroke-width="1.6" fill="none"/>'
            f'<path d="M{cx - 2.1},{cy + 2.1} L{cx + 2.1},{cy - 2.1}" stroke="{BODY}" stroke-width="1.6"/>')


def g_move(cx=23.5, cy=23.5):
    return (f'<path d="M{cx},{cy - 3.4} V{cy + 3.4} M{cx - 3.4},{cy} H{cx + 3.4}" stroke="{BODY}" stroke-width="1.5" stroke-linecap="round"/>')


def spinner(angle, cx=16, cy=16, r=8.0, small=False):
    """Ring with a cyan arc (~110 deg) starting at `angle`."""
    w = 3.0 if not small else 2.2
    a0 = math.radians(angle)
    a1 = math.radians(angle + 110)
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    ring = (f'<circle cx="{cx}" cy="{cy + 1}" r="{r}" fill="none" stroke="#000" stroke-opacity="0.25" stroke-width="{w + 4}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LINE}" stroke-width="{w + 2.4}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{BODY}" stroke-width="{w}"/>')
    arc = (f'<path d="M{x0:.2f},{y0:.2f} A{r},{r} 0 0 1 {x1:.2f},{y1:.2f}" fill="none" stroke="{CYAN}" '
           f'stroke-width="{w}" stroke-linecap="round"/>')
    return ring + arc


DOUBLE = '<path d="M4,16 L10,10 L10,13.6 L22,13.6 L22,10 L28,16 L22,22 L22,18.4 L10,18.4 L10,22 Z"/>'
SIDE = ('<path d="M16,7.5 L22,13.5 L18.3,13.5 L18.3,26 L13.7,26 L13.7,13.5 L10,13.5 Z"/>'
        '<rect x="8" y="3.2" width="16" height="2.6" rx="1.3"/>')
CORNER = ('<path d="M7.5,7.5 L16,7.5 L13.2,10.3 L22.6,19.7 L19.7,22.6 L10.3,13.2 L7.5,16 Z"/>'
          '<path d="M4,4 H13 V6.4 H6.4 V13 H4 Z"/>')
SPLIT = ('<path d="M3.5,16 L8.5,11 L8.5,14 L12,14 L12,18 L8.5,18 L8.5,21 Z"/>'
         '<path d="M28.5,16 L23.5,11 L23.5,14 L20,14 L20,18 L23.5,18 L23.5,21 Z"/>'
         '<rect x="13.2" y="6" width="2.2" height="20" rx="1.1"/><rect x="16.6" y="6" width="2.2" height="20" rx="1.1"/>')
FOURWAY = ('<path d="M16,3 L21,8.5 L17.8,8.5 L17.8,14.2 L23.5,14.2 L23.5,11 L29,16 L23.5,21 L23.5,17.8 L17.8,17.8 '
           'L17.8,23.5 L21,23.5 L16,29 L11,23.5 L14.2,23.5 L14.2,17.8 L8.5,17.8 L8.5,21 L3,16 L8.5,11 L8.5,14.2 '
           'L14.2,14.2 L14.2,8.5 L11,8.5 Z"/>')
HAND = ('<rect x="11.2" y="3.5" width="5" height="15" rx="2.5"/>'
        '<rect x="8" y="13.5" width="16" height="14" rx="5"/>'
        '<rect x="16" y="10.5" width="4.2" height="8" rx="2.1"/>'
        '<rect x="19.8" y="12" width="4.2" height="7" rx="2.1"/>')
OPENHAND = ('<rect x="7.8" y="13" width="17" height="15" rx="5.5"/>'
            '<rect x="8.2" y="6.2" width="4" height="12" rx="2"/><rect x="12.4" y="4" width="4" height="12" rx="2"/>'
            '<rect x="16.6" y="4.8" width="4" height="12" rx="2"/><rect x="20.8" y="7.4" width="3.8" height="10" rx="1.9"/>'
            '<rect x="3.6" y="14" width="6.5" height="3.8" rx="1.9" transform="rotate(35 6.8 15.9)"/>')
CLOSEDHAND = ('<rect x="7.8" y="12" width="17" height="15.5" rx="5.5"/>'
              '<rect x="8.2" y="9.4" width="4" height="6" rx="2"/><rect x="12.4" y="8.4" width="4" height="6" rx="2"/>'
              '<rect x="16.6" y="8.6" width="4" height="6" rx="2"/><rect x="20.8" y="9.8" width="3.8" height="5" rx="1.9"/>')


def rot(shapes, deg):
    return f'<g transform="rotate({deg} 16 16)">{shapes}</g>'


def flipx(shapes):
    return f'<g transform="translate(32,0) scale(-1,1)">{shapes}</g>'


def center_dot(r=1.5):
    return f'<circle cx="16" cy="16" r="{r}" fill="{CYAN}"/>'


def magnifier(glyph):
    body = ('<circle cx="13" cy="13" r="8.2"/>'
            '<rect x="18.6" y="17.2" width="4.4" height="11" rx="2.2" transform="rotate(-45 20.8 22.7)"/>')
    return (solid(body) + f'<circle cx="13" cy="13" r="5.6" fill="none" stroke="{CYAN}" stroke-width="1.1" stroke-opacity="0.8"/>'
            + glyph.replace(BODY, LINE))


# name -> (frames[list of svg content], hotspot (x, y) in the 32x32 design space, delay ms)
def cursors():
    C = {}
    one = lambda content, hs: ([svg(content)], hs, 0)
    C["default"] = one(arrow(), (5, 4))
    C["right_ptr"] = one(flipx(arrow()), (27, 4))
    C["center_ptr"] = one(rot(arrow(), 45), (16, 5))
    C["pointer"] = one(solid(HAND) + f'<path d="M13.7,6.5 V14" stroke="{CYAN}" stroke-width="1.2" stroke-linecap="round"/>', (13.7, 3.5))
    C["openhand"] = one(solid(OPENHAND), (16, 15))
    C["closedhand"] = one(solid(CLOSEDHAND), (16, 17))
    C["text"] = one(strokes('<path d="M12,5.5 Q16,5.5 16,8 Q16,5.5 20,5.5 M16,8 V24 M12,26.5 Q16,26.5 16,24 Q16,26.5 20,26.5"/>', 1.8), (16, 16))
    C["vertical-text"] = one(rot(strokes('<path d="M12,5.5 Q16,5.5 16,8 Q16,5.5 20,5.5 M16,8 V24 M12,26.5 Q16,26.5 16,24 Q16,26.5 20,26.5"/>', 1.8), 90), (16, 16))
    C["crosshair"] = one(strokes('<path d="M16,4 V12.5 M16,19.5 V28 M4,16 H12.5 M19.5,16 H28"/>', 1.8) + center_dot(1.6), (16, 16))
    C["cell"] = one(solid('<path d="M13.4,5 H18.6 V13.4 H27 V18.6 H18.6 V27 H13.4 V18.6 H5 V13.4 H13.4 Z"/>') + center_dot(1.3), (16, 16))
    C["x-cursor"] = one(rot(solid('<path d="M13.6,4 H18.4 V13.6 H28 V18.4 H18.4 V28 H13.6 V18.4 H4 V13.6 H13.6 Z"/>'), 45), (16, 16))
    C["pirate"] = C["x-cursor"]
    C["help"] = one(arrow(badge(g_q())), (5, 4))
    C["copy"] = one(arrow(badge(g_plus())), (5, 4))
    C["alias"] = one(arrow(badge(g_link())), (5, 4))
    C["context-menu"] = one(arrow(badge(g_menu())), (5, 4))
    C["dnd-move"] = one(arrow(badge(g_move())), (5, 4))
    C["no-drop"] = one(arrow(badge(g_forbid(), RED)), (5, 4))
    C["dnd-no-drop"] = C["no-drop"]
    C["not-allowed"] = one(solid('<circle cx="16" cy="16" r="10.5"/>', fill=RED)
                           + f'<circle cx="16" cy="16" r="6.4" fill="none" stroke="{LINE}" stroke-width="2.4"/>'
                           + f'<path d="M11.6,20.4 L20.4,11.6" stroke="{LINE}" stroke-width="2.4" stroke-linecap="round"/>', (16, 16))
    C["fleur"] = one(solid(FOURWAY) + center_dot(1.4), (16, 16))
    C["all-scroll"] = C["fleur"]
    C["size_hor"] = one(solid(DOUBLE) + center_dot(1.3), (16, 16))
    C["size_ver"] = one(rot(solid(DOUBLE), 90) + center_dot(1.3), (16, 16))
    C["size_bdiag"] = one(rot(solid(DOUBLE), -45) + center_dot(1.3), (16, 16))
    C["size_fdiag"] = one(rot(solid(DOUBLE), 45) + center_dot(1.3), (16, 16))
    C["col-resize"] = one(solid(SPLIT), (16, 16))
    C["row-resize"] = one(rot(solid(SPLIT), 90), (16, 16))
    C["top_side"] = one(solid(SIDE), (16, 4.5))
    C["bottom_side"] = one(rot(solid(SIDE), 180), (16, 27.5))
    C["left_side"] = one(rot(solid(SIDE), -90), (4.5, 16))
    C["right_side"] = one(rot(solid(SIDE), 90), (27.5, 16))
    C["top_left_corner"] = one(solid(CORNER), (4.5, 4.5))
    C["top_right_corner"] = one(rot(solid(CORNER), 90), (27.5, 4.5))
    C["bottom_right_corner"] = one(rot(solid(CORNER), 180), (27.5, 27.5))
    C["bottom_left_corner"] = one(rot(solid(CORNER), -90), (4.5, 27.5))
    C["up-arrow"] = one(solid('<path d="M16,4 L25,14 L19,14 L19,28 L13,28 L13,14 L7,14 Z"/>'), (16, 4))
    C["down-arrow"] = one(rot(solid('<path d="M16,4 L25,14 L19,14 L19,28 L13,28 L13,14 L7,14 Z"/>'), 180), (16, 28))
    C["left-arrow"] = one(rot(solid('<path d="M16,4 L25,14 L19,14 L19,28 L13,28 L13,14 L7,14 Z"/>'), -90), (4, 16))
    C["right-arrow"] = one(rot(solid('<path d="M16,4 L25,14 L19,14 L19,28 L13,28 L13,14 L7,14 Z"/>'), 90), (28, 16))
    C["zoom-in"] = one(magnifier(g_plus(13, 13, 3)), (13, 13))
    C["zoom-out"] = one(magnifier(g_minus(13, 13, 3)), (13, 13))
    pencil = ('<path d="M5,27 L6.8,20.4 L21.6,5.6 Q23,4.2 24.4,5.6 L26.4,7.6 Q27.8,9 26.4,10.4 L11.6,25.2 Z"/>')
    C["pencil"] = one(solid(pencil) + f'<path d="M19.6,7.6 L24.4,12.4" stroke="{CYAN}" stroke-width="1.4"/>', (5, 27))
    C["draft"] = C["pencil"]
    pipette = ('<path d="M4.5,27.5 L5.6,22.6 L16.8,11.4 L20.6,15.2 L9.4,26.4 Z"/>'
               '<rect x="17" y="4.6" width="7.4" height="12" rx="3.7" transform="rotate(45 20.7 10.6)"/>')
    C["color-picker"] = one(solid(pipette) + f'<circle cx="21.5" cy="10.5" r="1.6" fill="{CYAN}"/>', (4.5, 27.5))
    # Busy: 16 frames, 45 ms -> ~1.4 turns/s; smooth but light.
    C["wait"] = ([svg(spinner(i * 22.5)) for i in range(16)], (16, 16), 45)
    C["progress"] = ([svg(arrow() + spinner(i * 22.5, 23, 23, 4.8, small=True)) for i in range(16)], (5, 4), 45)
    C["wayland-cursor"] = C["default"]
    return C


ALIASES = {
    "default": ["arrow", "left_ptr", "top_left_arrow", "left-arrow-ptr", "size-bdiag", "size-fdiag", "size-hor", "size-ver"],
    "pointer": ["hand1", "hand2", "pointing_hand", "e29285e634086352946a0e7090d73106", "9d800788f1b08800ae810202380a0822"],
    "openhand": ["grab", "5aca4d189052212118709018842178c0"],
    "closedhand": ["grabbing", "208530c400c041818281048008011002"],
    "text": ["xterm", "ibeam"],
    "crosshair": ["cross", "tcross", "cross_reverse", "diamond_cross"],
    "cell": ["plus"],
    "help": ["question_arrow", "whats_this", "left_ptr_help", "5c6cd98b3f3ebcb1f9c7f1c204630408", "d9ce0ab605698f320427677b458ad60b"],
    "copy": ["dnd-copy", "1081e37283d90000800003c07f3ef6bf", "6407b0e94181790501fd1e167b474872", "b66166c04f8c3109214a4fbd64a50fc8"],
    "alias": ["link", "dnd-link", "3085a0e285430894940527032f8b26df", "640fb0e74195791501fd1ed57b41487f", "a2a266d0498c3104214a47bd64ab0fc8"],
    "dnd-move": ["move", "dnd-none", "4498f0e0c1937ffe01fd06f973665830", "9081237383d90e509aa00f00170e968f", "fcf21c00b30f7e3f83fe0dfd12e71cff"],
    "no-drop": ["forbidden"],
    "not-allowed": ["circle", "crossed_circle", "03b6e0fcb3499374a867c041f52298f0"],
    "fleur": ["size_all"],
    "size_hor": ["e-resize", "w-resize", "ew-resize", "h_double_arrow", "sb_h_double_arrow", "028006030e0e7ebffc7f7070c0600140"],
    "size_ver": ["n-resize", "s-resize", "ns-resize", "v_double_arrow", "sb_v_double_arrow", "00008160000006810000408080010102"],
    "size_bdiag": ["ne-resize", "sw-resize", "nesw-resize", "fd_double_arrow", "fcf1c3c7cd4491d801f1e1c78f100000"],
    "size_fdiag": ["nw-resize", "se-resize", "nwse-resize", "bd_double_arrow", "c7088f0f3e6c8088236ef8e1e3e70000"],
    "col-resize": ["split_h", "14fef782d02440884392942c11205230"],
    "row-resize": ["split_v", "2870a09082c103050810ffdffffe0204"],
    "wait": ["watch"],
    "progress": ["left_ptr_watch", "half-busy", "00000000000000020006000e7e9ffc3f", "08e8e1c95fe2fc01f976f1e063a24ccd", "3ecb610c1bf2410f44200f48c40d3599"],
    "x-cursor": ["X_cursor"],
    "up-arrow": ["sb_up_arrow"], "down-arrow": ["sb_down_arrow"], "left-arrow": ["sb_left_arrow"], "right-arrow": ["sb_right_arrow"],
}


def raster(svg_text, px):
    """SVG -> premultiplied ARGB32 pixels (list of ints) at px x px."""
    png = subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px)], input=svg_text.encode(),
                         capture_output=True, check=True).stdout
    raw = subprocess.run(["magick", "png:-", "-depth", "8", "rgba:-"], input=png, capture_output=True, check=True).stdout
    px_out = []
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
        px_out.append((a << 24) | ((r * a // 255) << 16) | ((g * a // 255) << 8) | (b * a // 255))
    return px_out


def write_xcursor(path, frames, hot, delay):
    chunks = []
    for nominal in SIZES:
        px = round(nominal * 32 / NOMINAL)
        hx = min(px - 1, round(hot[0] * px / 32))
        hy = min(px - 1, round(hot[1] * px / 32))
        for f in frames:
            pix = raster(f, px)
            hdr = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nominal, 1, px, px, hx, hy, delay or 0)
            chunks.append((nominal, hdr + struct.pack(f"<{len(pix)}I", *pix)))
    ntoc = len(chunks)
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, ntoc)
    pos = 16 + ntoc * 12
    toc = b""
    for nominal, data in chunks:
        toc += struct.pack("<III", 0xFFFD0002, nominal, pos)
        pos += len(data)
    path.write_bytes(header + toc + b"".join(d for _, d in chunks))


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "cursors").mkdir(parents=True)
    (OUT / "cursors_scalable").mkdir()
    C = cursors()
    for name, (frames, hot, delay) in C.items():
        d = OUT / "cursors_scalable" / name
        d.mkdir()
        meta = []
        for i, f in enumerate(frames):
            fn = f"{name}.svg" if len(frames) == 1 else f"{name}-{i + 1:02d}.svg"
            (d / fn).write_text(f)
            m = {"filename": fn, "hotspot_x": hot[0], "hotspot_y": hot[1], "nominal_size": NOMINAL}
            if len(frames) > 1:
                m["delay"] = delay
            meta.append(m)
        (d / "metadata.json").write_text(json.dumps(meta, indent=4))
        write_xcursor(OUT / "cursors" / name, frames, hot, delay)
    for base, names in ALIASES.items():
        for n in names:
            if n in C:
                continue
            for sub in ("cursors", "cursors_scalable"):
                link = OUT / sub / n
                if not link.exists():
                    os.symlink(base, link)
    (OUT / "index.theme").write_text("[Icon Theme]\nName=MARTIN OS\nComment=Cursors for the agentic OS\n")
    print(f"cursors ok -> {OUT} ({len(C)} shapes, {sum(len(v) for v in ALIASES.values())} aliases)")


if __name__ == "__main__":
    build()
