"""Order on the disk: what is big, what is there twice, what nobody needs any more. Nothing is ever deleted for good here.

  martin tidy big ["<folder>"]              the biggest files and folders
  martin tidy twice ["<folder>"]            the same file in more than one place (compared to the last byte)
  martin tidy old ["<folder>"]              not opened or changed for half a year (Downloads, if you name none)
  martin tidy junk                          how much is in temporary files and caches; Windows' own cleanup empties them
  martin tidy sort "<folder>"               into Pictures, Documents, Sound… inside that folder; martin tidy back undoes it
  martin tidy away "<file>" …               to the recycle bin; asks first
"""
from __future__ import annotations

import hashlib
import heapq
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
FILE = HOME / ".local/share/martin/tidy.json"
CLEANUP = "ms-settings:storagesense"
SKIP = {"appdata", "node_modules", ".git", "$recycle.bin", "system volume information", "windows", ".cargo", ".rustup", "target", ".cache"}
KINDS = {"Pictures": "jpg jpeg png gif webp heic svg bmp tif tiff ico raw psd", "Documents": "pdf doc docx odt txt md rtf xls xlsx csv ppt pptx epub pages key", "Sound": "mp3 wav flac ogg m4a aac aiff mid midi", "Video": "mp4 mkv mov avi webm wmv",
         "Archives": "zip rar 7z tar gz xz iso", "Programs": "exe msi msix appx apk", "Code": "py js ts rs html css json xml yml yaml toml ps1 sh bat ipynb"}
KIND = {e: k for k, v in KINDS.items() for e in v.split()}


def walk(root: Path, seconds: float = 40):
    """(path, stat) of the files under a folder. Program folders are left out, links are not followed, and it ends after a while."""
    end, stack = time.monotonic() + seconds, [str(root)]
    while stack and time.monotonic() < end:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    try:
                        if e.is_symlink() or getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400:
                            continue
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in SKIP:
                                stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            yield Path(e.path), e.stat()
                    except OSError:
                        continue
        except OSError:
            continue


def _root(folder: str) -> Path:
    from martin import guardrails
    p = Path(folder).expanduser().resolve() if folder else HOME
    if not p.is_dir():
        raise ValueError("That folder isn't there.")
    if hit := guardrails.check("Read", {"file_path": str(p / "x")}):
        raise ValueError(hit[1])
    return p


def size(n: float) -> str:
    return f"{n / 1e9:.1f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{n / 1e3:.0f} KB"


def big(folder: str = "", n: int = 20) -> dict:
    root = _root(folder)
    top, folders = [], {}
    for p, st in walk(root):
        heapq.heappush(top, (st.st_size, str(p)))
        if len(top) > n:
            heapq.heappop(top)
        rel = p.relative_to(root).parts
        if len(rel) > 1:
            folders[rel[0]] = folders.get(rel[0], 0) + st.st_size
    return {"files": sorted(top, reverse=True), "folders": sorted(((v, str(root / k)) for k, v in folders.items()), reverse=True)[:12]}


def _hash(p: Path, first: bool) -> str:
    h = hashlib.blake2b(digest_size=16)
    with open(p, "rb") as f:
        while block := f.read(65536 if first else 1 << 20):
            h.update(block)
            if first:
                break
    return h.hexdigest()


def twice(folder: str = "", least: int = 200_000) -> list[tuple[int, list[str]]]:
    """[(size, [paths])], most to gain first. The oldest copy is named first. Hard links to the same file are one file."""
    sizes: dict[int, list] = {}
    for p, st in walk(_root(folder)):
        if st.st_size >= least:
            sizes.setdefault(st.st_size, []).append(p)
    out = []
    for n, ps in sizes.items():
        groups: dict[str, list] = {}
        for first in (True, False):
            groups = {}
            for p in ps:
                try:
                    groups.setdefault(_hash(p, first), []).append(p)
                except OSError:
                    continue
            ps = [p for g in groups.values() if len(g) > 1 for p in g]
        for g in groups.values():
            real = {}
            for p in g:
                st = os.stat(p)
                real.setdefault((st.st_dev, st.st_ino) if st.st_ino else str(p), p)
            if len(real) > 1:
                out.append((n, [str(p) for p in sorted(real.values(), key=lambda p: p.stat().st_mtime)]))
    return sorted(out, key=lambda x: -x[0] * (len(x[1]) - 1))


