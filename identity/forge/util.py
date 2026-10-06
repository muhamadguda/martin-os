"""Shared helpers for the theme forge."""
import gzip
from pathlib import Path

ID = Path(__file__).resolve().parent.parent          # identity/
THEMES_DIR = ID / "themes"


def out_dir(t, *parts):
    p = THEMES_DIR / t["id"]
    for x in parts:
        p = p / x
    p.mkdir(parents=True, exist_ok=True)
    return p


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexc(r, g, b):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def csv(h):
    return ",".join(str(v) for v in rgb(h))


def mix(a, b, t):
    """a -> b by t (0..1)."""
    A, B = rgb(a), rgb(b)
    return hexc(*(A[i] + (B[i] - A[i]) * t for i in range(3)))


def lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def qcolor(h, a=1.0):
    r, g, b = rgb(h)
    return f"Qt.rgba({r / 255:.4f}, {g / 255:.4f}, {b / 255:.4f}, {a:.3f})"


def write_svgz(path, svg):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(str(path), "wb", compresslevel=9) as f:
        f.write(svg.encode())
