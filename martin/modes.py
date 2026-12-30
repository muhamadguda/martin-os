"""Focus, calm and presentation; and making the battery last.

  martin mode focus [50m] | calm | presentation | off | status
  martin mode battery "18:00" | battery off         plan the battery to last until then

focus          he stays quiet, windows you aren't using are put away, and it ends by itself with a word on how long it was
calm           quiet, dimmer screen, no news of any kind unless it is urgent
presentation   quiet, the screen stays on, private windows are put away, nothing pops up
What a mode changed (sound, brightness, windows) is put back when it ends.
"""
from __future__ import annotations

import ctypes
import json
import re
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

FILE = Path.home() / ".local/share/martin/mode.json"
NAMES = {"focus": "Focus", "calm": "Calm", "presentation": "Presentation"}
_awake: threading.Event | None = None


def _read() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(d), encoding="utf-8")


def current() -> str:
    d = _read()
    return "" if d.get("until") and time.time() > d["until"] + 90 else d.get("mode", "")


def keep_awake(on: bool):
    """The screen stays on while this is set; Windows forgets it with the thread, so it can't outlive MARTIN."""
    global _awake
    if _awake:
        _awake.set()
        _awake = None
    if on:
        done = _awake = threading.Event()

        def hold():
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
            done.wait()
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        threading.Thread(target=hold, daemon=True, name="awake").start()


def minutes(text: str) -> float:
    m = re.search(r"(\d+)\s*(h|hour|m|min)?", text)
    return 0 if not m else int(m[1]) * (60 if (m[2] or "m").startswith("h") else 1)


