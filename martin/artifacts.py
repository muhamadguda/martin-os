"""Artifacts: rich answers MARTIN puts on screen next to the orb.

An artifact is JSON:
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
Remote images are cached locally so the panel loads instantly and pins keep working.
"""

import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
ROOT = HOME / "Martin" / "artifacts"
def _desktop_dir() -> Path:
    """Wherever Plasma's desktop shows files (XDG_DESKTOP_DIR; here it's the home folder)."""
    import subprocess
    try:
        d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=2).stdout.strip()
        if d:
            return Path(d)
    except Exception:
        pass
    return HOME / "Desktop"


DESKTOP = _desktop_dir()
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
    if src.startswith("/") or src.startswith("~"):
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
        raise ValueError("artifact needs at least a title")
    blocks = [b for b in data.get("blocks", []) if isinstance(b, dict) and b.get("type") in BLOCK_TYPES]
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


def add_block(aid: str, block: dict) -> dict:
    art = load(aid)
    if not art:
        raise ValueError(f"no artifact {aid}")
    if block.get("type") not in BLOCK_TYPES:
        raise ValueError(f"unknown block type {block.get('type')!r}")
    art["blocks"].append(_prepare_block(block, ROOT / aid))
    _save(art)
    return art


def update(aid: str, **fields) -> dict:
    art = load(aid)
    if not art:
        raise ValueError(f"no artifact {aid}")
    art.update({k: v for k, v in fields.items() if v is not None})
    _save(art)
    return art


def _save(art: dict):
    (ROOT / f"{art['id']}.json").write_text(json.dumps(art, indent=2))


def load(aid: str) -> dict | None:
    p = ROOT / f"{aid}.json"
    return json.loads(p.read_text()) if p.exists() else None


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


def options_of(art: dict) -> list[dict]:
    for b in art.get("blocks", []):
        if b["type"] == "options":
            return b.get("items", [])
    return []


def pin(art: dict, thumb: str = "") -> Path:
    """Put the artifact on the desktop as an icon that reopens it."""
    DESKTOP.mkdir(exist_ok=True)
    icon = thumb if thumb and Path(thumb).exists() else "view-list-details"
    path = DESKTOP / f"martin-{slug(art['title'])}.desktop"
    path.write_text(
        "[Desktop Entry]\nType=Application\n"
        f"Name={art['title']}\nComment=MARTIN artifact · {art.get('created', '')}\n"
        f"Exec=martin artifact open {art['id']}\nIcon={icon}\nTerminal=false\n")
    path.chmod(0o755)
    return path
