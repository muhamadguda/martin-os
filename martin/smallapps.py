"""Small apps made on request: a timer, a converter, a tracker, a dashboard, in a window that stays on the desktop.

  martin app make "<name>" "<what it should do>"      he writes it and opens it
  martin app open|close "<name>" | list | rm "<name>"
  martin app change "<name>" "<what should be different>"

An app is one page in ~/Martin/apps/<name>/index.html. It runs in a browser window of its own with no internet, no access to
your files and no part of your browser's logins; what it remembers stays in its own storage. One that was open comes back
after a restart. Removing one moves it to ~/Martin/apps/removed.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path.home() / "Martin/apps"
PROFILE = Path.home() / ".cache/martin/apps-profile"
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; form-action 'none'; base-uri 'none'"
MAKE = """Make a small app for {name_user}: one file, {file}.

Name: {name}
What it should do: {what}

How it is built:
- One HTML file with its CSS and JavaScript inside. No outside addresses at all: no libraries, fonts, pictures or requests; they are blocked. No frameworks.
- The first line in <head> is exactly: <meta http-equiv="Content-Security-Policy" content="{csp}">
- It keeps what the user enters with localStorage, under keys starting with "{slug}:".
- Window size: put <meta name="martin-size" content="WIDTHxHEIGHT"> in the head, as small as it can be (320x240 to 900x700).

How it looks, like the rest of this PC: background #1b1c22, cards rgba(255,255,255,.06) with 14px corners, text #f2f2f5 and rgba(242,242,245,.6), accent #7aa2f7, font "Segoe UI Variable", "Segoe UI". \
13 to 14px text, generous spacing, one accent colour, no gradients, no emoji, no borders around everything, no drop shadows. Every control has a hover and a pressed state (120 ms), works by keyboard, \
and answers at once. Empty, wrong and finished states are designed too. Plain words, sentence case. If a light theme is easy, follow prefers-color-scheme.

