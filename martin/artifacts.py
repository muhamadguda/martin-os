"""Martifacts: what MARTIN puts on screen while it works, next to the orb.

The code and the messages still say "artifact"; the user only ever sees "Martifact".
A Martifact is JSON:
{
  "title": "Three quiet mechanical keyboards",
  "subtitle": "From 4 reviews · 28 Sep 2026",          (optional)
  "blocks": [
    {"type": "text",    "text": "**Markdown** paragraph(s)"},
    {"type": "image",   "src": "https://… or /path", "caption": "…"},
    {"type": "gallery", "images": [{"src": "…", "caption": "…"}]},
    {"type": "chart",   "kind": "bar|line", "title": "…", "unit": "$",
                        "labels": ["A","B"], "series": [{"name": "Price", "values": [1,2]}]},
    {"type": "table",   "columns": ["Model","Price"], "rows": [["X","$99"]]},
    {"type": "options", "prompt": "Which one?", "items": [
                        {"title": "…", "subtitle": "…", "image": "…", "detail": "…"}]},
    {"type": "sources", "items": [{"title": "…", "url": "https://…"}]}
  ]
}
Any block can carry a "key": `martin martifact set` then replaces it in place, and `point` lets a chart grow.
A chart, stats or progress block with a "feed" updates itself while it is on screen: see feeds.py.
A chart may say "max" (and "min") when its scale is known.
Remote images are cached locally so the panel loads instantly and pins keep working.
"""

import contextlib
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

from martin import feeds
from martin.host import WINDOWS, fcntl

HOME = Path.home()
ROOT = HOME / "Martin" / "artifacts"
def _desktop_dir() -> Path:
    """Wherever Plasma's desktop shows files (XDG_DESKTOP_DIR; here it's the home folder)."""
    import subprocess
    if WINDOWS:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)      # follows OneDrive's redirect
        return Path(buf.value) if buf.value else HOME / "Desktop"
    try:
        d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=2).stdout.strip()
        if d:
            return Path(d)
    except Exception:
        pass
    return HOME / "Desktop"


DESKTOP = _desktop_dir()
SHELF = "martifacts"
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
BLOCK_TYPES = {"text", "image", "gallery", "chart", "table", "options", "sources", "stats", "callout",
               "steps", "checklist", "list", "timeline", "code", "quote", "keyvalue",
               "hero", "progress", "timer", "media", "profile"}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "artifact"


def _cache_image(src: str, folder: Path) -> str:
    """Return a file:// URL for an image, downloading remote ones once."""
    if not src:
        return ""
    if src.startswith("file://"):
        return src
    if src.startswith(("/", "~")) or Path(src).is_absolute():
        p = Path(src).expanduser()
        return p.as_uri() if p.exists() else ""
    if not src.startswith(("http://", "https://")):
        return ""
    folder.mkdir(parents=True, exist_ok=True)
    ext = Path(src.split("?")[0]).suffix.lower()
    ext = ext if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif") else ".img"
    dest = folder / (hashlib.sha1(src.encode()).hexdigest()[:16] + ext)
    if not dest.exists():
        try:
            req = urllib.request.Request(src, headers={"User-Agent": UA, "Referer": src})
            with urllib.request.urlopen(req, timeout=12) as r, open(dest, "wb") as f:
                f.write(r.read(15_000_000))
        except Exception:
            return src            # let the UI try the remote URL itself
    return dest.as_uri()


def prepare(data: dict) -> dict:
    """Validate, give it an id, cache images, save it. Returns the stored artifact."""
    if not isinstance(data, dict) or not data.get("title"):
        raise ValueError("a Martifact needs at least a title")
    blocks = [b for b in data.get("blocks", []) if isinstance(b, dict) and b.get("type") in BLOCK_TYPES]
    for b in blocks:
        feeds.check(b)
    aid = data.get("id") or f"{time.strftime('%Y%m%d-%H%M%S')}-{slug(data['title'])}"
    folder = ROOT / aid
    folder.mkdir(parents=True, exist_ok=True)
    for b in blocks:
        if b["type"] == "image":
            b["src"] = _cache_image(b.get("src", ""), folder)
        elif b["type"] == "gallery":
            for im in b.get("images", []):
                im["src"] = _cache_image(im.get("src", ""), folder)
        elif b["type"] == "options":
            for it in b.get("items", []):
                if it.get("image"):
                    it["image"] = _cache_image(it["image"], folder)
    art = {"id": aid, "title": data["title"], "subtitle": data.get("subtitle", ""),
           "created": time.strftime("%Y-%m-%d %H:%M"), "blocks": blocks,
           "live": bool(data.get("live")), "status": data.get("status", ""),
           "mission": str(data.get("mission") or "")[:100], "jobId": str(data.get("jobId") or "")[:100]}
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / f"{aid}.json").write_text(json.dumps(art, indent=2))
    return art


