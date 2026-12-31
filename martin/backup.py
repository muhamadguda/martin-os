"""Backups that are tested by bringing files back from them.

  martin backup to "<drive or folder>"           where they go: another disk is best
  martin backup add "<folder>" | leave "<folder>" what is in them (Documents, Pictures, Desktop and MARTIN's memory to begin with)
  martin backup now | list | test                 test brings files back into a temporary folder and compares every byte
  martin backup github | github off               MARTIN's own data (~/Martin) goes to its private GitHub repository, once a day from then on
  martin backup restore "<file or folder>" [--when 2027-01-10] [--into "<folder>"]

Every backup holds all files as they were, but only new contents take room. It runs once a day when the disk is there, and is
tested once a week. A restored file never replaces one that is there: it gets a name of its own beside it. Old backups stay.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from datetime import datetime
from pathlib import Path

HOME = Path.home()
FILE = HOME / ".local/share/martin/backup.json"
NAME = "MARTIN backup"
SKIP = {"node_modules", ".git", "target", "__pycache__", ".cache", ".venv", "venv", "$recycle.bin"}
PACKED = {".jpg", ".jpeg", ".png", ".mp4", ".mkv", ".mp3", ".zip", ".7z", ".rar", ".gz", ".flac", ".docx", ".xlsx", ".pptx", ".webp", ".m4a"}
IN_CLOUD = 0x401000                                  # attributes of a file that is only in the cloud: reading would download it


def load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(**k):
    d = {**load(), **k}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def folders() -> list[str]:
    return load().get("folders") or [str(p) for p in (HOME / "Documents", HOME / "Pictures", HOME / "Desktop", HOME / "Martin/memory") if p.is_dir()]


def store() -> Path:
    to = load().get("to")
    if not to:
        raise ValueError("Say first where backups should go, for example: martin backup to \"E:/\"")
    p = Path(to)
    if not p.exists():
        raise ValueError(f"{to} isn't there. Is the disk plugged in?")
    return p


def set_place(to: str) -> str:
    p = Path(to[0] + ":/") if len(to) <= 3 and to[1:2] == ":" else Path(to).expanduser()
    if not p.is_dir():
        raise ValueError("That place isn't there.")
    p = p / NAME
    for f in folders():
        if Path(f) in p.parents:
            raise ValueError(f"That is inside {f}, which is backed up itself.")
    (p / "store").mkdir(parents=True, exist_ok=True)
    (p / "list").mkdir(exist_ok=True)
    (p / "Read me.txt").write_text("Backups made by MARTIN. list/ says which files there were at each time, store/ holds their contents (zlib, named by SHA-256).\n", encoding="utf-8")
    _save(to=str(p))
    same = bool(p.drive) and p.drive.lower() == HOME.drive.lower()
    return f"Backups go to {p}." + (" That is the same disk as your files, so it helps against mistakes, not against a broken disk." if same else "")


# ---- keeping -----------------------------------------------------------------------------------------------------------
def _blob(root: Path, sha: str) -> Path:
    return root / "store" / sha[:2] / sha[2:]


def _keep(root: Path, p: Path) -> tuple[str, int]:
    """Put a file's contents in the store, unless they are there. (sha256, new bytes)"""
    h, tmp = hashlib.sha256(), root / "store" / f"new-{os.getpid()}"
    pack = zlib.compressobj(0 if p.suffix.lower() in PACKED else 5)
    with open(p, "rb") as f, open(tmp, "wb") as out:
        while block := f.read(1 << 20):
            h.update(block)
            out.write(pack.compress(block))
        out.write(pack.flush())
        out.flush()
        os.fsync(out.fileno())
    to, n = _blob(root, h.hexdigest()), tmp.stat().st_size
    new = not to.exists()
    to.parent.mkdir(exist_ok=True)
    tmp.replace(to)                                  # the same contents again: this also mends a damaged one
    return h.hexdigest(), n if new else 0


def lists(root: Path) -> list[Path]:
    return sorted((root / "list").glob("*.json"))


def _files(p: Path) -> dict:
    return json.loads(zlib.decompress(p.read_bytes()))["files"]