Check it: open it once in your browser tool from its file address, try every control, look at the picture. Then run `martin app open "{slug}"`.
Finish with one sentence on what it does."""


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    if not s or s == "removed":
        raise ValueError("The app needs a name.")
    return s


def _state() -> dict:
    try:
        return json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _put(name: str, **k):
    d = _state()
    if k:
        d[name] = {**d.get(name, {}), **k}
    else:
        d.pop(name, None)
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "apps.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def names() -> list[str]:
    return sorted(p.name for p in ROOT.iterdir() if (p / "index.html").exists() and p.name != "removed") if ROOT.is_dir() else []


def find(name: str) -> str:
    n = name.strip().lower()
    hits = [x for x in names() if x == n] or [x for x in names() if n and re.sub(r"\W+", "-", n) in x]
    if len(hits) != 1:
        raise ValueError("I have no app like that." if not hits else "More than one app matches: " + ", ".join(hits) + ".")
    return hits[0]


def safe(name: str) -> str:
    """The page with its own lock on: whatever it says about itself, it gets no way out."""
    f = ROOT / name / "index.html"
    t = f.read_text(encoding="utf-8")
    tag = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
    if tag not in t[:1500]:
        t = re.sub(r"<meta[^>]*content-security-policy[^>]*>", "", t, flags=re.I)
        t = re.sub(r"(<head[^>]*>)", lambda m: m[1] + tag, t, count=1, flags=re.I) if re.search(r"<head[^>]*>", t, re.I) else tag + t
        f.write_text(t, encoding="utf-8")
    return t


def _title(name: str) -> str:
    t = re.search(r"<title>(.*?)</title>", (ROOT / name / "index.html").read_text(encoding="utf-8", errors="replace"), re.S | re.I)
    return " ".join(t[1].split()) if t else name


def _window(name: str):
    from martin import windowing as W
    t = _title(name)
    return next((w for w in W.look() if w["title"] == t and w["exe"].lower() in ("chrome", "msedge")), None)


def browser() -> str:
    from martin import host
    return host._short_name("msedge") or host._short_name("chrome")


def open_(name: str, at=None) -> str:
    from martin import host, windowing as W
    name = find(name)
    if w := _window(name):
        W.place(w["id"], w["at"], "normal")
        return f"{_title(name)} is open."
    size = re.search(r'name="martin-size"\s+content="(\d{3,4})x(\d{3,4})"', safe(name))
    w, h = (min(1200, int(size[1])), min(900, int(size[2]))) if size else (420, 520)
    exe = browser()
    at = at or _state().get(name, {}).get("at")
    argv = [exe, f"--app={(ROOT / name / 'index.html').as_uri()}", f"--user-data-dir={PROFILE}", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
            "--disable-background-networking", "--proxy-server=127.0.0.1:9", f"--window-size={w},{h}"] + ([f"--window-position={at[0]},{at[1]}"] if at else [])
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x8 | 0x200)
    _put(name, open=True, used=time.time())
    return f"{_title(name)} is open."


def close(name: str) -> str:
    from martin import windowing as W
    name = find(name)
    w = _window(name)
    if w:
        _put(name, at=w["at"])
        W.user32.PostMessageW(w["id"], 0x10, 0, 0)
    _put(name, open=False)
    return f"Closed {_title(name)}."


def make(m, name: str, what: str, change: bool = False) -> str:
    s = find(name) if change else slug(name)
    d = ROOT / s
    if not change and (d / "index.html").exists():
        raise ValueError("There is an app of that name. Say what should be different about it.")
    d.mkdir(parents=True, exist_ok=True)
    text = MAKE.format(name=name, what=what, file=d / "index.html", csp=CSP, slug=s, name_user=m.cfg.get("user_name") or "the user")
    if change:
        text = f"Change the small app in {d / 'index.html'}. What should be different: {what}\nKeep everything else, also what is stored.\n\nThe rules it was made with:\n{text}"
    m.jobs.start(f"App: {name}", text)
    return "I'm changing it." if change else "I'm making it. It opens when it's ready."


def tick(m):
    """After a restart: what was open comes back, once. While running: remember where it is, and that it was closed."""
    st = _state()
    first = not getattr(m, "_apps_back", False)
    m._apps_back = True
    for n in names():
        s = st.get(n, {})
        if not s.get("open"):
            continue
        w = _window(n)
        if w and w["show"] == "normal" and w["at"] != s.get("at"):
            _put(n, at=w["at"])
        elif not w and first:
            open_(n)
        elif not w and time.time() - s.get("used", 0) > 90:
            _put(n, open=False)


def page(m):
    st = _state()
    rows = [{"id": n, "glyph": "app", "title": _title(n), "text": "On the desktop" if st.get(n, {}).get("open") else "Closed", "at": 0 if st.get(n, {}).get("open") else st.get(n, {}).get("used", 0),
             "actions": [{"id": "close", "label": "Close"} if st.get(n, {}).get("open") else {"id": "open", "label": "Open"}, {"id": "rm", "label": "Remove", "sure": True}]} for n in names()]
    return {"title": "Small apps", "glyph": "app", "text": f"{len(rows)} made for you" if rows else "", "rows": rows, "ask": "What small app do you need?"}


def press(m, row, action):
    if action in ("open", "close"):
        return open_(row) if action == "open" else close(row)
    if row not in names():
        raise ValueError("This app is gone.")
    close(row)
    t = _title(row)
    (ROOT / "removed").mkdir(exist_ok=True)
    shutil.move(str(ROOT / row), str(ROOT / "removed" / f"{row}-{int(time.time())}"))
    _put(row)
    return f"Removed {t}."


def say(m, text):
    return make(m, " ".join(re.sub(r"^(make|build|create|give) (me )?(an? )?", "", text, flags=re.I).split()[:4]), text)


def call(m, cmd):
    act, name = cmd.get("action"), str(cmd.get("text", ""))
    if act in ("make", "change"):
        return make(m, name, str(cmd.get("what", "")), act == "change")
    return press(m, find(name), act)


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    if act == "list":
        print("\n".join(f"{n}: {_title(n)}" for n in names()) or "No small apps yet.")
        return 0
    if act in ("make", "change") and len(rest) > 1:
        return abilities.ask_cli("app", action=act, text=rest[0], what=" ".join(rest[1:]))
    if act in ("open", "close", "rm") and rest:
        return abilities.ask_cli("app", action=act, text=" ".join(rest))
    print(__doc__.strip())
    return 2