def set_mode(m, text: str) -> str:
    name = text.split()[0].lower() if text.split() else ""
    mins = minutes(text)
    if name in ("off", "normal"):
        return end(m)
    if name not in NAMES:
        raise ValueError("There is focus, calm and presentation.")
    if _read().get("mode"):
        end(m, quiet=True)
    from martin.host import desktop as D
    from martin.screen import PRIVATE
    d = {"mode": name, "since": time.time(), "until": time.time() + mins * 60 if mins else 0, "put_away": []}
    m.attention.set_mode("quiet", mins or 12 * 60)
    if name == "calm":
        try:
            d["brightness"] = D._panels()[0]
            D.set_brightness(max(15, d["brightness"] * 55 // 100))
        except Exception:                            # a desktop screen that can't be dimmed
            d.pop("brightness", None)
    if name in ("focus", "presentation"):
        from martin import windowing as W
        ws = [w for w in W.look() if w["show"] != "min"]
        for i, w in enumerate(ws):
            if name == "focus" and i or name == "presentation" and (w["hidden"] or PRIVATE.search(re.sub(r"\s+[—–-]\s+[^—–-]*$", "", w["title"])) or re.search(r"whatsapp|telegram|outlook|mail|signal|messenger|discord|slack", w["app"], re.I)):
                d["put_away"].append({"id": w["id"], "exe": w["exe"], "at": w["at"], "show": w["show"]})
                W.user32.ShowWindowAsync(w["id"], 7)
    keep_awake(name == "presentation")
    _save(d)
    m.log({"event": "mode", "mode": name, "minutes": mins})
    m.push()
    return f"{NAMES[name]} is on" + (f" until {datetime.fromtimestamp(d['until']):%H:%M}" if mins else "") + "."


def end(m, quiet=False) -> str:
    d = _read()
    if not d.get("mode"):
        raise ValueError("No mode is on.")
    from martin import windowing as W
    from martin.host import desktop as D
    keep_awake(False)
    if d.get("brightness"):
        D.set_brightness(d["brightness"])
    open_ = {w["id"]: w["exe"] for w in W.look()}
    for w in reversed(d.get("put_away", [])):
        if open_.get(w["id"]) == w["exe"]:
            W.place(w["id"], w["at"], w["show"])
    m.attention.set_mode("auto")
    _save({k: d[k] for k in ("battery", "drain") if k in d})
    m.log({"event": "mode", "mode": "off", "was": d["mode"], "secs": round(time.time() - d["since"])})
    m.push()
    n = round((time.time() - d["since"]) / 60)
    return "" if quiet else f"{NAMES[d['mode']]} is over" + (f", after {n} minutes." if n > 1 else ".")


# ---- battery ---------------------------------------------------------------------------------------------------------
def learn_drain(now: dict | None):
    """Percent per hour, from what the battery really did; only stretches without the charger count."""
    d = _read()
    s = d.get("drain", {})
    if not now or now["status"] != "Discharging":
        if s.get("points"):
            s["points"] = []
            d["drain"] = s
            _save(d)
        return
    pts = [p for p in s.get("points", []) if time.time() - p[0] < 3 * 3600]
    if not pts or pts[-1][1] != now["pct"]:
        pts.append([time.time(), now["pct"]])
        hours = (pts[-1][0] - pts[0][0]) / 3600
        if hours > 0.15 and pts[0][1] - pts[-1][1] >= 2:
            s["rate"] = round((pts[0][1] - pts[-1][1]) / hours, 1)
        s["points"] = pts[-60:]
        d["drain"] = s
        _save(d)


def left(pct: float, rate: float | None) -> float | None:
    """hours until 5%"""
    return max(0.0, (pct - 5) / rate) if rate else None


def battery_plan(m, until: str) -> str:
    d = _read()
    if until in ("off", ""):
        d.pop("battery", None)
        _save(d)
        return "I'm no longer saving battery."
    t = datetime.strptime(until.strip(), "%H:%M")
    end_ = datetime.now().replace(hour=t.hour, minute=t.minute, second=0)
    if end_ < datetime.now():
        end_ += timedelta(days=1)
    from martin.host import desktop as D
    b = D.battery()
    if not b:
        raise ValueError("This PC has no battery.")
    d["battery"] = {"until": end_.timestamp()}
    _save(d)
    return advice(b) or f"It should last until {end_:%H:%M}."


def saving() -> bool:
    """While a battery plan is on and the charger isn't, his own background work waits (budget.allow)."""
    b = _read().get("battery")
    if not b or time.time() > b["until"]:
        return False
    from martin.host import desktop as D
    now = D.battery()
    return bool(now) and now["status"] == "Discharging"


def advice(b: dict) -> str:
    """What it takes to make it, in words; "" when it will."""
    d = _read()
    plan, rate = d.get("battery"), d.get("drain", {}).get("rate")
    if not plan or b["status"] != "Discharging":
        return ""
    need = (plan["until"] - time.time()) / 3600
    have = left(b["pct"], rate)
    if have is None:
        return "I need about ten minutes on battery to know how fast it drains. My own background work waits meanwhile."
    if have >= need:
        return ""
    from martin.host import desktop as D
    top = [p["name"] for p in (D.busiest(3) or []) if p.get("cpu", 0) > 5]
    return (f"At this pace it ends around {datetime.now() + timedelta(hours=have):%H:%M}, not {datetime.fromtimestamp(plan['until']):%H:%M}. "
            + (f"{', '.join(top)} use{'s' if len(top) == 1 else ''} the most; closing " + ("it" if len(top) == 1 else "them") + " and " if top else "") + "dimming the screen helps." )


# ---- MARTIN ------------------------------------------------------------------------------------------------------------
def tick(m):
    from martin.host import WINDOWS, desktop as D
    if not WINDOWS:
        return
    d = _read()
    if d.get("mode") and d.get("until") and time.time() > d["until"]:
        said = end(m)
        m.heartbeat.alert("mode-over", said, "", island=True, speak=said)
    b = D.battery()
    learn_drain(b)
    if b and d.get("battery"):
        if time.time() > d["battery"]["until"]:
            battery_plan(m, "off")
        elif (a := advice(b)) and "need about" not in a:
            m.heartbeat.alert("battery-plan", "The battery won't last", a, cool=1800, speak=a, actions=[{"label": "Dim the screen", "request": "Set the brightness to 30 percent."}])


SET = re.compile(r"^(?:turn on |start |switch to |go into |enable )?(?:the )?(focus|calm|presentation|presenting) mode(?: for (.+))?$|^i(?: a|')m presenting$")
OFF = re.compile(r"^(?:turn off|stop|end|leave|disable|exit)(?: the)? (?:focus|calm|presentation|presenting)(?: mode)?$")


def intent(m, text):
    t = " ".join(re.sub(r"[^\w\s']", " ", text.lower()).split()).removeprefix("martin ").removesuffix(" please")
    try:
        if OFF.match(t):
            return end(m)
        if s := SET.match(t):
            name = "presentation" if not s[1] or s[1].startswith("present") else s[1]
            return set_mode(m, f"{name} {s[2] or ''}")
    except ValueError as e:
        return str(e)
    return None


def page(m):
    from martin.host import desktop as D
    d, now, b = _read(), current(), D.battery()
    text = {"focus": "Only the window you're in; MARTIN keeps quiet", "calm": "Dimmer and quiet", "presentation": "The screen stays on, private things are put away"}
    rows = [{"id": k, "group": "Modes", "glyph": {"focus": "focus", "calm": "leaf", "presentation": "screen"}[k], "title": v,
             "text": f"Since {datetime.fromtimestamp(d['since']):%H:%M}" + (f", until {datetime.fromtimestamp(d['until']):%H:%M}" if d.get("until") else "") if now == k else text[k], "on": now == k} for k, v in NAMES.items()]
    if b:
        rate = d.get("drain", {}).get("rate")
        h = left(b["pct"], rate) if b["status"] == "Discharging" else None
        rows.append({"id": "battery", "group": "Battery", "glyph": "bolt", "title": f"{b['pct']}%, {b['status'].lower()}", "meter": b["pct"] / 100 if b["pct"] < 90 else 0.89,
                     "text": (f"About {int(h)} h {int(h % 1 * 60)} min left" if h is not None else "Usual drain: " + f"{rate:g}% an hour" if rate else "I learn how fast it drains as you use it")})
        if d.get("battery"):
            rows.append({"id": "plan", "group": "Battery", "glyph": "clock", "title": f"Make it last until {datetime.fromtimestamp(d['battery']['until']):%H:%M}", "text": "My own work waits while the charger is off", "actions": [{"id": "off", "label": "Stop"}]})
    return {"title": "Modes and battery", "glyph": "focus", "text": NAMES[now] + " is on" if now else "", "rows": rows, "ask": "Make the battery last until, e.g. 18:00" if b else ""}


def press(m, row, action):
    if row == "plan":
        return battery_plan(m, "off")
    return end(m) if current() == row else set_mode(m, row)


def say(m, text):
    t = re.search(r"\b(\d{1,2})[:.]?(\d\d)?\b", text)
    if not t:
        raise ValueError("Write a time, like 18:00.")
    return battery_plan(m, f"{int(t[1]):02d}:{t[2] or '00'}")


def call(m, cmd):
    text = str(cmd.get("text", ""))
    return battery_plan(m, text.removeprefix("battery").strip()) if text.startswith("battery") else set_mode(m, text)


def cli(rest):
    from martin import abilities
    if not rest or rest[0] == "status":
        print(NAMES.get(current(), "No mode is on"))
        return 0
    return abilities.ask_cli("mode", text=" ".join(rest))
