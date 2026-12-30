"""Heartbeat: MARTIN invokes himself.

He doesn't wait to be spoken to. A quiet loop wakes him on its own, checks what needs
attention, and tells you, only when it matters and only the way the moment allows
(attention.py decides speak / show / hold). It has three layers, cheapest first:

  senses     every few minutes, free, no model: jobs waiting on your answer or running a long
             time, a full disk, failed services, new mail that needs you (from the day brief),
             the ears still alive. Each can raise an alert, with a cooldown so it never nags.
  watches    standing errands you give him by voice: "keep an eye on the Horus build", "every
             morning check the exchange rate", "tell me if the page changes". Each runs on its
             own schedule as a silent, read-only, cheap check (jobs.py kind "check") that
             answers NOTHING or a line worth saying. `martin watch add|list|rm|run|pause`.
  think      now and then, only if something is open (your checklist, held alerts, finished
             work you haven't seen) and you're around: one cheap check-in that reads
             ~/Martin/memory/heartbeat.md (your standing checklist, plain text, edit freely)
             plus the state of things, and decides what, if anything, needs you. Costs
             nothing when there is nothing to think about.

An alert is an Island of its own (title, a line, buttons that run a request) that stays until
you dismiss it, plus one spoken line if you're at the machine and it's a good moment.
Held alerts (locked, in a meeting, quiet mode) wait and appear when the moment clears.

Config: heartbeat = true, heartbeat_minutes = 5 (senses), heartbeat_model = "haiku",
heartbeat_think = true, heartbeat_think_minutes = 120, heartbeat_job_updates = true.
Files in ~/Martin/memory: watches.json, heartbeat.md, heartbeat-state.json.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from martin.host import WINDOWS

HOME = Path.home()
MEM = HOME / "Martin" / "memory"
WATCHES = MEM / "watches.json"
CHECKLIST = MEM / "heartbeat.md"
STATE = MEM / "heartbeat-state.json"

TTL = {"low": 1800, "normal": 4 * 3600, "urgent": 0}        # how long an alert lingers (0 = until dismissed)
TONE = {"low": "info", "normal": "warn", "urgent": "urgent"}

DREAM_PROMPT = ("Dream: consolidate MARTIN's memory, the way sleep does. Read today's journal (~/Martin/memory/journal/) and today's logs, "
                "then update memory/user.md, preferences.md, the project files and self/history.md (true events only, nothing invented). "
                "Merge duplicates, remove entries that are stale or wrong, keep every entry short and dated. Touch nothing outside "
                "~/Martin/memory. The memory is an Obsidian vault: what you learned about a person, project or fact goes in its own note "
                "(`martin notes save \"<title>\" \"<one fact>\" --in people|projects|facts --link \"<other notes>\"`), and something the user promised "
                "or is waiting for in `martin notes promise \"<what>\" --to <who> --by <date>`; only what was really said. Finish by appending a three-line summary of what changed to memory/dreams.md.")

CHECKLIST_TEMPLATE = """# Heartbeat checklist

MARTIN reads this when he checks in on his own (every couple of hours while you're around).
Write what you want him to keep an eye on, in plain words. Delete the lines you don't need.
He stays silent unless something here, or anything he notices, actually needs you.

- Anything I asked for that's still waiting on me
"""


def _hash(text: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", " ", (text or "").lower()).strip().encode()).hexdigest()[:12]


def parse_every(text: str) -> float:
    """"30m" / "2h" / "1d" / "45s" / "90" (minutes) -> seconds; 0 if unreadable."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(s|sec|m|min|h|hr|d|day)?[a-z]*\s*$", str(text or ""), re.I)
    if not m:
        return 0.0
    n, u = float(m.group(1)), (m.group(2) or "m").lower()
    return n * {"s": 1, "sec": 1, "m": 60, "min": 60, "h": 3600, "hr": 3600, "d": 86400, "day": 86400}[u]


DAYNAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_DAYKEYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def parse_slot(text: str):
    """"09:00" -> (set(), "09:00"); "mon 09:00" / "mon,thu 09:00" -> ({0}, "09:00"). ({}, "") if unreadable."""
    m = re.match(r"^\s*(?:([a-z,\s]+?)\s+)?(\d{1,2}):(\d{2})\s*$", str(text or ""), re.I)
    if not m:
        return set(), ""
    days = set()
    for d in re.split(r"[,\s]+", (m.group(1) or "").strip().lower()):
        if d:
            if d[:3] not in _DAYKEYS:
                return set(), ""
            days.add(_DAYKEYS[d[:3]])
    return days, f"{int(m.group(2)):02d}:{m.group(3)}"


def last_slot(text: str, now: float, created: float = 0.0) -> float:
    """The scheduled moment a watch is due for, or 0.
    "09:00": today's slot once it has passed (so a daily watch added after its time checks once right away).
    "mon 09:00": the most recent matching slot at or before now, but only one that is after the watch was created
    (no burst of weekly scans the moment you add them), so a slot missed while the laptop was off still runs once."""
    days, hhmm = parse_slot(text)
    if not hhmm:
        return 0.0
    hh, mm = (int(x) for x in hhmm.split(":"))
    base = datetime.fromtimestamp(now).replace(hour=hh, minute=mm, second=0, microsecond=0).timestamp()
    if not days:
        return base if base <= now else 0.0
    for back in range(0, 8):
        cand = base - back * 86400
        if cand > now or datetime.fromtimestamp(cand).weekday() not in days:
            continue
        return cand if cand > created else 0.0
    return 0.0


def parse_check(raw: str) -> dict:
    """A check's final message -> {nothing, say, urgency, actions}."""
    raw = (raw or "").strip()
    urgency, actions, body = "normal", [], []
    for line in raw.splitlines():
        m = re.match(r"^\s*URGENCY:\s*(low|normal|urgent)\b", line, re.I)
        a = re.match(r"^\s*ACTION:\s*(.+?)\s*\|\s*(.+)$", line)
        if m:
            urgency = m.group(1).lower()
        elif a and len(actions) < 2:
            actions.append({"label": a.group(1).strip()[:24], "request": a.group(2).strip()})
        else:
            body.append(line)
    if any(x.strip() and not re.fullmatch(r"\W*nothing\W*", x.strip(), re.I) for x in body):
        body = [x for x in body if not re.fullmatch(r"\W*nothing\W*", x.strip(), re.I)]     # a stray NOTHING after a real report
    say = re.sub(r"[*_`#>]+", "", " ".join(x.strip() for x in body if x.strip()))
    say = re.sub(r"\s+", " ", say).strip()
    nothing = not say or bool(re.match(r"^\W*(nothing|no news|nothing new|all clear)\W*$", say, re.I))
    return {"nothing": nothing, "say": say[:400], "urgency": urgency, "actions": actions}


