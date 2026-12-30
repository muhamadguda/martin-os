"""Planning days and weeks around what matters, and keeping that time free.

  martin plan day | week                              a proposal from your calendar, tasks, promises and goals; nothing is entered before your yes
  martin plan protect 09:00-11:00 [mon,tue,…] ["<for what>"]     time that stays yours: focus mode starts by itself
  martin plan list | rm <number>
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from martin import store

FILE = Path.home() / "Martin/focus-times.json"
WEEK = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ORDER = """Plan the user's {span}, starting {today}. First read: the calendar for that time (Google Calendar connector), `martin note promises`, `martin goal list`, the task list if there is one, and these times that must stay free: {free}.
Then propose, not enter: where each task goes, blocks of 60 to 120 minutes for the hardest work inside the free times, a break after each long block, travel time where a place is named, nothing after {night}. If it doesn't all fit, say what should wait and why.
Show it as one table (`martin art`): time, what, why there. Say the two most important things in two sentences and ask whether to enter the blocks. Only after a clear yes create events, only new ones, never change or decline somebody else's."""


def load() -> list[dict]:
    return store.load(FILE, [])


def words(r) -> str:
    return f"{r['from']} to {r['to']}, {'every day' if len(r['days']) == 7 else 'weekdays' if r['days'] == [0, 1, 2, 3, 4] else ', '.join(WEEK[d].title() for d in r['days'])}"


def protect(text: str) -> str:
    x = re.search(r"\b(\d{1,2})(?::(\d\d))?\s*(?:-|–|to|until)\s*(\d{1,2})(?::(\d\d))?", text)
    if not x or not (int(x[1]) < 24 and int(x[3]) < 25):
        raise ValueError("Say from when to when, like 09:00-11:00.")
    a, b = f"{int(x[1]):02}:{x[2] or '00'}", f"{int(x[3]):02}:{x[4] or '00'}"
    if a >= b:
        raise ValueError("It has to end after it starts, on the same day.")
    rest = (text[:x.start()] + " " + text[x.end():]).strip()
    days = [i for i, d in enumerate(WEEK) if re.search(rf"\b{d}", rest, re.I)] or ([0, 1, 2, 3, 4, 5, 6] if re.search(r"every ?day|daily", rest, re.I) else [0, 1, 2, 3, 4])
    what = re.sub(r"\b(?:mon|tue|wed|thu|fri|sat|sun)\w*\b|every ?day|daily|weekdays|\bon\b|\bfor\b|,", " ", rest, flags=re.I)
    r = {"id": store.new_id(), "from": a, "to": b, "days": days, "what": " ".join(what.split())[:60]}
    store.save(FILE, load() + [r])
    return f"That time is yours: {words(r)}."


def due(rows, now: datetime) -> dict | None:
    t = f"{now:%H:%M}"
    return next((r for r in rows if now.weekday() in r["days"] and r["from"] <= t < r["to"]), None)


_begun = {"id": ""}


def tick(m):
    from martin import modes
    now = datetime.now()
    r = due(load(), now)
    key = f"{r['id']}{now:%d}" if r else ""
    if r and key != _begun["id"] and not modes.current() and not m.attention.context()["meeting"]:
        end = datetime.strptime(r["to"], "%H:%M")
        modes.set_mode(m, f"focus {max(1, (end.hour - now.hour) * 60 + end.minute - now.minute)}m")
        m.notice("info", "Your time starts", (r["what"] + " · " if r["what"] else "") + f"until {r['to']}", ttl=8)
    _begun["id"] = key


def plan(m, span: str) -> str:
    free = "; ".join(words(r) + (f" ({r['what']})" if r["what"] else "") for r in load()) or "none yet; suggest one"
    night = str(m.cfg.get("quiet_hours", "23:00-07:00")).split("-")[0]
    m.jobs.start(f"Plan the {span}", ORDER.format(span="day" if span == "day" else "next seven days", today=f"{datetime.now():%A %d %B %H:%M}", free=free, night=night), connectors=True)
    return f"I'm planning your {span} and show you a proposal."


def intent(m, text):
    x = re.fullmatch(r"(?:martin\W+)?(?:please )?plan (?:my |out my )?(day|week|tomorrow)", text.strip().rstrip(".!?"), re.I)
    return plan(m, "week" if x[1].lower() == "week" else "day") if x else None


def page(m):
    now = due(load(), datetime.now())
    rows = [{"id": s, "group": "Plan", "glyph": "calendar", "title": f"Plan my {s}", "text": "A proposal; nothing is entered before your yes", "actions": [{"id": "plan", "label": "Plan"}]} for s in ("day", "week")]
    rows += [{"id": r["id"], "group": "Yours", "glyph": "focus", "title": words(r), "text": r["what"] or "Focus mode starts by itself", "actions": [{"id": "rm", "label": "Remove", "sure": True}]} for r in load()]
    return {"title": "Planning", "glyph": "calendar", "text": f"Yours until {now['to']}" if now else "", "rows": rows, "ask": "Keep free: 09:00-11:00 mon, tue"}


def press(m, row, action):
    if action == "plan":
        return plan(m, row)
    store.save(FILE, [r for r in load() if r["id"] != row])
    return ""


def say(m, text):
    return protect(text)


def call(m, cmd):
    return {"text": plan(m, "week" if cmd.get("text") == "week" else "day")}


@store.run
def cli(rest):
    from martin import abilities
    act = rest[0] if rest else ""
    if act in ("day", "week"):
        return abilities.ask_cli("plan", text=act)
    if act == "protect" and len(rest) > 1:
        return print(protect(" ".join(rest[1:])))
    if act == "list":
        return print("\n".join(f"{i}. {words(r)} {r['what']}" for i, r in enumerate(load(), 1)) or "No time is protected yet.")
    if act == "rm":
        rows = load()
        rows.pop(int(rest[1]) - 1)
        store.save(FILE, rows)
        return print("Removed.")
    print(__doc__.strip())
    return 2