def _prepare_block(b: dict, folder: Path) -> dict:
    if b.get("type") == "image":
        b["src"] = _cache_image(b.get("src", ""), folder)
    elif b.get("type") in ("gallery",):
        for im in b.get("images", []):
            im["src"] = _cache_image(im.get("src", ""), folder)
    elif b.get("type") in ("options", "list", "steps", "hero", "media", "profile"):
        for key in ("image", "src"):
            if b.get(key):
                b[key] = _cache_image(b[key], folder)
        for it in b.get("items", []) if isinstance(b.get("items"), list) else []:
            if isinstance(it, dict) and it.get("image"):
                it["image"] = _cache_image(it["image"], folder)
    return b


def new(title: str, subtitle: str = "", status: str = "") -> dict:
    """A live artifact: shown at once, then filled block by block (see add_block)."""
    return prepare({"title": title, "subtitle": subtitle, "status": status or "Working on it…",
                    "live": True, "blocks": []})


@contextlib.contextmanager
def _changing(aid: str):
    """The saved Martifact, to be changed by one process at a time: helpers fill the same one side by side."""
    if not (ROOT / f"{aid}.json").exists():
        raise ValueError(f"no Martifact {aid}")
    (ROOT / aid).mkdir(exist_ok=True)
    with open(ROOT / aid / ".lock", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        art = load(aid)
        yield art
        _save(art)


def add_block(aid: str, block: dict) -> dict:
    if not isinstance(block, dict):
        raise ValueError("a block is a JSON object")
    if block.get("type") not in BLOCK_TYPES:
        raise ValueError(f"unknown block type {block.get('type')!r}")
    feeds.check(block)
    block = _prepare_block(block, ROOT / aid)          # may download pictures: not while others wait
    with _changing(aid) as art:
        at = _keyed(art, block.get("key"))
        if at is None:
            art["blocks"].append(block)
        else:
            art["blocks"][at] = block
    return art


def _keyed(art: dict, key) -> int | None:
    return next((i for i, b in enumerate(art["blocks"]) if key and b.get("key") == key), None)


def add_point(aid: str, key: str, label: str, values: list) -> dict:
    """One more point on a chart: a value for each of its series, in their order."""
    with _changing(aid) as art:
        at = _keyed(art, key)
        if at is None or art["blocks"][at]["type"] != "chart":
            raise ValueError(f"no chart {key!r} in Martifact {aid}")
        b = art["blocks"][at]
        names = [s.get("name") or "" for s in b.get("series", [])]
        names += [f"Series {i + 1}" if i else str(b.get("title") or key) for i in range(len(names), len(values))]
        art["blocks"][at] = feeds.add_point(b, label, dict(zip(names, map(feeds.number, values))), 240)
    return art


def update(aid: str, **fields) -> dict:
    with _changing(aid) as art:
        art.update({k: v for k, v in fields.items() if v is not None})
    return art


def _save(art: dict):
    (ROOT / f"{art['id']}.json").write_text(json.dumps(art, indent=2))


def load(aid: str) -> dict | None:
    p = ROOT / f"{aid}.json"
    for wait in (0.02, 0.05, 0.1, None):
        try:
            return json.loads(p.read_text()) if p.exists() else None
        except ValueError:                             # caught while somebody writes it
            if wait is None:
                raise
            time.sleep(wait)


def latest() -> dict | None:
    files = sorted(ROOT.glob("*.json"), key=lambda p: p.stat().st_mtime)
    return json.loads(files[-1].read_text()) if files else None


def listing(n=15) -> list[dict]:
    files = sorted(ROOT.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    out = []
    for f in files:
        a = json.loads(f.read_text())
        out.append({"id": a["id"], "title": a["title"], "created": a.get("created", "")})
    return out


def shelf(n=9) -> dict | None:
    """The latest Martifacts to pick one from; choosing it opens it again (daemon.choose)."""
    items = [{"title": a["title"], "subtitle": a["created"], "open": a["id"]} for a in listing(n)]
    return {"id": SHELF, "title": "Your Martifacts", "subtitle": "Pick one to open it again", "created": "", "live": False, "status": "",
            "blocks": [{"type": "options", "prompt": "", "items": items}]} if items else None


def options_of(art: dict) -> list[dict]:
    for b in art.get("blocks", []):
        if b["type"] == "options":
            return b.get("items", [])
    return []


def pin(art: dict, thumb: str = "") -> Path:
    """Put the artifact on the desktop as an icon that reopens it."""
    DESKTOP.mkdir(exist_ok=True)
    if WINDOWS:
        import win32com.client
        path = DESKTOP / f"{re.sub(r'[<>:\"/|?*\\\\]', '', art['title'])[:80].strip() or 'MARTIN'}.lnk"
        link = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(path))
        link.TargetPath = str(HOME / ".local/bin/martin.exe")
        link.Arguments = f"artifact open {art['id']}"
        link.Description = "Martifact"
        link.WindowStyle = 7                        # its console stays out of the way
        link.Save()
        return path
    icon = thumb if thumb and Path(thumb).exists() else "view-list-details"
    path = DESKTOP / f"martin-{slug(art['title'])}.desktop"
    path.write_text(
        "[Desktop Entry]\nType=Application\n"
        f"Name={art['title']}\nComment=Martifact · {art.get('created', '')}\n"
        f"Exec=martin artifact open {art['id']}\nIcon={icon}\nTerminal=false\n")
    path.chmod(0o755)
    return path