def now() -> str:
    root = store()
    before = _files(lists(root)[-1]) if lists(root) else {}
    damaged = set(load().get("bad", []))
    files, new, missed = {}, 0, []
    if shutil.disk_usage(root).free < 1e9:
        raise ValueError(f"There is hardly any room left at {root}.")
    for folder in folders():
        for d, dirs, names in os.walk(folder):
            dirs[:] = [x for x in dirs if x.lower() not in SKIP and not os.path.islink(os.path.join(d, x))]
            for n in names:
                p = Path(d) / n
                try:
                    st = p.stat()
                    if getattr(st, "st_file_attributes", 0) & IN_CLOUD or p.is_symlink():
                        continue
                    old = before.get(str(p))
                    if old and old[1:] == [st.st_size, st.st_mtime_ns] and str(p) not in damaged and _blob(root, old[0]).exists():
                        files[str(p)] = old
                        continue
                    sha, size = _keep(root, p)
                    new += size
                    files[str(p)] = [sha, st.st_size, st.st_mtime_ns]
                except OSError:
                    missed.append(str(p))
                    if not root.exists():
                        raise ValueError("The disk went away in the middle. The last backup is still whole.")
    if not files:
        raise ValueError("There was nothing to back up.")
    name = root / "list" / f"{datetime.now():%Y-%m-%d %H.%M.%S}.json"
    tmp = name.with_suffix(".tmp")
    tmp.write_bytes(zlib.compress(json.dumps({"at": time.time(), "files": files}, ensure_ascii=False).encode()))
    tmp.replace(name)
    from martin.tidy import size as words
    _save(last=time.time(), count=len(files), missed=missed[:20], bad=[])
    return f"Backed up {len(files)} files, {words(new)} of it new." + (f" {len(missed)} were open and are missing, such as {Path(missed[0]).name}." if missed else "")


# ---- GitHub ------------------------------------------------------------------------------------------------------------
KEYS = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY|\bsk-ant-[\w-]{20}|\bsk-(?:proj-)?[A-Za-z0-9]{32}|\b(?:ghp|gho|ghs|github_pat)_\w{20}"
                  rb"|\bAKIA[A-Z0-9]{16}\b|\bAIza[\w-]{35}\b|\bxox[abp]-[\w-]{10}|\bhf_[A-Za-z]{30}|\b\d{8,10}:AA[\w-]{33}\b")


class Away(ValueError):
    """GitHub can't be asked right now."""


def _run(*a):
    return subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, stdin=subprocess.DEVNULL,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, creationflags=0x08000000 if sys.platform == "win32" else 0)


def _public(repo: str) -> bool:
    r = _run("gh", "repo", "view", repo, "--json", "visibility", "-q", ".visibility")
    if r.returncode:
        raise Away("GitHub can't be reached, or this PC isn't signed in there.")
    return r.stdout.strip() != "PRIVATE"


def github() -> str:
    """~/Martin to the repository it belongs to: only while that is private, and only without keys in it."""
    root = HOME / "Martin"
    git = lambda *a: _run("git", "-C", str(root), *a)
    repo = re.search(r"github\.com[/:]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", git("remote", "get-url", "origin").stdout.strip())
    if not repo:
        raise ValueError("MARTIN's data has no GitHub repository yet.")
    if _public(repo[1]):
        raise ValueError(f"{repo[1]} isn't private, so nothing was sent there.")
    git("add", "-A")
    changed = [x for x in git("diff", "--cached", "--name-only", "--diff-filter=d", "-z").stdout.split("\0") if x]
    for x in changed:
        p = root / x
        if p.is_file() and (p.stat().st_size > 95_000_000 or KEYS.search(p.read_bytes())):       # GitHub refuses 100 MB
            raise ValueError(f"{x} is too big for GitHub or has a key in it, so nothing was sent.")
    if git("diff", "--cached", "--quiet").returncode:
        name, mail = (git("log", "-1", "--format=%an%n%ae").stdout.splitlines() + ["MARTIN", "martin@localhost"])[:2]
        r = git("-c", f"user.name={name}", "-c", f"user.email={mail}", "commit", "-q", "-m", f"MARTIN data and memory, {datetime.now():%Y-%m-%d}")
        if r.returncode:
            raise ValueError("The backup couldn't be written: " + r.stderr.strip()[-200:])
    r = git("push", "-q", "origin", "HEAD")
    if r.returncode:
        raise Away("GitHub didn't take the backup: " + r.stderr.strip()[-200:])
    _save(github=True, github_last=time.time())
    return f"MARTIN's data is on GitHub, in the private {repo[1]}. {len(changed)} files were new or changed."


