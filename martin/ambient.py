"""MARTIN's peripheral awareness: small, silent notices on the Island (never the stage).

  briefing      first unlock of the day (or first start): the date, today's reminders,
                battery. Local facts only: no brain call, no quota.
  welcome back  unlocking after a long absence: how long you were away, what's next.
  battery       low (15 % and 7 %, once per discharge), plugged in / unplugged.
  heads-up      a reminder due within five minutes.

Lock state comes from org.freedesktop.ScreenSaver's ActiveChanged signal (dbus-monitor,
no polling); the battery is read from /sys every 20 s.

Config (~/.config/martin/config.toml): ambient = true, away_minutes = 20.
"""

import json
import re
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from martin.host import WINDOWS


def battery():
    if WINDOWS:
        from martin.host import desktop
        b = desktop.battery()
        return (b["pct"], b["status"].lower()) if b else (None, "")
    try:
        bat = next(Path("/sys/class/power_supply").glob("BAT*"))
        return int((bat / "capacity").read_text().strip()), (bat / "status").read_text().strip().lower()
    except (StopIteration, OSError, ValueError):
        return None, ""


def fmt_away(secs: float) -> str:
    m = int(secs // 60)
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min" if m else f"{h} h"


class Ambient:
    def __init__(self, m, work: Path):
        self.m = m
        self.state_file = work / "memory" / "ambient.json"
        self.locked_since = None
        self.low_warned = set()
        self.last_bat = battery()
        self.announced = set()          # reminder timestamps already given a heads-up

    # ---- persistence: the last day we briefed ----
    def _load(self):
        try:
            return json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            return {}

    def _save(self, **kw):
        d = self._load()
        d.update(kw)
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(json.dumps(d))
        except OSError:
            pass

    def enabled(self):
        return bool(self.m.cfg.get("ambient", True))

    def start(self):
        # Started while the screen is already locked (e.g. MARTIN restarted): know it.
        try:
            out = "" if WINDOWS else subprocess.run(["qdbus6", "org.freedesktop.ScreenSaver", "/ScreenSaver",
                                  "org.freedesktop.ScreenSaver.GetActive"], capture_output=True, text=True, timeout=3).stdout
            if out.strip() == "true":
                self.locked_since = time.time()
        except (OSError, subprocess.SubprocessError):
            pass
        threading.Thread(target=self._poll_lock if WINDOWS else self._watch_lock, daemon=True).start()
        threading.Thread(target=self._watch_battery, daemon=True).start()
        # First start of the day with the screen already unlocked (e.g. just logged in).
        threading.Timer(8.0, lambda: self.maybe_brief()).start()

    # ---- lock / unlock ----
    def _poll_lock(self):
        """Windows: asking whether the session is locked costs microseconds, so just ask."""
        from martin.host import desktop
        while True:
            locked = desktop.locked()
            if locked != (self.locked_since is not None):
                self._lock_changed(locked)
            time.sleep(1)

    def curtain(self) -> bool:
        """Only Smooth's curtain is down, which also falls while you sit there: still in earshot, maybe."""
        if not WINDOWS:
            return False
        from martin.host import desktop
        return desktop.curtain()

    def _watch_lock(self):
        rule = "type='signal',interface='org.freedesktop.ScreenSaver',member='ActiveChanged'"
        while True:
            try:
                p = subprocess.Popen(["dbus-monitor", "--session", rule], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
                armed = False
                for line in p.stdout:
                    if "member=ActiveChanged" in line:
                        armed = True
                        continue
                    if armed:
                        mm = re.search(r"boolean (true|false)", line)
                        if mm:
                            armed = False
                            self._lock_changed(mm.group(1) == "true")
            except OSError as e:
                print("ambient: dbus-monitor failed:", repr(e), flush=True)
            time.sleep(5)

    def _lock_changed(self, locked: bool):
        if locked:
            self.locked_since = time.time()
            self.m.gate.reset()
            self.m.refresh_lock_lines()
            return
        away = time.time() - self.locked_since if self.locked_since else 0
        self.locked_since = None
        self.m.gate.reset()                  # any unlock (password or voice) re-arms voice unlock
        self.m.push()
        threading.Thread(target=self.m.heartbeat._flush_held, daemon=True).start()   # what waited behind the lock
        time.sleep(1.2)                  # let the unlock animation finish
        if self.maybe_brief():
            return
        if away >= float(self.m.cfg.get("away_minutes", 20)) * 60:
            self.welcome_back(away)

    # ---- the notices ----
    def _today_reminders(self):
        now = time.time()
        end = datetime.now().replace(hour=23, minute=59, second=59).timestamp()
        return sorted((r for r in self.m._reminders() if now <= r["at"] <= end), key=lambda r: r["at"])

    def _next_line(self):
        todays = self._today_reminders()
        if not todays:
            return ""
        r = todays[0]
        return f"Next: {r['text']} at {datetime.fromtimestamp(r['at']):%H:%M}"

    def maybe_brief(self) -> bool:
        """The day's first briefing, once per day after 05:00."""
        if not self.enabled() or self.m.state != "idle":
            return False
        now = datetime.now()
        if now.hour < 5 or self._load().get("briefed") == now.strftime("%Y-%m-%d"):
            return False
        self._save(briefed=now.strftime("%Y-%m-%d"))
        from martin import phrases as P
        from martin import briefing as B
        todays = self._today_reminders()
        day = B.load()
        lines = [now.strftime("%A %d %B").upper()] + B.headline(day)
        if todays:
            lines.append(f"{len(todays)} reminder{'s' if len(todays) != 1 else ''} today")
        cap, status = battery()
        if cap is not None:
            lines.append(f"battery {cap}%" + (" charging" if status == "charging" else ""))
        self.m.notice("brief", P.salutation(self.m.who(), first_today=True), "  ·  ".join(lines),
                      sub=self._next_line() or B.next_line(day) or f"Say “{self.m.name}, brief me” for the full rundown",
                      ttl=12)
        return True

    def welcome_back(self, away):
        if not self.enabled() or self.m.state != "idle":
            return
        from martin import phrases as P
        self.m.notice("welcome", P.welcome_back(self.m.who(), away), f"AWAY {fmt_away(away).upper()}",
                      sub=self._next_line(), ttl=6)

    # ---- battery ----
    def _watch_battery(self):
        while True:
            time.sleep(20)
            cap, status = battery()
            if cap is None:
                continue
            pcap, pstatus = self.last_bat
            self.last_bat = (cap, status)
            if not self.enabled():
                continue
            plugged = status in ("charging", "full", "not charging")
            was = pstatus in ("charging", "full", "not charging")
            if plugged:
                self.low_warned.clear()
            if pstatus and plugged != was:
                self.m.notice("power", "Charging" if plugged else "On battery", f"{cap}%", ttl=4, value=cap / 100)
                continue
            for level in (15, 7):
                if not plugged and cap <= level and level not in self.low_warned:
                    self.low_warned.add(level)
                    self.m.notice("battery", f"Battery at {cap}%", "PLUG IN SOON" if level == 15 else "PLUG IN NOW",
                                  ttl=10, value=cap / 100)
                    break

    # ---- reminders coming up (called from housekeeping) ----
    def heads_up(self):
        if not self.enabled():
            return
        now = time.time()
        for r in self.m._reminders():
            if 0 < r["at"] - now <= 300 and r["at"] not in self.announced:
                self.announced.add(r["at"])
                self.m.notice("soon", r["text"], f"IN {max(1, round((r['at'] - now) / 60))} MIN",
                              sub=f"at {datetime.fromtimestamp(r['at']):%H:%M}", ttl=8)
        from martin import briefing as B
        for e in B.upcoming_events(B.load(), 600):       # meetings: ten minutes ahead
            if e["at"] not in self.announced:
                self.announced.add(e["at"])
                self.m.notice("soon", e["title"], f"IN {max(1, round((e['at'] - now) / 60))} MIN",
                              sub=" · ".join(x for x in (f"at {datetime.fromtimestamp(e['at']):%H:%M}", e.get("where", "")) if x),
                              ttl=10)
