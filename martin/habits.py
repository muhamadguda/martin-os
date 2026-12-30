"""What you do again and again, and an offer to do it for you. He counts; he never starts anything without your yes.

  martin habits                  what he has noticed
  martin habits off | on         stop noticing, and forget the counts

Noticed: the first time a day you open an app, and requests you repeat at the same hour. Kept for five weeks, on this PC.
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from martin import store

FILE = Path.home() / ".local/share/martin/habits.json"
DAYS = ("Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays")
NEAR = 25                                            # minutes that still count as the same time


def load() -> dict:
    return {"on": True, "seen": {}, "no": [], "offered": {}, **store.load(FILE, {})}


def patterns(seen: dict, today: int) -> list[dict]:
    """seen: thing -> [[day number, minute], …]. A habit is the same time on 4 of the last 5 weekdays, or 3 of the last 4 of one day."""
    out = []
    for what, rows in seen.items():
        for name, days, need in [("weekdays", [d for d in range(today, today - 9, -1) if (d + 3) % 7 < 5][:5], 4)] + \
                [(DAYS[(today - i + 3) % 7], [today - i - 7 * k for k in range(4)], 3) for i in range(7)]:
            at = sorted(t for d, t in rows if d in days)
            if len(at) < need:
                continue
            mid = at[len(at) // 2]
            if sum(abs(t - mid) <= NEAR for t in at) >= need:
                out.append({"id": f"{what}|{name}", "what": what, "days": name, "at": mid // 5 * 5})
                break
    return out


def note(d: dict, what: str, now: datetime, once: bool = True):
    day = int(now.timestamp() + (now.astimezone().utcoffset().total_seconds())) // 86400
    rows = [r for r in d["seen"].get(what, []) if day - r[0] < 36]
    if not once or not any(r[0] == day for r in rows):
        rows.append([day, now.hour * 60 + now.minute])
    d["seen"][what] = rows
    return day


def words(p) -> str:
    kind, _, name = p["what"].partition(":")
    t = f"{p['at'] // 60:02}:{p['at'] % 60:02}"
    return f"You open {name} around {t} on {p['days']}" if kind == "app" else f"Around {t} on {p['days']} you ask: {name}"


def order(p) -> str:
    kind, _, name = p["what"].partition(":")
    return f"Set this up for me with `martin routine` or a watch, and tell me how to stop it: on {p['days']} at {p['at'] // 60:02}:{p['at'] % 60:02}, " + (f"open {name}" if kind == "app" else f"do what I ask then: {name}") + "."


def heard(text: str):
    """A request of the user, from the daemon. Only short ones: long ones are never the same twice."""
    d = load()
    t = re.sub(r"[^\w\s']", "", text.lower()).strip()
    if d["on"] and 1 < len(t.split()) <= 10:
        note(d, "ask:" + t, datetime.now())
        store.save(FILE, d)


def tick(m):
    from martin import guardrails, host
    d = load()
    if not d["on"] or guardrails.private():
        return
    w = m.focus.window if m.focus else None
    if not w or w.get("hidden") or host.idle() > 120:
        return
    now = datetime.now()
    today = note(d, "app:" + w["app"], now)
    d["seen"] = {k: v for k, v in d["seen"].items() if v and today - v[-1][0] < 36}
    for p in patterns(d["seen"], today):
        if p["id"] not in d["no"] and p["id"] not in d["offered"] and not any(time.time() - t < 3 * 86400 for t in d["offered"].values()):
            d["offered"][p["id"]] = time.time()
            m.heartbeat.alert("habit:" + p["id"], words(p), "Shall I do that for you?", urgency="low", ttl=20, actions=[{"label": "Yes, do that", "request": order(p)}])
    store.save(FILE, d)


def page(m):
    d = load()
    today = int(time.time() - time.timezone) // 86400
    rows = [{"id": "on", "group": "Habits", "glyph": "eye", "title": "Notice what I repeat", "text": "Counts only, on this PC", "on": d["on"]}]
    rows += [{"id": p["id"], "group": "Noticed", "glyph": "clock", "title": words(p), "text": "", "actions": [{"id": "yes", "label": "Do it for me"}, {"id": "no", "label": "Leave it"}]} for p in patterns(d["seen"], today) if p["id"] not in d["no"]]
    return {"title": "Habits", "glyph": "clock", "text": f"{len(rows) - 1} noticed" if len(rows) > 1 else "On" if d["on"] else "Off", "rows": rows}


def press(m, row, action):
    d = load()
    if row == "on":
        store.save(FILE, {**d, "on": not d["on"], "seen": {}})
        return ""
    p = next((p for p in patterns(d["seen"], int(time.time() - time.timezone) // 86400) if p["id"] == row), None)
    store.save(FILE, {**d, "no": d["no"] + [row]})
    if action == "yes" and p:
        import threading
        threading.Thread(target=m.handle_text, args=(order(p),), kwargs=dict(speak=True, source="page"), daemon=True).start()
        return "I'll set it up."
    return ""


@store.run
def cli(rest):
    d = load()
    if rest and rest[0] in ("on", "off"):
        store.save(FILE, {**d, "on": rest[0] == "on", "seen": {} if rest[0] == "off" else d["seen"]})
        return print("On." if rest[0] == "on" else "Off, and the counts are gone.")
    print("\n".join(words(p) for p in patterns(d["seen"], int(time.time() - time.timezone) // 86400)) or "Nothing regular yet.")