def _daily_github(m, d, t, away):
    if not d.get("github") or t - d.get("github_last", 0) < (22 if away else 36) * 3600 or t - d.get("github_tried", 0) < 3600:
        return
    _save(github_tried=t)
    try:
        m.log({"event": "backup", "said": github()})
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        if not isinstance(e, Away) or t - d.get("github_last", t) > 7 * 86400:
            m.heartbeat.alert("backup-github", "MARTIN's data didn't go to GitHub", str(e), cool=86400)


# ---- bringing back ----------------------------------------------------------------------------------------------------
def _bring(root: Path, entry: list, to: Path):
    """Write one file and compare it on the way. ValueError, and no file, when it isn't what was kept."""
    h, un, part = hashlib.sha256(), zlib.decompressobj(), to.with_name(to.name + ".part")
    to.parent.mkdir(parents=True, exist_ok=True)
    bad = ""
    try:
        with open(_blob(root, entry[0]), "rb") as f, open(part, "wb") as out:
            while block := f.read(1 << 20):
                data = un.decompress(block)
                h.update(data)
                out.write(data)
            data = un.flush()
            h.update(data)
            out.write(data)
    except (OSError, zlib.error) as e:
        bad = str(e)
    if bad or h.hexdigest() != entry[0]:
        part.unlink(missing_ok=True)
        raise ValueError("damaged")
    os.utime(part, ns=(entry[2], entry[2]))
    part.rename(to)


def pick(root: Path, when: str = "") -> Path:
    ls = [x for x in lists(root) if not when or x.stem[:len(when)] <= when]
    if not ls:
        raise ValueError("There is no backup from then." if when else "There is no backup yet.")
    return ls[-1]


def restore(what: str, when: str = "", into: str = "") -> str:
    root = store()
    src = pick(root, when)
    files = _files(src)
    w = str(Path(what).expanduser()).lower().rstrip("\\/")
    hits = {k: v for k, v in files.items() if k.lower() == w or k.lower().startswith(w + os.sep)} or {k: v for k, v in files.items() if Path(k).name.lower() == what.lower()}
    if not hits:
        raise ValueError("That isn't in this backup.")
    n, bad, last = 0, [], None
    base = Path(os.path.commonpath([str(Path(k).parent) for k in hits]))
    for k, e in hits.items():
        first = to = Path(into).expanduser() / Path(k).relative_to(base) if into else Path(k)
        i = 1
        while to.exists():
            to = first.with_name(f"{first.stem} (from {src.stem[:10]}{f', {i}' if i > 1 else ''}){first.suffix}")
            i += 1
        try:
            _bring(root, e, to)
            n, last = n + 1, to
        except ValueError:
            bad.append(Path(k).name)
    if not n:
        raise ValueError(f"It is damaged in this backup: {', '.join(bad[:4])}. Try an older one.")
    return (f"{last.name} is back in {last.parent}." if n == 1 else f"{n} files are back.") + (f" {len(bad)} were damaged: {', '.join(bad[:4])}." if bad else "")


