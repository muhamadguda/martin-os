#!/usr/bin/env python3
"""Offline checks for attention.py and heartbeat.py: no daemon, no model, no services.

  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/heartbeat_check.py

State files are redirected into a temp dir; nothing in ~/Martin is touched.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from martin import attention as A, heartbeat as H  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="heartbeat-check-"))
A.STATE = TMP / "attention.json"
H.MEM, H.WATCHES, H.CHECKLIST, H.STATE = TMP, TMP / "watches.json", TMP / "heartbeat.md", TMP / "hb.json"

fails = []


def check(name, cond, extra=""):
    print(("PASS" if cond else "FAIL") + ": " + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


class FakeJobs:
    def __init__(self):
        self.jobs, self.started = {}, []

    def start(self, title, instructions, kind="job", model=None, effort=None, watch=None, connectors=False):
        j = {"id": f"job{len(self.started)}", "title": title, "kind": kind, "watch": watch}
        self.started.append(j)
        self.jobs[j["id"]] = SimpleNamespace(status="running", kind=kind, watch=watch)
        return j

    def pending(self, j):
        return getattr(j, "pend", [])

    def show(self, ref):
        self.shown = ref


class FakeFocus:
    since = 0.0
    win = None

    def active(self):
        return self.win


class FakeM:
    ambient = type("Ambient", (), {"locked_since": None, "curtain": staticmethod(lambda: False)})
    def __init__(self):
        self.cfg, self.name, self.last_talk, self.state = {}, "Martin", 0.0, "idle"
        self.focus, self.is_locked, self.jobs, self.events, self.said, self.pushed, self.asked = FakeFocus(), False, FakeJobs(), [], [], [], []
        self.chats = []
        self.attention = A.Attention(self)
        self.heartbeat = H.Heartbeat(self)

    def chat_push(self, title, body="", urgency="normal", actions=None):
        self.chats.append((title, urgency)); return True
    def locked(self): return self.is_locked
    def log(self, e): self.events.append(e)
    def push(self, *a): self.pushed.append(a)
    def say_line(self, t): self.said.append(t)
    def handle_text(self, text, **kw): self.asked.append(text)


# keep the environment out of it: no D-Bus calls
A.media_playing = lambda: False
m = FakeM()
a, hb = m.attention, m.heartbeat

# ---- parsing ----
check("every parses", H.parse_every("30m") == 1800 and H.parse_every("2h") == 7200 and H.parse_every("90") == 5400
      and H.parse_every("1d") == 86400 and H.parse_every("nonsense") == 0)
r = H.parse_check("The build failed on main.\nURGENCY: urgent\nACTION: Look | Check why the build failed\nACTION: Retry | Rerun the build")
check("check reply parses", not r["nothing"] and r["urgency"] == "urgent" and len(r["actions"]) == 2
      and r["say"] == "The build failed on main." and r["actions"][0]["request"] == "Check why the build failed", r)
check("NOTHING is nothing", H.parse_check("NOTHING")["nothing"] and H.parse_check("Nothing.\n")["nothing"]
      and H.parse_check("")["nothing"] and not H.parse_check("Nothing here matches, but a disk is full.")["nothing"])

# ---- follow-up window ----
a._night = lambda: False
secs = lambda heard, reply, route="brain", **kw: a.followup_secs(heard, reply, route, **kw)
check("'Done.' after a command: stop listening", secs("open firefox", "Done.", "local") == 0)
check("a volume tweak: a short grace", 0 < secs("set the volume to 30", "Volume set to thirty percent.", "local") <= 5)
check("a question: long window", secs("recommend a film", "Want me to pick one for tonight?") >= 12)
check("options on screen: longest", secs("compare coffee machines", "Here are three.", options=True) >= 20)
short = secs("what is tcp", "A reliable transport protocol.")
long_ = secs("explain tcp", " ".join(["word"] * 60) + ".")
check("an answer's window scales with its length", 5 <= short < long_ <= 10, f"{short} {long_}")
for _ in range(4):
    a.note_exchange()
check("a conversation in full swing widens it", secs("and then?", "It does.") >= 10 and a.momentum() == 4)
check("but a bare ack still stops", secs("thanks", "Anytime.", "local") == 0)
a.exchanges.clear()
FakeFocus.win = {"app": "Zoom", "title": "Weekly sync", "class": "zoom", "fullscreen": False}
check("in a meeting: no follow-up after an answer", secs("what time is it", "It is nine fifteen in the evening, quite late.") == 0)
check("in a meeting a question is still waited for", secs("book it", "Which room do you want?") >= 12)
FakeFocus.win = {"app": "mpv", "title": "movie.mkv", "class": "mpv", "fullscreen": True}
check("fullscreen video keeps it short", secs("what's the weather", "Clear and mild tonight, about eighteen degrees.") <= 4)
FakeFocus.win = None
a._night = lambda: True
check("late at night: short", secs("what's the weather", " ".join(["word"] * 60) + ".") <= 5)
a._night = lambda: False

# ---- the policy learns ----
a.stats = {}
a.last = {}
for _ in range(6):
    a.followup_secs("set volume", "Done.", "local")        # ack: 0 s, nothing to learn from
    a.followup_result(True)
check("no window, nothing learned", "ack" not in a.stats)
for _ in range(6):
    secs("set the volume to 30", "Volume set.", "local")
    a.followup_result(False)
w_ignored = secs("set the volume to 30", "Volume set.", "local")
a.stats = {}
for _ in range(6):
    secs("set the volume to 30", "Volume set.", "local")
    a.followup_result(True)
w_used = secs("set the volume to 30", "Volume set.", "local")
check("a follow-up you keep using widens, one you ignore narrows", w_used > w_ignored, f"{w_used} vs {w_ignored}")

# ---- voice modes ----
check("quiet for an hour", a.intent("be quiet for an hour") and a.mode == "quiet" and 3500 < a.until - time.time() < 3700)
check("quiet: no follow-up, but a question still gets one", secs("x", "Done.", "local") == 0 and secs("x", "Shall I go on?") >= 12)
check("'I'm back' resumes", a.intent("I'm back") and a.mode == "auto")
check("half an hour", (a.intent("do not disturb for half an hour"), 1700 < a.until - time.time() < 1900)[1])
a.set_mode("auto")
check("engaged: long windows", a.intent("keep listening") and secs("x", "Done.", "local") >= 25)
a.ended()
check("'that's all' ends engaged", a.mode == "auto")
check("ordinary talk isn't a mode change", a.intent("let's talk about the lease") is None and a.intent("I'm working on it") is None
      and a.mode == "auto")
a.set_mode("quiet", 1)
a.until = time.time() - 1
check("quiet runs out by itself", a.current_mode() == "auto")

# ---- overheard ----
tv = "and then the committee decided that the budget for next year would be split between the three departments " \
     "according to their headcount which of course nobody had expected at all"
check("a long unaddressed run in the open window is the room", a.overheard(tv, True))
check("not after the wake word", not a.overheard(tv, False))
check("a question or my name is for me", not a.overheard(tv + "?", True) and not a.overheard("martin " + tv, True))
check("a request is for me", not a.overheard("please open the document about the budget for next year and read me the part " * 3, True))

# ---- delivery ----
check("idle, present, normal: speak", a.delivery("normal") == "speak")
check("low: show only", a.delivery("low") == "show")
m.state = "thinking"
check("mid-exchange: show, never speak", a.delivery("urgent") == "show" and a.delivery("low") == "hold")
m.state = "idle"
m.is_locked = True
check("locked: hold", a.delivery("urgent") == "hold")
m.is_locked = False
FakeFocus.win = {"app": "Zoom", "title": "Sync", "class": "zoom", "fullscreen": False}
check("meeting: hold, urgent shows", a.delivery("normal") == "hold" and a.delivery("urgent") == "show")
FakeFocus.win = None
a.set_mode("quiet", 30)
check("quiet: hold, urgent shows", a.delivery("normal") == "hold" and a.delivery("urgent") == "show")
a.set_mode("auto")
m.last_talk = time.time()
check("present when you just talked", a.present())
m.last_talk, FakeFocus.since = 0.0, 0.0
check("not present when you haven't touched anything", not a.present())

# ---- watches ----
now = time.time()
w1 = hb.add_watch("Build", "Check the CI build", every=1800)
w2 = hb.add_watch("Rate", "Check the dollar rate", daily="00:01")
w3 = hb.add_watch("Once", "One errand", at=datetime.fromtimestamp(now - 5).isoformat())
w4 = hb.add_watch("Later", "Later errand", at=datetime.fromtimestamp(now + 3600).isoformat())
w5 = hb.add_watch("Never", "x", every=60, until=now - 10)
check("an every-watch is due only once its interval passed", not hb._due(w1, now) and hb._due(w1, now + 1900))
check("a daily watch is due after its time, once a day", hb._due(w2, now) and not hb._due(dict(w2, last_run=now), now))
check("a one-off is due when its time comes, once", hb._due(w3, now) and not hb._due(dict(w3, runs=1), now) and not hb._due(w4, now))
check("an expired watch stops", not hb._due(w5, now) and not w5["active"])
for status, due in (("running", False), ("queued", False), ("cancelled", True), ("failed", True), (None, True)):
    m.jobs.jobs = {"old": SimpleNamespace(status=status)} if status else {}
    check(f"a watch whose last job is {status or 'gone'} is {'due again' if due else 'left alone'}",
          hb._due(dict(w1, job="old"), now + 1900) == due)
m.jobs.jobs.clear()
check("watches persist", len(json.loads(H.WATCHES.read_text())) == 5)
hb.run_due_watches()
ran = {j["watch"] for j in m.jobs.started}
check("due watches start silent checks, on the check lane", ran == {w2["id"], w3["id"]}
      and all(j["kind"] == "check" for j in m.jobs.started), ran)
hb.run_due_watches()
check("a running check isn't started twice", len(m.jobs.started) == 2)
check("find by words, ambiguity is refused", hb.find_watch("build") is w1 and hb.find_watch("zzz") is None)
res = hb.request({"action": "rm", "ref": w4["id"]})
check("rm", res["ok"] and hb.find_watch(w4["id"]) is None)
res = hb.request({"action": "pause", "ref": "rate"})
check("pause", res["ok"] and not w2["active"])

# ---- results: NOTHING is silent, news is an Island ----
def finish(watch, raw, status="done", artifact=None):
    d = TMP / f"job-{watch}-{time.time_ns()}"
    d.mkdir()
    (d / "final.txt").write_text(raw)
    hb.check_done(SimpleNamespace(dir=d, status=status, watch=watch, error="", id="j", artifact=artifact))

w1["job"] = "x"
finish(w1["id"], "NOTHING")
check("NOTHING: no alert, no voice", not hb.tasks() and not m.said and w1["runs"] == 1 and w1["job"] is None)
finish(w1["id"], "The build on main is red.\nURGENCY: urgent\nACTION: Look | Find out why the build is red")
t = hb.tasks()
check("news: an Island with its buttons, and one spoken line", len(t) == 1 and t[0]["title"] == "Build"
      and t[0]["tone"] == "urgent" and t[0]["actions"][0]["label"] == "Look" and m.said == ["The build on main is red."], t)
finish(w1["id"], "The build on main is red.\nURGENCY: urgent")
check("same news twice is not news", len(hb.tasks()) == 1 and len(m.said) == 1)
finish(w1["id"], "The build is green again.\nURGENCY: low")
check("a change is", len(hb.tasks()) == 2)
tid = t[0]["id"]
hb.task_action(tid, "a0")
time.sleep(0.15)
check("a button runs its request and clears the Island", m.asked == ["Find out why the build is red"]
      and all(x["id"] != tid for x in hb.tasks()), m.asked)
hb.dismiss(hb.tasks()[0]["id"])
check("dismiss", not hb.tasks())
finish(w1["id"], "", status="failed")
check("a failed check stays silent", not hb.tasks())

# ---- alerts: cooldown, hold, flush, expiry ----
hb.state["seen"] = {}
al = hb.alert("disk", "Disk almost full", "95% used.", speak="The disk is almost full.", cool=3600)
check("an alert speaks once", al and m.said[-1] == "The disk is almost full.")
check("and cools down", hb.alert("disk", "Disk almost full", "95% used.", cool=3600) is None)
m.is_locked = True
held = hb.alert("units:x", "A service failed", "foo", speak="foo failed.")
check("locked: held, not drawn, not spoken", held["held"] and all(x["id"] != "units:x" for x in hb.tasks()) and m.said[-1] != "foo failed.")
check("held items feed the check-in", any("A service failed" in i for i in hb.open_items()))
check("locked: he reaches out on chat instead", ("A service failed", "normal") in m.chats)
n_chats = len(m.chats)
hb.alert("lowone2", "FYI", "x", urgency="low")
check("a low-urgency alert never pings chat", len(m.chats) == n_chats)
m.is_locked = False
hb._flush_held()
check("unlocked: it appears, and is spoken", any(x["id"] == "units:x" for x in hb.tasks()) and m.said[-1] == "foo failed.")
hb.alerts["disk"]["shown"] -= 1800 + 1
hb._expire()
check("a normal alert expires after hours, a low one after minutes",
      hb.alerts["disk"]["ttl"] == 4 * 3600 and hb.alert("lowone", "FYI", "x", urgency="low")["ttl"] == 1800)
nudge = hb.alert("jobprog:x", "Job", "Still on it.", island=False, speak="Still on it.", urgency="low-voice")
check("a voice nudge has no Island", nudge and "jobprog:x" not in hb.alerts and m.said[-1] == "Still on it.")
m.is_locked = True
check("a voice nudge that can't be voiced is dropped", hb.alert("jobprog:y", "Job", "x", island=False, speak="x", urgency="low-voice") is None)
m.is_locked = False

# ---- watch schedules: weekdays, no early firing, one catch-up; silent watches ----
from datetime import datetime as _dt
now_ = _dt(2026, 10, 6, 5, 35).timestamp()                       # a Tuesday
check("weekday slots parse", H.parse_slot("mon,thu 17:30") == ({0, 3}, "17:30") and H.parse_slot("9:05") == (set(), "09:05")
      and H.parse_slot("someday 09:00") == (set(), ""))
check("a new weekly watch does not fire for a slot before it existed", H.last_slot("mon 09:00", now_, created=now_ - 60) == 0.0
      and H.last_slot("08:00", now_, created=now_ - 60) == 0.0)
check("a weekly watch catches up once on a missed slot",
      _dt.fromtimestamp(H.last_slot("mon 09:00", now_, created=now_ - 10 * 86400)) == _dt(2026, 10, 5, 9, 0)
      and _dt.fromtimestamp(H.last_slot("tue 05:00", now_, created=now_ - 10 * 86400)) == _dt(2026, 10, 6, 5, 0))
check("a daily watch added after its time runs once right away",
      _dt.fromtimestamp(H.last_slot("05:00", now_, created=now_ - 60)) == _dt(2026, 10, 6, 5, 0))
sw = hb.add_watch("Quiet digest", "x", daily="mon 09:00", silent=True)
check("a watch can be silent and weekly", sw["silent"] and hb.describe_schedule(sw) == "every Monday at 09:00")
hb.watches.remove(sw)

# ---- presence: how he looks from the phone ----
import types as _types
m.last_talk = time.time()                                    # you are around
check("presence: online at the laptop", m.attention.presence()["status"] == "online")
m.jobs.jobs = {"j1": _types.SimpleNamespace(kind="job", status="running")}
check("presence: working on a task", m.attention.presence()["status"] == "working" and "1 task" in m.attention.presence()["detail"])
m.jobs.jobs = {}
m.is_locked = True
check("presence: away when the laptop is locked", m.attention.presence()["status"] == "away")
m.is_locked = False
m.attention.set_mode("quiet", 30)
check("presence: busy in quiet mode", m.attention.presence()["status"] == "busy" and "urgent only" in m.attention.presence()["detail"])
m.attention.set_mode("auto")
m.focus.win = {"class": "zoom", "app": "zoom", "title": "Zoom Meeting"}
check("presence: on a call in a meeting", m.attention.presence()["status"] == "call")
m.focus.win = None
m.last_talk = 0.0
check("presence: away when you have not been around", m.attention.presence()["status"] == "away")

check("a stray NOTHING after a real report is dropped", H.parse_check("Triaged 15 emails.\nURGENCY: normal\nNOTHING")["say"] == "Triaged 15 emails."
      and H.parse_check("NOTHING")["nothing"])

# ---- the nightly dream: once a day, only when it is time and he is away ----
m.cfg["dream_at"] = "00:00"
m.jobs.started.clear()
hb.state.pop("dream_day", None)
m.last_talk = 0.0
hb.maybe_dream()
check("the dream job starts once the slot has passed", [j["title"] for j in m.jobs.started] == ["Dream: tidy memory"])
hb.maybe_dream()
check("and only once a day", len(m.jobs.started) == 1)
m.cfg["dream"] = False; hb.state.pop("dream_day", None); hb.maybe_dream()
check("it can be switched off", len(m.jobs.started) == 1)
m.cfg["dream"] = True
hb.state["dream_day"] = "1999-01-01"; m.last_talk = time.time(); m.cfg["quiet_hours"] = "23:00-23:01"; m.is_locked = False
hb.maybe_dream()
check("it waits while he is around and it is not the night", len(m.jobs.started) == 1)
m.cfg["quiet_hours"] = "23:00-07:00"; m.last_talk = 0.0

# ---- the user's week: sleep, shift, wind-down, weekend ----
m.cfg.update(quiet_hours="02:30-13:30", shift="16:00-01:00", shift_days="mon,tue,wed,thu,fri", social_hours="01:00-02:00")
def _shift(y, mo, d, h, mi): return m.attention.on_shift(_dt(y, mo, d, h, mi))
check("on shift weekday evening, off just before it", _shift(2026, 10, 6, 17, 0) and not _shift(2026, 10, 6, 15, 59))
check("a shift runs past midnight and ends at 01:00", _shift(2026, 10, 7, 0, 30) and not _shift(2026, 10, 7, 1, 0))
check("Friday's shift ends early Saturday; no shift Saturday evening or on the weekend's nights",
      _shift(2026, 10, 10, 0, 30) and not _shift(2026, 10, 10, 17, 0) and not _shift(2026, 10, 11, 0, 30) and not _shift(2026, 10, 12, 0, 30))
m.cfg.pop("shift"); m.cfg.pop("social_hours"); m.cfg["quiet_hours"] = "23:00-07:00"

# ---- a check while Claude is signed out or out of quota: it waits, quietly ----
from martin import jobs as J  # noqa: E402
J.ROOT = TMP / "jobs"
J._later = lambda *a: None
real = J.Jobs(m)
m.cue, m.notice = (lambda *a: None), (lambda *a, **k: m.events.append({"event": "notice"}))
m.situation = lambda: ""
def _signed_out(j, prompt):
    real.unavailable[j.id] = "the Claude sign-in"
real._run_claude = _signed_out
real._pump = lambda: None
J.shutil = SimpleNamespace(which=lambda n: str(TMP / "no-codex"))
m.events.clear()
j = J.Job(real.start("Check: news", "x", kind="check", watch="w") | {"instructions": "x", "watch": "w"})
j.status, real.jobs[j.id] = "running", j
real._run(j)
check("a check waits for the sign-in instead of failing, without a notice",
      j.status == "queued" and "sign-in" in j.activity and j.not_before > time.time() + 1700
      and not any(e["event"] == "notice" for e in m.events), f"{j.status} {j.activity}")
j.status, j.retries = "running", 8
real._run(j)
check("and says why when it gives up", j.status == "failed" and "sign-in" in j.error, j.error)

# ---- the read-only check gate (cli.py gate-hook under MARTIN_CHECK) ----
def gate(tool, inp, check_dir):
    env = dict(os.environ, MARTIN_CHECK=check_dir)
    out = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from martin.cli import run; run()" % str(ROOT), "gate-hook"],
                         input=json.dumps({"tool_name": tool, "tool_input": inp}), capture_output=True, text=True, env=env, timeout=30)
    try:
        return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"]
    except (ValueError, KeyError):
        return "error: " + out.stdout + out.stderr


d = str(TMP / "job")
check("a check may read and search", gate("Read", {"file_path": "/etc/hostname"}, d) == "allow"
      and gate("Bash", {"command": "ls ~/Martin"}, d) == "allow")
check("a check may not delete or push", gate("Bash", {"command": "rm -rf ~/src"}, d) == "deny"
      and gate("Bash", {"command": "git push origin main"}, d) == "deny")
check("a check may write only in its own folder", gate("Write", {"file_path": d + "/note.txt"}, d) == "allow"
      and gate("Write", {"file_path": str(Path.home() / "x.txt")}, d) == "deny")

print()
print("FAILED: " + ", ".join(fails) if fails else "PASS: heartbeat and attention")
sys.exit(1 if fails else 0)
