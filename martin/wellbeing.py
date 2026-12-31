"""Breaks, sleep and screen time, from nothing but when the mouse and keyboard are used.

  martin health                    today and the last days
  martin health breaks 50|off      a word after so many minutes without a pause (50 to begin with)
  martin health bed 23:30|off      a word half an hour before
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from pathlib import Path

from martin import store

FILE = Path.home() / ".local/share/martin/health.json"
PAUSE = 5 * 60                                       # this long away from the PC is a break
TIPS = ("Look out of the window for a moment.", "Stand up and stretch.", "Get some water.", "Walk a few steps.", "Roll your shoulders and rest your eyes.")


def load() -> dict:
    return {"breaks": 50, "bed": "", "days": {}, "since": 0.0, "last": 0.0, "told": 0.0, "bed_told": "", **store.load(FILE, {})}


def step(d: dict, now: float, idle: float) -> dict:
    """One minute of life: d changes, and says when a break is due."""
    key = f"{datetime.fromtimestamp(now - 4 * 3600):%Y-%m-%d}"      # a night belongs to the day before
    if idle >= PAUSE or now - d["last"] > PAUSE:
        d["since"] = 0.0
    if idle < 60:
        quiet = int((now - d.get("active", 0)) / 60 + 0.5) if d["since"] else 1      # minutes of only reading or watching count as well
        d["since"], d["active"] = d["since"] or now, now
        day = d["days"].setdefault(key, {"min": 0, "longest": 0, "end": ""})
        day["min"] += max(1, min(quiet, PAUSE // 60 + 1))
        day["longest"] = min(day["min"], max(day["longest"], int((now - d["since"]) / 60)))
        day["end"] = f"{datetime.fromtimestamp(now):%H:%M}"
        for old in sorted(d["days"])[:-60]:
            del d["days"][old]
    d["last"] = now
    due = d["breaks"] and d["since"] and now - d["since"] >= d["breaks"] * 60 and now - d["told"] >= d["breaks"] * 60
    if due:
        d["told"] = now
    return {"break": bool(due), "minutes": int((now - d["since"]) / 60) if d["since"] else 0}


def tick(m):
    from martin import host, modes
    d, now = load(), time.time()
    r = step(d, now, host.idle())
    if r["break"] and modes.current() != "presentation" and not m.attention.context()["meeting"]:
        m.heartbeat.alert("break", f"{r['minutes']} minutes without a break", TIPS[int(now / 60) % len(TIPS)], urgency="low", ttl=15)
    t = datetime.now()
    if d["bed"] and d["bed_told"] != f"{t:%Y-%m-%d}":
        bed = datetime.strptime(d["bed"], "%H:%M")
        if f"{t:%H:%M}" == f"{bed - timedelta(minutes=30):%H:%M}" and host.idle() < 300:
            d["bed_told"] = f"{t:%Y-%m-%d}"
            m.heartbeat.alert("bed", "Half an hour until bed", "A good moment to finish. I can put things away and dim the screen.", urgency="low", ttl=20, actions=[{"label": "Calm mode", "request": "calm mode"}])
    store.save(FILE, d)


def hours(n: int) -> str:
    return f"{n // 60} h {n % 60:02} min" if n >= 60 else f"{n} min"


def set_(what: str, value: str) -> str:
    d = load()
    if what == "breaks":
        n = 0 if value == "off" else int(re.sub(r"\D", "", value) or 0)
        if value != "off" and not 15 <= n <= 240:
            raise ValueError("Between 15 and 240 minutes, or off.")
        d["breaks"] = n
    else:
        if value != "off" and not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", value):
            raise ValueError("A time like 23:30, or off.")
        d["bed"] = "" if value == "off" else value.zfill(5)
    store.save(FILE, d)
    return f"A word after {d['breaks']} minutes without a break." if what == "breaks" and d["breaks"] else f"A word half an hour before {d['bed']}." if what == "bed" and d["bed"] else "Off."


def page(m):
    d = load()
    days = sorted(d["days"].items(), reverse=True)
    most = max([x["min"] for _, x in days[:7]] + [1])
    rows = [{"id": "breaks", "group": "Reminders", "glyph": "leaf", "title": "Breaks", "text": f"After {d['breaks'] or 50} minutes without a pause", "on": bool(d["breaks"])},
            {"id": "bed", "group": "Reminders", "glyph": "clock", "title": "Bedtime", "text": f"Half an hour before {d['bed']}" if d["bed"] else "Write a time below, like 23:30", "on": bool(d["bed"])}]
    rows += [{"id": "d:" + k, "group": "At the PC", "glyph": "clock", "title": "Today" if i == 0 and k == f"{datetime.now() - timedelta(hours=4):%Y-%m-%d}" else f"{datetime.fromisoformat(k):%A %d %B}", "text": f"{hours(x['min'])} · longest without a break {hours(x['longest'])} · until {x['end']}", "meter": x["min"] / most} for i, (k, x) in enumerate(days[:7])]
    return {"title": "Breaks and sleep", "glyph": "leaf", "text": hours(days[0][1]["min"]) if days else "", "rows": rows, "ask": "Bedtime, like 23:30"}


def press(m, row, action):
    d = load()
    if row == "breaks":
        return set_("breaks", "off" if d["breaks"] else "50")
    if row == "bed" and d["bed"]:
        return set_("bed", "off")
    return "Write a time below, like 23:30."


def say(m, text):
    return set_("bed", text.strip())


@store.run
def cli(rest):
    if len(rest) == 2 and rest[0] in ("breaks", "bed"):
        return print(set_(rest[0], rest[1]))
    if rest:
        print(__doc__.strip())
        return 2
    print("\n".join(f"{k}: {hours(x['min'])}, longest without a break {hours(x['longest'])}, until {x['end']}" for k, x in sorted(load()["days"].items(), reverse=True)[:7]) or "Nothing counted yet.")