def test(most: int = 40, most_bytes: int = 300 << 20) -> str:
    """Bring back a sample from the last backup, the newest files among it, and compare it. Says exactly what it covered."""
    root = store()
    src = pick(root)
    files = _files(src)
    bad = [k for k, e in files.items() if not _blob(root, e[0]).exists()]
    order = sorted(files, key=lambda k: -files[k][2])[:most // 2]
    rest = [k for k in files if k not in set(order)]
    order += random.sample(rest, min(len(rest), most - len(order)))
    n = size = 0
    with tempfile.TemporaryDirectory(prefix="martin-backup-test-") as tmp:
        for i, k in enumerate(order):
            if k in bad or size + files[k][1] > most_bytes:
                continue
            try:
                _bring(root, files[k], Path(tmp) / str(i))
                n, size = n + 1, size + files[k][1]
            except ValueError:
                bad.append(k)
    _save(tested=time.time(), bad=bad[:500], sample=n)
    if bad:
        raise ValueError(f"{len(bad)} files in the backup are damaged or missing, such as {Path(bad[0]).name}. The next backup stores them again.")
    return f"The backup of {src.stem[:16].replace('.', ':')} is good: {n} of {len(files)} files were brought back and compared, and nothing is missing."


# ---- MARTIN ------------------------------------------------------------------------------------------------------------
def tick(m):
    from martin import host
    d, t = load(), time.time()
    _daily_github(m, d, t, host.idle() >= 120)
    if not d.get("to"):
        return
    try:
        store()
    except ValueError:
        if t - d.get("last", t) > 7 * 86400:
            m.heartbeat.alert("backup-old", "No backup for a week", f"{d['to']} isn't there. Plug the disk in and I'll take care of it.", cool=3 * 86400)
        return
    away = host.idle() >= 120
    try:
        if t - d.get("last", 0) > (22 if away else 36) * 3600 and t - d.get("tried", 0) > 3600:
            _save(tried=t)
            m.log({"event": "backup", "said": now()})
        elif away and d.get("last") and t - d.get("tested", 0) > 7 * 86400:
            m.log({"event": "backup-test", "said": test()})
    except (ValueError, OSError) as e:
        m.heartbeat.alert("backup-bad", "Something is wrong with the backup", str(e), cool=86400, speak=f"Something is wrong with the backup. {e}")


def page(m):
    d = load()
    hub = [{"id": "github", "group": "MARTIN's own data", "glyph": "globe", "title": "In your private GitHub repository", "text": "Every day", "at": d.get("github_last", 0),
            "actions": [{"id": "github", "label": "Back up"}]}] if d.get("github") else []
    if not d.get("to"):
        return {"title": "Backup", "glyph": "disk", "text": "Only MARTIN's data" if hub else "Not set up", "rows": hub, "ask": "Where should backups go? A drive like E:", "empty": "Name a disk, and your files are kept there every day and tested every week"}
    rows = [{"id": "now", "group": "Backup", "glyph": "disk", "title": f"{d.get('count', 0)} files at {d['to']}", "text": "" if d.get("last") else "Not yet", "at": d.get("last", 0), "actions": [{"id": "now", "label": "Back up"}]},
            {"id": "test", "group": "Backup", "glyph": "warn" if d.get("bad") else "check", "title": "The last test found damage" if d.get("bad") else f"{d['sample']} files brought back and compared" if d.get("tested") else "Not tested yet", "text": "", "at": d.get("tested", 0), "actions": [{"id": "test", "label": "Test"}]}]
    rows += hub + [{"id": "f:" + f, "group": "What is in it", "glyph": "folder", "title": Path(f).name, "text": f, "actions": [{"id": "leave", "label": "Leave out", "sure": True}]} for f in folders()]
    return {"title": "Backup", "glyph": "disk", "text": "Damaged" if d.get("bad") else "Tested" if d.get("tested") else "", "rows": rows, "ask": "Another folder to keep"}


def folder(what: str, on: bool) -> str:
    fs = folders()
    if on:
        p = Path(what).expanduser().resolve()
        if not p.is_dir():
            raise ValueError("That folder isn't there.")
        if load().get("to") and p in Path(load()["to"]).parents:
            raise ValueError("The backup itself is in there.")
        fs = fs + [str(p)] if str(p) not in fs else fs
    else:
        hit = [f for f in fs if f.lower() == str(Path(what).expanduser()).lower() or Path(f).name.lower() == what.lower()]
        if len(hit) != 1:
            raise ValueError("That folder isn't in the backup.")
        if len(fs) == 1:
            raise ValueError("Then nothing would be left in the backup.")
        fs = [f for f in fs if f != hit[0]]
    _save(folders=fs)
    return "In the backup: " + ", ".join(Path(f).name for f in fs) + "."


def press(m, row, action):
    from martin import care
    if action == "github":
        return care._behind(m, "Backing up to GitHub", github)
    if action in ("now", "test"):
        return care._behind(m, "Backing up" if action == "now" else "Testing the backup", now if action == "now" else test)
    return folder(row.split(":", 1)[1], False)


def say(m, text):
    return folder(text, True) if load().get("to") else set_place(text)


def cli(rest):
    from martin.notes import _opt
    rest = list(rest)
    act = rest.pop(0) if rest else ""
    try:
        if act == "to" and rest:
            print(set_place(" ".join(rest)))
        elif act in ("add", "leave") and rest:
            print(folder(" ".join(rest), act == "add"))
        elif act == "github":
            print(github() if rest != ["off"] else _save(github=False) or "MARTIN's data no longer goes to GitHub. What is there stays.")
        elif act == "now":
            print(now())
        elif act == "test":
            print(test())
        elif act == "list":
            print("\n".join(x.stem for x in lists(store())) or "No backup yet.")
        elif act == "restore" and rest:
            when, into = _opt(rest, "--when"), _opt(rest, "--into")
            print(restore(" ".join(rest), when, into))
        else:
            print(__doc__.strip())
            return 2
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