def old(folder: str = "", days: int = 180) -> list[tuple[int, str]]:
    since = time.time() - days * 86400
    return sorted(((st.st_size, str(p)) for p, st in walk(_root(folder or str(HOME / "Downloads"))) if max(st.st_mtime, st.st_atime, st.st_ctime) < since), reverse=True)[:60]


def junk() -> list[tuple[str, int]]:
    """(what, bytes) of temporary files and caches nobody touched for two days. Only counted: emptying them is Windows' job."""
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    out, since = [], time.time() - 2 * 86400
    for name, root in (("Temporary files", local / "Temp"), ("Crash reports", local / "CrashDumps"), ("pip's downloads", local / "pip/cache"), ("npm's downloads", local / "npm-cache")):
        total = 0
        for d, _, names in os.walk(root) if root.is_dir() else []:
            for f in names:
                try:
                    st = os.stat(os.path.join(d, f))
                except OSError:
                    continue
                if max(st.st_mtime, st.st_ctime) < since:
                    total += st.st_size
        if total > 1e6:
            out.append((name, total))
    return out


# ---- the recycle bin ---------------------------------------------------------------------------------------------------
def refuse(p: Path) -> str:
    """Why this must not be thrown away or sorted; empty when it may be."""
    from martin import guardrails
    if p == HOME or p in HOME.parents or HOME not in p.parents:
        return f"I only tidy inside your own folder, and {p} isn't in it."
    if len(p.relative_to(HOME).parts) == 1 and p.is_dir() or p.relative_to(HOME).parts[0].lower() in ("appdata", "martin", ".config", ".local", ".ssh", ".claude"):
        return f"{p.name} is too important for that."
    hit = guardrails.check("Write", {"file_path": str(p)})
    return hit[1] if hit else ""


def away(paths: list[str]) -> str:
    """To the recycle bin, where Windows can bring it back from. The gate asks before every one of these."""
    import ctypes
    from ctypes import wintypes

    class OP(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("func", wintypes.UINT), ("src", ctypes.c_void_p), ("dst", ctypes.c_void_p), ("flags", ctypes.c_uint16), ("aborted", wintypes.BOOL), ("map", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]
    ps = [Path(p).expanduser().resolve() for p in paths]
    for p in ps:
        if not p.exists():
            raise ValueError(f"{p.name} isn't there.")
        if why := refuse(p):
            raise ValueError(why)
    buf = ctypes.create_unicode_buffer("\0".join(map(str, ps)) + "\0\0")
    # Undo allowed (0x40): with it Windows uses the bin. 0x4000 has it ask when something would not fit there.
    op = OP(None, 3, ctypes.cast(buf, ctypes.c_void_p), None, 0x40 | 0x4000, False, None, None)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.aborted:
        raise ValueError("Windows didn't move it; perhaps it is open somewhere.")
    return f"{ps[0].name if len(ps) == 1 else f'{len(ps)} files'} went to the recycle bin."


# ---- sorting, with a way back -------------------------------------------------------------------------------------------
def _moves() -> list:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _keep(all_: list):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(all_[-20:], ensure_ascii=False), encoding="utf-8")


def sort(folder: str) -> str:
    root = _root(folder)
    if root == HOME or root in HOME.parents or HOME not in root.parents:
        raise ValueError("Name a folder inside your own one, such as Downloads.")
    done = []
    try:
        for p in sorted(root.iterdir()):
            kind = KIND.get(p.suffix.lower().lstrip("."))
            if not p.is_file() or not kind or p.name.startswith(".") or time.time() - p.stat().st_mtime < 60:
                continue
            to, n = root / kind / p.name, 1
            while to.exists():
                n += 1
                to = root / kind / f"{p.stem} ({n}){p.suffix}"
            to.parent.mkdir(exist_ok=True)
            try:
                p.rename(to)
            except OSError:                          # open somewhere
                continue
            done.append([str(p), str(to)])
    finally:
        if done:
            _keep(_moves() + [{"at": time.time(), "folder": str(root), "moves": done}])
    kinds = {}
    for _, to in done:
        kinds[Path(to).parent.name] = kinds.get(Path(to).parent.name, 0) + 1
    return "Sorted: " + ", ".join(f"{n} into {k}" for k, n in kinds.items()) + "." if done else "There was nothing to sort."