class Heartbeat:
    def __init__(self, m):
        self.m = m
        self.lock = threading.RLock()
        self.alerts: dict[str, dict] = {}
        self.state = self._read(STATE, {})
        self.state.setdefault("seen", {})
        self.watches: list[dict] = self._read(WATCHES, [])
        self.started = time.time()
        self.last_sense = 0.0
        self.last_think_job = 0.0
        self.last_progress_voice = 0.0
        self.ticks = 0
        self.stalled = {}
        self.machine_hist: dict = {}
        self.last_machine: dict = {}
        self.waiting: dict[str, float] = {}         # watch id: when to ask the budget again

    # ---- files ----
    @staticmethod
    def _read(path: Path, default):
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return default

    @staticmethod
    def _write(path: Path, data):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
            tmp.replace(path)
        except OSError:
            pass

    def _save(self):
        self._write(STATE, self.state)

    def _save_watches(self):
        self._write(WATCHES, self.watches)

    def enabled(self):
        return bool(self.m.cfg.get("heartbeat", True))

    # ---- the loop ----
    def start(self):
        if not CHECKLIST.exists():
            try:
                CHECKLIST.parent.mkdir(parents=True, exist_ok=True)
                CHECKLIST.write_text(CHECKLIST_TEMPLATE)
            except OSError:
                pass
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        time.sleep(45)                              # let MARTIN settle after a start
        while True:
            try:
                self.tick()
            except Exception as e:                  # a heartbeat must never stop
                print("heartbeat:", repr(e), flush=True)
            time.sleep(60)

    def tick(self, force: bool = False):
        """One beat (once a minute): due watches always; the senses every few minutes."""
        from martin import abilities, guardrails
        if guardrails.panicked():
            return
        abilities.tick(self.m)
        if not self.enabled() and not force:
            return
        self.ticks += 1
        now = time.time()
        self._reload_watches()
        self._expire()
        self._flush_held()
        getattr(self.m, "push_presence", lambda force=False: None)()
        self.run_due_watches()
        self.maybe_dream()
        if force or now - self.last_sense >= float(self.m.cfg.get("heartbeat_minutes", 5)) * 60:
            self.last_sense = now
            self.sense()
            self.maybe_think(force)

    # ---- senses: free, local ----
    def sense(self):
        self._sense_jobs()
        self._sense_system()
        self._sense_machine()
        self._sense_tasks()
        self._sense_mail()
        self._sense_self()

    def _sense_jobs(self):
        now = time.time()
        jobs = [j for j in self.m.jobs.jobs.values() if getattr(j, "kind", "job") != "check"]
        for j in jobs:
            if j.status != "running":
                continue
            for p in self.m.jobs.pending(j):
                if now - (p.get("created") or now) > 120:
                    what = "approval" if p.get("kind") == "approval" else "an answer"
                    self.alert(f"jobwait:{j.id}:{p['id']}", j.title, f"Waiting for {what} from you.", island=False,
                               speak=f"{j.title} is waiting for {what} from you.", cool=1200)
            steps = (j.steps, now)
            last = self.stalled.get(j.id)
            if not last or last[0] != j.steps:
                self.stalled[j.id] = steps
            elif now - last[1] > 15 * 60 and not self.m.jobs.pending(j):
                self.alert(f"jobstall:{j.id}", j.title, "This hasn't made progress for 15 minutes.", urgency="normal",
                           actions=[{"label": "Details", "job": j.id}], cool=3600)
        run = [j for j in jobs if j.status == "running" and now - (j.started or now) > 360]
        if (run and self.m.cfg.get("heartbeat_job_updates", True) and now - self.last_progress_voice > 600
                and self.m.attention.present()):
            j = max(run, key=lambda x: x.started or 0)
            mins = round((now - (j.started or now)) / 60)
            line = f"Still on {j.title}, {mins} minutes in" + (f". {j.activity}." if j.activity else ".")
            if self.alert(f"jobprog:{j.id}:{mins // 10}", j.title, line, island=False, speak=line, urgency="low-voice"):
                self.last_progress_voice = now

    def _sense_system(self):
        try:
            u = shutil.disk_usage(str(HOME))
            if u.used / u.total > 0.92:
                self.alert("disk", "Disk almost full", f"{round(100 * u.used / u.total)}% used, {u.free // 2**30} GB free.",
                           urgency="normal", speak="The disk is almost full.", cool=6 * 3600,
                           actions=[{"label": "Find what's big", "request": "Find the biggest things on my disk that are safe to clean up and list them. Don't delete anything."}])
        except OSError:
            pass
        try:
            out = "" if WINDOWS else subprocess.run(["systemctl", "--user", "--failed", "--no-legend", "--plain"],
                                 capture_output=True, text=True, timeout=5).stdout
            units = sorted(l.split()[0] for l in out.splitlines() if l.strip())
        except (OSError, subprocess.SubprocessError):
            units = []
        if units:
            name = ", ".join(u.removesuffix(".service") for u in units[:3])
            self.alert("units:" + ",".join(units), "A service failed", name, urgency="normal",
                       speak=f"{name} failed.", cool=12 * 3600,
                       actions=[{"label": "Look into it", "request": f"These user services failed: {', '.join(units)}. Find out why from their logs and fix it if it's safe; otherwise tell me."}])

    def _sense_machine(self):
        """Temperature, memory, runaway processes, power cuts: free local readings (machine.py)."""
        from martin import machine as M
        r = M.readings()
        self.last_machine = r
        for f in M.findings(r, self.machine_hist):
            self.alert("machine:" + f["key"], f["title"], f["body"], urgency=f["urgency"], actions=f.get("actions"),
                       speak=f["title"] + "." if f["urgency"] == "urgent" else None, cool=f.get("cool", 3600))

    def _sense_tasks(self):
        """Google Tasks (what Gemini on the phone saved) -> todo.md, new ones announced. Free: no model."""
        from martin import gtasks
        if not gtasks.configured():
            return

        def new(title, due, notes):
            self.alert("gtask:" + _hash(title), "New task: " + title, (due + ". " if due else "") + "Saved from your phone.",
                       urgency="normal", cool=3600,
                       actions=[{"label": "Get me started", "request": f"Help me start: {title}. Give the smallest first step."}])
        try:
            r = gtasks.sync(on_new=new)
            if r["new"] and r["baseline"]:
                self.m.log({"event": "gtasks-baseline", "tasks": len(r["new"])})
        except Exception as e:
            print("gtasks:", repr(e)[:120], flush=True)

    def _sense_mail(self):
        from martin import briefing as B
        day = B.load()
        mails = day.get("emails") or []
        h = _hash("|".join(sorted(f"{e.get('from')}{e.get('subject')}" for e in mails)))
        today = datetime.now().strftime("%Y-%m-%d")
        if self.state.get("mail_day") != today:         # the morning brief already covered the first set
            self.state.update(mail_day=today, mail=h)
            self._save()
            return
        if mails and h != self.state.get("mail"):
            self.state["mail"] = h
            self._save()
            who = ", ".join(e.get("from", "") for e in mails[:2] if e.get("from"))
            self.alert("mail:" + h, f"{len(mails)} email{'s' if len(mails) != 1 else ''} need you", who, urgency="normal",
                       speak=f"{len(mails)} email{'s' if len(mails) != 1 else ''} need you, from {who}." if who else None,
                       actions=[{"label": "Read them", "request": "Go through the emails that need me and tell me what each one needs."}])

    def _sense_self(self):
        ears = getattr(self.m, "ears", None)
        if ears and not ears.running and ears.needed() and not ears.capturing:
            print("heartbeat: ears were down; restarting them", flush=True)
            self.m.log({"event": "heartbeat-heal", "what": "ears"})
            ears.ensure()

    # ---- alerts: an Island each ----
    def alert(self, key, title, body="", urgency="normal", actions=None, speak=None, island=True, cool=0, ttl=None):
        """Raise an alert. Returns it, or None if it's cooling down. urgency: low | normal | urgent
        ("low-voice" is a voice-only nudge: normal manners, no Island)."""
        now = time.time()
        with self.lock:
            if cool and now - self.state["seen"].get(key, 0) < cool:
                return None
            self.state["seen"][key] = now
            self.state["seen"] = {k: v for k, v in self.state["seen"].items() if now - v < 3 * 86400}
            self._save()
            level = "normal" if urgency == "low-voice" else urgency
            how = self.m.attention.delivery(level)
            a = {"id": key, "kind": "alert", "title": title, "body": body, "tone": TONE.get(level, "info"),
                 "urgency": level, "created": now, "actions": actions or [], "speak": speak,
                 "ttl": TTL.get(level, 0) if ttl is None else ttl, "held": how == "hold", "island": island}
            self.m.log({"event": "heartbeat-alert", "key": key[:40], "title": title, "how": how})
            if urgency == "low-voice" and how != "speak":
                return None                             # a voice-only nudge that can't be voiced is dropped
            if island:
                self.alerts[key] = a
            if how != "hold":
                self._release(a, how)
            # Reach out on chat as well as on the laptop.
            # chat_push_always (default on): you get the ping on your phone too, wherever you are.
            if urgency != "low-voice" and level != "low" and (
                    self.m.cfg.get("chat_push_always", True) or how == "hold" or level == "urgent"
                    or not self.m.attention.present()):
                self.m.chat_push(title, body, level, actions)
            return a

    def _release(self, a, how):
        a["held"] = False
        a["shown"] = time.time()
        if how == "speak" and a.get("speak"):
            self.m.say_line(a["speak"])
        self.m.push({"type": "tasks", "tasks": self.tasks()})

    def _flush_held(self):
        with self.lock:
            held = [a for a in self.alerts.values() if a["held"]]
        for a in held:
            how = self.m.attention.delivery(a["urgency"])
            if how != "hold":
                self._release(a, how)

    def _expire(self):
        now = time.time()
        with self.lock:
            gone = [k for k, a in self.alerts.items() if a["ttl"] and now - a.get("shown", a["created"]) > a["ttl"] and not a["held"]]
            for k in gone:
                del self.alerts[k]
        if gone:
            self.m.push({"type": "tasks", "tasks": self.tasks()})

    def tasks(self) -> list[dict]:
        """What the Island draws: one card per live, non-held alert."""
        with self.lock:
            return [{k: a[k] for k in ("id", "kind", "title", "body", "tone", "created", "actions")}
                    for a in sorted(self.alerts.values(), key=lambda x: x["created"])
                    if a["island"] and not a["held"]]

    def held(self) -> list[dict]:
        with self.lock:
            return [a for a in self.alerts.values() if a["held"]]

    def task_action(self, tid: str, action: str):
        """The user pressed a chip on an alert's Island."""
        with self.lock:
            a = self.alerts.get(tid)
        if not a:
            return
        chip = next((c for c in a["actions"] if c.get("id", c.get("label")) == action or c.get("label") == action), None)
        self.dismiss(tid)
        if not chip or action == "dismiss":
            return
        if chip.get("job"):
            self.m.jobs.show(chip["job"])
        elif chip.get("request"):
            threading.Thread(target=self.m.handle_text, args=(chip["request"],),
                             kwargs=dict(speak=True, source="island"), daemon=True).start()

    def dismiss(self, tid: str):
        with self.lock:
            self.alerts.pop(tid, None)
        self.m.push({"type": "tasks", "tasks": self.tasks()})

    # ---- watches: standing errands ----
    def _reload_watches(self):
        disk = self._read(WATCHES, None)
        if isinstance(disk, list) and disk != self.watches:
            self.watches = disk                     # edited by hand, or by the CLI

    def add_watch(self, title, instructions, every=0.0, daily="", at="", until=0.0, notify="change", silent=False,
                  connectors=False, hours="") -> dict:
        w = {"id": datetime.now().strftime("%m%d%H%M%S") + "-" + (re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:24] or "watch"),
             "title": title.strip()[:80], "instructions": instructions.strip(), "created": time.time(),
             "every": every or 0, "daily": daily or "", "once_at": 0.0, "until": until or 0.0, "notify": notify, "silent": bool(silent), "connectors": bool(connectors), "hours": hours or "",
             "active": True, "last_run": 0.0, "runs": 0, "last_said": "", "last_hash": "", "job": None}
        if at:
            try:
                w["once_at"] = datetime.fromisoformat(at).timestamp()
            except ValueError:
                pass
        if not (w["every"] or w["daily"] or w["once_at"]):
            w["every"] = 3600.0                     # no schedule given: hourly
        with self.lock:
            self.watches.append(w)
            self._save_watches()
        self.m.log({"event": "watch-add", "id": w["id"], "title": w["title"], "every": w["every"], "daily": w["daily"]})
        return w

    def find_watch(self, ref: str):
        ref = (ref or "").strip().lower()
        for w in self.watches:
            if w["id"] == ref:
                return w
        words = [x for x in re.findall(r"\w+", ref) if len(x) > 2]
        hits = [w for w in self.watches if words and all(x in w["title"].lower() for x in words)]
        return hits[0] if len(hits) == 1 else None

    def request(self, cmd: dict) -> dict:
        """The `martin watch ...` commands (cli.py), run inside the daemon."""
        act = cmd.get("action")
        if act == "add":
            if not str(cmd.get("instructions", "")).strip():
                return {"type": "watch_result", "ok": False, "text": "A watch needs instructions."}
            w = self.add_watch(str(cmd.get("title", "Watch")), str(cmd["instructions"]), float(cmd.get("every") or 0),
                               str(cmd.get("daily") or ""), str(cmd.get("at") or ""), float(cmd.get("until") or 0),
                               str(cmd.get("notify") or "change"), bool(cmd.get("silent")), bool(cmd.get("connectors")),
                               str(cmd.get("hours") or ""))
            self.last_sense = 0                     # evaluate right away
            return {"type": "watch_result", "ok": True, "text": f"Watching: {w['title']} ({self.describe_schedule(w)})", "id": w["id"]}
        w = self.find_watch(str(cmd.get("ref", "")))
        if act == "list":
            return {"type": "watch_result", "ok": True, "text": self.describe()}
        if not w:
            return {"type": "watch_result", "ok": False, "text": "No single watch matches that."}
        if act == "rm":
            with self.lock:
                self.watches = [x for x in self.watches if x is not w]
                self._save_watches()
            return {"type": "watch_result", "ok": True, "text": f"Stopped watching: {w['title']}"}
        if act in ("pause", "resume"):
            w["active"] = act == "resume"
            self._save_watches()
            return {"type": "watch_result", "ok": True, "text": f"{'Resumed' if w['active'] else 'Paused'}: {w['title']}"}
        if act == "run":
            self.run_watch(w)
            return {"type": "watch_result", "ok": True, "text": f"Checking now: {w['title']}"}
        return {"type": "watch_result", "ok": False, "text": "Unknown watch command."}

    @staticmethod
    def describe_schedule(w) -> str:
        if w.get("daily"):
            days, hhmm = parse_slot(w["daily"])
            if days:
                return "every " + ", ".join(DAYNAMES[d] for d in sorted(days)) + f" at {hhmm}"
            return f"every day at {w['daily']}"
        if w.get("once_at"):
            return "once, at " + datetime.fromtimestamp(w["once_at"]).strftime("%a %H:%M")
        e = w.get("every") or 0
        return "every " + (f"{round(e / 86400)} d" if e >= 86400 else f"{round(e / 3600, 1):g} h" if e >= 3600 else f"{round(e / 60)} min")

    def describe(self) -> str:
        if not self.watches:
            return "No standing watches."
        return "\n".join(f"{w['id']}  {w['title']}  [{self.describe_schedule(w)}"
                         f"{'' if w['active'] else ', paused'}]  last: {w.get('last_said') or 'nothing yet'}"
                         for w in self.watches)

    def speak_summary(self) -> str:
        live = [w for w in self.watches if w["active"]]
        return (f"I'm watching {len(live)} thing{'s' if len(live) != 1 else ''}: " + ", ".join(w["title"] for w in live[:4]) + ".") \
            if live else "I'm not watching anything right now."

    def _due(self, w, now) -> bool:
        if not w["active"]:
            return False
        if w.get("job"):
            j = self.m.jobs.jobs.get(w["job"])
            if j and j.status in ("queued", "running"):
                return False
            w["job"] = None                 # cancelled, or MARTIN restarted under it: check_done never came
        if w.get("until") and now > w["until"]:
            w["active"] = False
            return False
        if w.get("hours"):                              # only while he is awake, e.g. "14:00-02:00"
            a, b = (w["hours"].split("-") + [""])[:2]
            hhmm = datetime.fromtimestamp(now).strftime("%H:%M")
            if a and b and not ((a <= hhmm or hhmm < b) if a > b else (a <= hhmm < b)):
                return False
        if w.get("once_at"):
            return not w["runs"] and now >= w["once_at"]
        if w.get("daily"):
            slot = last_slot(w["daily"], now, w.get("created", 0.0))
            return bool(slot) and (w["last_run"] or 0) < slot
        return now - (w["last_run"] or w["created"] - (w.get("every") or 0) + 60) >= (w.get("every") or 3600)

    def run_due_watches(self):
        now = time.time()
        for w in list(self.watches):
            if self._due(w, now) and self._affordable(w, now):
                self.run_watch(w)
        for w in list(self.watches):                  # finished one-offs go away; expired ones too
            if (w.get("once_at") and w["runs"] and not w.get("job")) or (w.get("until") and now > w["until"] + 86400):
                self.watches.remove(w)
                self._save_watches()

    def _affordable(self, w, now) -> bool:
        """The budget for what he does on his own. A watch that has to wait is due again as soon as there is room."""
        if now < self.waiting.get(w["id"], 0):
            return False
        from martin import budget
        ok, why = budget.allow(self.m.cfg, w["id"])
        if ok:
            self.waiting.pop(w["id"], None)
            return True
        self.waiting[w["id"]] = now + 900
        self.m.log({"event": "budget-wait", "watch": w["id"], "why": why})
        if "limit" in why:                          # once a day, for all of them together
            self.alert("budget", "My own checks are waiting", why[0].upper() + why[1:] + ". What you ask for still runs.",
                       urgency="low", cool=20 * 3600)
        return False

    def run_watch(self, w):
        w["last_run"] = time.time()
        j = self.m.jobs.start(f"Check: {w['title']}", w["instructions"], kind="check", watch=w["id"],
                              connectors=bool(w.get("connectors")))
        w["job"] = j["id"]
        self._save_watches()

    # ---- results ----
    def last_said(self, watch_id) -> str:
        if watch_id == "_think":
            return self.state.get("last_think_said", "")
        w = next((x for x in self.watches if x["id"] == watch_id), None)
        return (w or {}).get("last_said", "")

    def check_done(self, j):
        """A silent check finished (jobs._announce): decide whether you hear of it."""
        raw = ""
        try:
            raw = (j.dir / "final.txt").read_text()
        except OSError:
            pass
        wid = getattr(j, "watch", None)
        w = next((x for x in self.watches if x["id"] == wid), None)
        if w:
            w["job"], w["runs"] = None, w["runs"] + 1
        if j.status != "done" or not raw.strip():
            if w:
                w["last_said"] = "(check failed: " + (j.error or "no answer")[:200] + ")"
                self._save_watches()
            self.m.log({"event": "check-failed", "watch": wid, "error": (j.error or "")[:200]})
            if w and w.get("once_at"):              # it won't come round again, and he is counting on it
                self.alert(f"watch:{wid}:failed", w["title"], "I couldn't do this check. " + (j.error or "There was no answer."))
            return
        r = parse_check(raw)
        key = f"watch:{wid}" if wid != "_think" else "think"
        title = w["title"] if w else "Heads-up"
        unchanged = bool(w) and w["notify"] == "change" and w.get("last_hash") == _hash(r["say"])
        if wid == "_think":
            self.state["last_think_said"] = r["say"] or "nothing"
            self._save()
        if w:
            w["last_said"] = r["say"] or "nothing"
            w["last_hash"] = _hash(r["say"]) if not r["nothing"] else w.get("last_hash", "")
            self._save_watches()
        self.m.log({"event": "check", "watch": wid, "nothing": r["nothing"], "unchanged": unchanged, "urgency": r["urgency"]})
        if r["nothing"] and not (w and w["notify"] == "always"):
            return
        if unchanged:
            return
        say = r["say"] or "Nothing new."
        if w and w.get("then") and not r["nothing"]:    # a mail trigger: what the user wanted done when it comes
            from martin import triggers
            t = next((t for t in triggers.load() if t.get("watch") == w["id"]), None)
            if t:
                triggers.fire(self.m, t, say)
                return
        acts = [{"id": f"a{i}", "label": a["label"], "request": a["request"]} for i, a in enumerate(r["actions"])]
        if getattr(j, "artifact", None):
            acts.insert(0, {"id": "show", "label": "Show", "job": j.id})
        self.alert(f"{key}:{time.time_ns()}", title, say, urgency=r["urgency"], actions=acts,
                   speak=None if (w and w.get("silent")) else say)

    # ---- dream: nightly memory tidy (OpenClaw's "dreaming"), while the user sleeps ----
    def maybe_dream(self, force: bool = False):
        if not (self.m.cfg.get("dream", True) or force):
            return
        today = datetime.now().strftime("%Y-%m-%d")
        if not force:
            slot = last_slot(str(self.m.cfg.get("dream_at", "03:30")), time.time(), 0.0)
            if not slot or self.state.get("dream_day") == today:
                return
            if self.m.attention.present() and not self.m.attention._night():
                return                                  # he's up and about: wait for a quiet moment
        if any(str(getattr(j, "title", "")).startswith("Dream") and j.status in ("queued", "running") for j in self.m.jobs.jobs.values()):
            return
        from martin import budget
        if not force and not budget.allow(self.m.cfg)[0]:
            return
        self.state["dream_day"] = today
        self._save()
        self.m.jobs.start("Dream: tidy memory", DREAM_PROMPT)

    # ---- think: a rare, cheap check-in ----
    def maybe_think(self, force=False):
        if not (self.m.cfg.get("heartbeat_think", True) or force):
            return
        now = time.time()
        gap = float(self.m.cfg.get("heartbeat_think_minutes", 120)) * 60
        if not force and (now - self.last_think_job < gap or now - self.started < 600):
            return
        if not force and (not self.m.attention.present() or self.m.attention.current_mode() == "quiet"):
            return
        if any(getattr(j, "watch", None) == "_think" and j.status in ("queued", "running") for j in self.m.jobs.jobs.values()):
            return
        items = self.open_items()
        if not items and not force:
            return
        from martin import budget
        if not force and not budget.allow(self.m.cfg)[0]:
            return
        self.last_think_job = now
        checklist = ""
        try:
            checklist = CHECKLIST.read_text()
        except OSError:
            pass
        prompt = ("Check in on the user's machine and life, quietly, the way a good assistant glances over the day.\n"
                  "Open items MARTIN knows of:\n" + "\n".join("- " + i for i in items) +
                  "\n\nThe user's standing checklist (heartbeat.md):\n" + checklist + self._goal() +
                  "\n\nDecide whether anything here genuinely needs the user's attention right now. Use your read-only tools "
                  "(files, git status, the web, ~/Martin/memory, `martin job list`, `martin watch list`) only as far as needed. "
                  "If nothing needs them, answer NOTHING. Do not repeat what you said last time unless it changed.")
        self.m.jobs.start("Check-in", prompt, kind="check", watch="_think")

    @staticmethod
    def _goal() -> str:
        try:
            g = (MEM / "goal.md").read_text().strip()
            return "\n\nThe one goal that matters to the user right now (memory/goal.md): " + g.replace("# Current goal", "").strip() if g else ""
        except OSError:
            return ""

    def open_items(self) -> list[str]:
        """What a check-in has to think about: held alerts, finished work not yet seen, the checklist."""
        items = [f"held alert: {a['title']}: {a['body']}" for a in self.held()]
        now = time.time()
        for j in self.m.jobs.jobs.values():
            if getattr(j, "kind", "job") == "job" and j.status in ("done", "failed") and now - (j.finished or 0) < 6 * 3600:
                items.append(f"job {j.status}: {j.title}")
        try:
            lines = [l for l in CHECKLIST.read_text().splitlines() if l.strip().startswith("-")]
            if len(lines) > 1 or (lines and "still waiting on me" not in lines[0]):
                items.append(f"the user's checklist has {len(lines)} item(s)")
        except OSError:
            pass
        return items

    def status(self) -> dict:
        return {"enabled": self.enabled(), "ticks": self.ticks, "watches": len(self.watches),
                "alerts": len(self.alerts), "held": len(self.held()), "last_sense": self.last_sense,
                "last_think": self.last_think_job, "mode": self.m.attention.current_mode()}
