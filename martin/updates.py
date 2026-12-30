"""Newer versions of MARTIN, from the place his files came from. He says when there is one and changes nothing by himself.

  martin update               is there a newer one, and what is new in it
  martin update now           take it, test it, and go back to this one if it doesn't pass
  martin update back          return to the version before the last update
  martin update auto on|off   take updates by himself when nobody is at the PC (off to begin with)

Changes of your own in his folder are never overwritten: with those there, he leaves the update alone. Smooth comes
from the same repository, as the smooth.exe of its newest release; its Update button asks him to update as well.
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from martin import store

SRC = Path(__file__).resolve().parents[1]
FILE = Path.home() / ".local/share/martin/update.json"
NEEDS = "requirements-windows.txt" if sys.platform == "win32" else "requirements.txt"
TESTS = ("gate", "limits")


def load() -> dict:
    return {"auto": False, "looked": "", "new": [], "to": "", "told": "", "before": "", "failed": "", **store.load(FILE, {})}


def _save(**k):
    store.save(FILE, {**load(), **k})


def git(*a, timeout=60) -> str:
    # GIT_TERMINAL_PROMPT: without a stored sign-in it fails instead of waiting for one
    import os
    r = subprocess.run(["git", "-C", str(SRC), *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}, creationflags=0x08000000 if sys.platform == "win32" else 0)
    if r.returncode:
        raise ValueError((r.stderr.strip().splitlines() or ["git failed"])[-1])
    return r.stdout.strip()


def look() -> dict:
    if not (SRC / ".git").exists():
        raise ValueError("My files didn't come through git, so I can't look for updates. Get a newer copy and run its installer.")
    try:
        up = git("rev-parse", "--abbrev-ref", "@{u}")
    except ValueError:
        raise ValueError("This copy follows no other one, so there is nothing to update from.")
    git("fetch", "--quiet", timeout=120)
    new = git("log", "--format=%s", "HEAD..@{u}").splitlines()
    _save(looked=f"{date.today()}", new=new[:30], to=git("rev-parse", "@{u}"), more=max(0, len(new) - 30))
    return {**load(), "from": up}


def blocked() -> str:
    """Why not now, in words; "" when it can go ahead."""
    if git("status", "--porcelain"):
        return "There are changes in my folder that aren't committed. I leave them, and the update, alone."
    if git("log", "--format=%h", "@{u}..HEAD"):
        return "This copy has commits of its own that aren't in the other one. Bring them together first."
    return ""


def passes() -> str:
    """The new version must at least load and keep its safety tests; "" when it does."""
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", "import martin.daemon, martin.cli\nfrom martin import abilities\n[abilities.module(n) for n in abilities.ALL]"], cwd=SRC, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    if r.returncode:
        return (r.stderr.strip().splitlines() or ["it doesn't load"])[-1]
    for t in TESTS:
        f = SRC / "tests" / f"{t}_check.py"
        if f.exists() and (r := subprocess.run([sys.executable, "-X", "utf8", str(f)], cwd=SRC, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)).returncode:
            return f"its {t} test fails: {((r.stderr or r.stdout).strip().splitlines() or ['?'])[-1]}"
    return ""


def _packages(a: str, b: str):
    if git("diff", "--name-only", a, b, "--", NEEDS):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(SRC / NEEDS)], check=True, timeout=1800)


def take() -> str:
    d = look()
    if not d["new"]:
        return "This is the newest version."
    if why := blocked():
        raise ValueError(why)
    was = git("rev-parse", "HEAD")
    git("merge", "--ff-only", "--quiet", "@{u}")
    try:
        _packages(was, "HEAD")
        bad = passes()
    except (subprocess.SubprocessError, OSError) as e:
        bad = str(e).splitlines()[0]
    if bad:
        now = git("rev-parse", "HEAD")
        git("reset", "--keep", was)                  # --keep: gives up rather than lose a changed file
        _packages(now, was)
        _save(failed=d["to"])
        raise ValueError(f"The new version doesn't pass, so I went back to the old one: {bad}")
    _save(before=was, new=[], failed="")
    return f"Updated: {len(d['new']) + d.get('more', 0)} changes. I start again with them when I'm not busy."


def back() -> str:
    d = load()
    if not d["before"]:
        raise ValueError("There is no version to go back to.")
    if git("status", "--porcelain"):
        raise ValueError("There are changes in my folder that aren't committed. I leave them alone.")
    now = git("rev-parse", "HEAD")
    git("reset", "--keep", d["before"])
    _packages(now, d["before"])
    _save(before="", failed=now)
    return "Back to the version before. I start again when I'm not busy."


_restart = {"at": 0.0}


def _busy(m) -> bool:
    return getattr(m, "state", "idle") != "idle" or any(j.state == "running" for j in m.jobs.jobs.values())


def tick(m):
    from martin import host, modes
    if _restart["at"]:
        if not _busy(m):
            from martin.host import supervise
            supervise.restart()
        return
    d = load()
    if d["looked"] == f"{date.today()}" or modes.saving() or not (SRC / ".git").exists():
        return
    _save(looked=f"{date.today()}")                  # once a day, also when it fails
    try:
        d = look()
    except (ValueError, subprocess.SubprocessError, OSError):
        return
    if not d["new"] or d["to"] in (d["told"], d["failed"]):
        return
    if d["auto"] and host.idle() > 900 and not _busy(m) and not blocked():
        said = take()
        _restart["at"] = time.time()
        m.heartbeat.alert("update", "I updated myself", said, urgency="low")
        return
    _save(told=d["to"])
    m.heartbeat.alert("update", "There is a newer version of me", "; ".join(d["new"][:3]), urgency="low")


def page(m):
    d = load()
    n = len(d["new"]) + d.get("more", 0)
    rows = [{"id": "look", "group": "Version", "glyph": "refresh", "title": f"{n} changes to take" if n else "Up to date" if d["looked"] else "Not looked yet", "text": "; ".join(d["new"][:4]) or (f"Looked on {d['looked']}" if d["looked"] else ""), "actions": [{"id": "look", "label": "Look"}] + ([{"id": "now", "label": "Update"}] if n else [])},
            {"id": "auto", "group": "Version", "glyph": "clock", "title": "Update by himself", "text": "When nobody is at the PC; he goes back if the new version doesn't pass its tests", "on": d["auto"]}]
    if d["before"]:
        rows.append({"id": "back", "group": "Version", "glyph": "refresh", "title": "The version before", "text": d["before"][:8], "actions": [{"id": "back", "label": "Go back", "sure": True}]})
    return {"title": "Updates", "glyph": "refresh", "text": "", "rows": rows}


def press(m, row, action):
    from martin import care
    if row == "auto":
        _save(auto=not load()["auto"])
        return ""

    def go():
        if action == "look":
            d = look()
            return f"{len(d['new'])} changes to take." if d["new"] else "This is the newest version."
        said = take() if action == "now" else back()
        if "start again" in said:
            _restart["at"] = time.time()
        return said
    return care._behind(m, {"look": "Looking for updates", "now": "Updating", "back": "Going back"}[action], go)


def call(m, cmd):
    if cmd.get("action") not in ("now", "back"):
        raise ValueError("Say now or back.")
    said = take() if cmd["action"] == "now" else back()
    if "start again" in said:
        _restart["at"] = time.time()
    return {"text": said}


@store.run
def cli(rest):
    from martin import abilities
    a = rest[0] if rest else ""
    if a in ("now", "back"):
        return abilities.ask_cli("update", timeout=2400, action=a)
    if a == "auto" and rest[1:] in (["on"], ["off"]):
        _save(auto=rest[1] == "on")
        return print("I update myself when nobody is here." if rest[1] == "on" else "I only say when there is something new.")
    if a:
        print(__doc__.strip())
        return 2
    d = look()
    print("This is the newest version." if not d["new"] else f"{len(d['new'])} changes:\n" + "\n".join("  " + s for s in d["new"]) + ("\n" + blocked() if blocked() else "\nTake them with: martin update now"))