def back() -> str:
    all_ = _moves()
    if not all_:
        raise ValueError("There is nothing to undo.")
    last, n = all_.pop(), 0
    for a, b in last["moves"]:
        if Path(b).exists() and not Path(a).exists():
            Path(b).rename(a)
            n += 1
    _keep(all_)
    return f"{n} files are back where they were."


# ---- MARTIN ------------------------------------------------------------------------------------------------------------
_found = {"at": 0.0, "big": [], "twice": [], "old": [], "junk": []}


def _look() -> str:
    _found.update(big=big(n=10)["files"], twice=twice()[:12], old=old()[:10], junk=junk(), at=time.time())
    return f"{size(sum(x[1] for x in _found['junk']))} of junk, {len(_found['twice'])} files that are there twice."


def page(m):
    from martin import care
    d = shutil.disk_usage(HOME)
    where = lambda p, s: f"{size(s)} · {Path(p).parent}"
    show, bin_ = {"id": "show", "label": "Show"}, {"id": "away", "label": "To the bin", "sure": True}
    rows = [{"id": "look", "group": "Disk", "glyph": "disk", "title": f"{size(d.free)} free of {size(d.total)}", "text": "Looking…" if care._busy["what"] == "Looking through your files" else "", "meter": d.used / d.total, "at": _found["at"], "actions": [{"id": "look", "label": "Look"}]}]
    if _found["junk"]:
        rows.append({"id": "junk", "group": "Disk", "glyph": "leaf", "title": f"{size(sum(x[1] for x in _found['junk']))} of junk", "text": ", ".join(f"{n} {size(s)}" for n, s in _found["junk"]), "actions": [{"id": "cleanup", "label": "Clean up"}]})
    rows += [{"id": "t:" + ps[-1], "group": "There twice", "glyph": "file", "title": Path(ps[-1]).name, "text": f"{size(n)} · {len(ps)} copies · also in {Path(ps[0]).parent}", "actions": [bin_, show]} for n, ps in _found["twice"]]
    rows += [{"id": "o:" + p, "group": "Not used for half a year", "glyph": "clock", "title": Path(p).name, "text": where(p, s), "actions": [bin_, show]} for s, p in _found["old"]]
    rows += [{"id": "b:" + p, "group": "The biggest files", "glyph": "file", "title": Path(p).name, "text": where(p, s), "actions": [show]} for s, p in _found["big"]]
    if last := _moves()[-1:]:
        rows.append({"id": "back", "group": "Sorted", "glyph": "folder", "title": f"Sorted {Path(last[0]['folder']).name}", "text": f"{len(last[0]['moves'])} files", "at": last[0]["at"], "actions": [{"id": "back", "label": "Undo"}]})
    return {"title": "Files and space", "glyph": "disk", "text": f"{size(d.free)} free", "rows": rows}


def press(m, row, action):
    from martin import care
    if action == "look":
        return care._behind(m, "Looking through your files", _look)
    if action == "back":
        return back()
    if action == "cleanup":
        os.startfile(CLEANUP)                        # Windows shows what it would remove, and asks
        return ""
    p = row.split(":", 1)[1]
    if action == "show":
        subprocess.Popen(["explorer", "/select,", p])
        return ""
    said = away([p])
    _found["twice"] = [x for x in _found["twice"] if p not in x[1]]
    _found["old"] = [x for x in _found["old"] if x[1] != p]
    return said


def cli(rest):
    act, rest = (rest[0] if rest else ""), list(rest[1:])
    try:
        if act == "big":
            b = big(" ".join(rest))
            print("\n".join(["Folders:"] + [f"  {size(s)}  {p}" for s, p in b["folders"]] + ["Files:"] + [f"  {size(s)}  {p}" for s, p in b["files"]]))
        elif act == "twice":
            print("\n".join(f"{size(n)} x{len(ps)}\n  " + "\n  ".join(ps) for n, ps in twice(" ".join(rest))[:40]) or "Nothing is there twice.")
        elif act == "old":
            print("\n".join(f"{size(s)}  {p}" for s, p in old(" ".join(rest))) or "Nothing that old.")
        elif act == "junk":
            print("\n".join(f"{size(s)}  {n}" for n, s in junk()) or "Hardly any junk.")
            print(f"Windows' own cleanup empties these: {CLEANUP}")
        elif act == "sort" and rest:
            print(sort(" ".join(rest)))
        elif act == "back":
            print(back())
        elif act == "away" and rest:
            print(away(rest))
        else:
            print(__doc__.strip())
            return 2
    except (ValueError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
