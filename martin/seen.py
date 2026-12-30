"""A private, searchable timeline of what was on your screen. Off until you switch it on.

  martin seen on [--days 30] | off
  martin seen find "<words>" [--days 7]          where and when you saw that
  martin seen forget hour|today|all

Words only, no pictures: the app, the window's title and the text in it, once a minute while you are at the PC and only when it
changed. Encrypted with a key that only your Windows account can open; it never leaves this PC. Left out: private browser windows,
password managers, password fields, apps and folders you closed to MARTIN, the lock screen, and private mode.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from martin import store

DIR = Path.home() / ".local/share/martin/seen"
_last = {"key": "", "lines": set()}


def config() -> dict:
    return {"on": False, "days": 30, **store.load(DIR / "config.json", {})}


def _box():
    """Fernet with a key Windows guards for this account (DPAPI)."""
    import win32crypt
    from cryptography.fernet import Fernet
    f = DIR / "key"
    if not f.exists():
        DIR.mkdir(parents=True, exist_ok=True)
        f.write_bytes(win32crypt.CryptProtectData(Fernet.generate_key(), "MARTIN timeline", None, None, None, 0))
    return Fernet(win32crypt.CryptUnprotectData(f.read_bytes(), None, None, None, 0)[1])


def _day(d: datetime) -> Path:
    return DIR / f"{d:%Y-%m-%d}.seen"


def keep(app: str, title: str, text: str, at: float | None = None):
    at = at or time.time()
    with open(_day(datetime.fromtimestamp(at)), "ab") as f:
        f.write(_box().encrypt(json.dumps([at, app, title, text], ensure_ascii=False).encode()) + b"\n")


def read(day: datetime) -> list[list]:
    f, box, out = _day(day), _box(), []
    for line in f.read_bytes().splitlines() if f.exists() else []:
        try:
            out.append(json.loads(box.decrypt(line)))
        except Exception:                            # half a line, from a PC that went off while writing
            continue
    return out


def tick(m):
    c = config()
    if not c["on"]:
        return
    from martin import guardrails, host, selection
    for f in DIR.glob("*.seen"):                     # as long as you said, and no longer
        if f.stem < f"{datetime.now() - timedelta(days=c['days']):%Y-%m-%d}":
            f.unlink(missing_ok=True)
    if guardrails.private() or m.locked() or host.idle() > 90:
        return
    g = selection.grab(selection._window(m), whole=True) if selection._window(m) else {}
    if not g:
        return
    lines = [x for x in g["all"].splitlines() if len(x) > 3]
    new = [x for x in lines if x not in _last["lines"]]
    key = f"{g['app']}|{g['title']}"
    if key == _last["key"] and len("".join(new)) < 40:
        return
    _last.update(key=key, lines=set(lines))
    keep(g["app"], g["title"], "\n".join(new)[:4000])


def find(text: str, days: int = 0) -> list[dict]:
    q = [re.compile(r"(?<!\w)" + re.escape(w), re.I) for w in re.findall(r"\w+", text)]
    if not q:
        raise ValueError("Search for which words?")
    out = []
    for i in range(days or config()["days"]):
        for at, app, title, words in read(datetime.now() - timedelta(days=i))[::-1]:
            all_ = f"{app} {title}\n{words}"
            if all(w.search(all_) for w in q):
                line = next((x for x in words.splitlines() if q[0].search(x)), "")
                if not out or out[-1]["title"] != title or out[-1]["at"] - at > 1800:
                    out.append({"at": at, "app": app, "title": title, "text": line[:200]})
        if len(out) >= 40:
            break
    return out


def switch(on: bool, days: int = 0) -> str:
    c = config()
    c.update(on=on, **({"days": max(1, min(365, days))} if days else {}))
    store.save(DIR / "config.json", c)
    return f"The timeline is on. It keeps {c['days']} days, encrypted, on this PC only." if on else "The timeline is off. What it has stays until you forget it."


def forget(what: str) -> str:
    if what == "all":
        for f in DIR.glob("*.seen"):
            f.unlink(missing_ok=True)
        return "All of it is gone."
    if what not in ("hour", "today"):
        raise ValueError("Forget hour, today or all.")
    now, since = datetime.now(), time.time() - 3600 if what == "hour" else 0
    left = [r for r in read(now) if since and r[0] < since]
    _day(now).unlink(missing_ok=True)
    for at, app, title, text in left:
        keep(app, title, text, at)
    return "Forgotten."


_asked = {"q": "", "hits": []}


def page(m):
    c = config()
    rows = [{"id": "on", "group": "Timeline", "glyph": "eye", "title": "Remember what I see", "text": f"Words only, encrypted, {c['days']} days, on this PC", "on": c["on"]}]
    rows += [{"id": f"h:{i}", "group": f"“{_asked['q']}”", "glyph": "window", "title": h["title"] or h["app"], "text": h["text"] or h["app"], "at": h["at"]} for i, h in enumerate(_asked["hits"][:20])]
    if c["on"] or any(DIR.glob("*.seen")):
        rows += [{"id": k, "group": "Forget", "glyph": "hide", "title": t, "text": "", "actions": [{"id": "forget", "label": "Forget", "sure": True}]} for k, t in (("hour", "The last hour"), ("today", "Today"), ("all", "Everything"))]
    return {"title": "Timeline", "glyph": "eye", "text": "On" if c["on"] else "Off", "rows": rows, **({"ask": "What did you see?"} if any(DIR.glob("*.seen")) else {})}


def press(m, row, action):
    if row == "on":
        return switch(not config()["on"])
    _asked.update(q="", hits=[])
    return forget(row)


def say(m, text):
    _asked.update(q=text, hits=find(text))
    return "" if _asked["hits"] else "I haven't seen that."


@store.run
def cli(rest):
    from martin.notes import _opt
    days = int(_opt(rest, "--days") or 0)
    act = rest[0] if rest else ""
    if act in ("on", "off"):
        print(switch(act == "on", days))
    elif act == "find" and len(rest) > 1:
        from martin import taint
        taint.mark("what was on the screen")
        print("\n".join(f"{datetime.fromtimestamp(h['at']):%a %d.%m. %H:%M} {h['app']} — {h['title']}\n    {h['text']}" for h in find(" ".join(rest[1:]), days)) or "Nothing like that was seen.")
    elif act == "forget" and len(rest) > 1:
        print(forget(rest[1]))
    else:
        print(__doc__.strip())
        return 2
