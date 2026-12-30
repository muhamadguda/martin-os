#!/usr/bin/env python3
"""Checks that break off run again and say why; jobs that may have changed something don't. No model, no daemon."""
import json, os, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import heartbeat as H, host, jobs as J  # noqa: E402

FAKE = '''import json, os, sys
sys.stdin.readline()
how = os.environ["FAKE"]
if how == "crash":
    print("some detail", file=sys.stderr); print("Error: out of memory", file=sys.stderr); sys.exit(3)
if how == "silent": sys.exit(5)
r = {"ok": ("success", "NOTHING"), "empty": ("success", ""), "turns": ("error_max_turns", ""),
     "offline": ("success", "API Error: Unable to connect to API (ENOTFOUND)"),
     "signin": ("success", "Failed to authenticate"), "refused": ("success", "API Error: 400 bad request")}[how]
print(json.dumps({"type": "result", "subtype": r[0], "is_error": how not in ("ok", "empty"), "result": r[1]}), flush=True)
'''
said = []


class Daemon:
    cfg = {}
    islands, state = [], "busy"
    attention = SimpleNamespace(present=lambda: True)
    heartbeat = SimpleNamespace(last_said=lambda w: "", check_done=lambda j: said.append((j.id, j.status, j.error)))
    def situation(self): return ""
    def __getattr__(self, name): return lambda *a, **k: None


with tempfile.TemporaryDirectory() as temp:
    home = Path(temp); (home / "Martin").mkdir(); (home / "fake.py").write_text(FAKE)
    with patch.object(J, "ROOT", home / "jobs"), patch.object(J, "HOME", home), patch.object(J, "_later", lambda *a: None), \
            patch.object(J.Jobs, "_pump", lambda self: None), patch.object(J.Jobs, "_run_codex", lambda *a: None), \
            patch.object(host, "claude_bin", lambda: sys.executable), \
            patch.object(J, "_nice", lambda cmd: [sys.executable, str(home / "fake.py")]):
        jobs = J.Jobs(Daemon())

        def run(how, kind="check", job=None):
            j = job or jobs.jobs[jobs.start(f"{how} {kind}", "look", kind=kind)["id"]]
            j.status, j.started = "running", time.time()
            with patch.dict(os.environ, FAKE=how):
                jobs._run(j)
            return j

        assert run("ok").status == "done"
        for how, why in (("crash", "Claude stopped: Error: out of memory"), ("silent", "Claude quit before answering (exit code 5)"),
                         ("empty", "Claude finished without an answer"), ("turns", "Claude stopped: error_max_turns"),
                         ("refused", "Claude stopped: API Error: 400 bad request")):
            j = run(how)                                    # the first time it only waits a minute, unannounced
            assert j.status == "queued" and j.not_before > time.time() + 30 and not any(s[0] == j.id for s in said), (how, j.status)
            run(how, job=j)                                 # the second time it says why
            assert j.status == "failed" and j.error == why and said[-1] == (j.id, "failed", why), (how, j.error)
        j = run("crash"); run("ok", job=j)
        assert j.status == "done" and not j.error
        for how, what in (("offline", "the internet"), ("signin", "the Claude sign-in")):
            j = run(how)
            assert j.status == "queued" and what in j.activity, j.activity
        j = run("crash", kind="job")                        # it may have sent or changed something: never by itself
        assert j.status == "failed" and "out of memory" in j.error

        # A restart under a running check runs it again, once. A job, or a check from long ago, stays stopped.
        jobs.jobs.clear()
        now, made = time.time(), {}
        for name, kind, retries, started in (("fresh", "check", 0, now), ("again", "check", 1, now),
                                             ("old", "check", 0, now - 7 * 3600), ("work", "job", 0, now)):
            j = made[name] = jobs.jobs[jobs.start(name, "look", kind=kind)["id"]]
            j.status, j.retries, j.started = "running", retries, started
            j.save()
        after = J.Jobs(Daemon()).jobs
        assert {n: after[j.id].status for n, j in made.items()} == dict(fresh="queued", again="failed", old="failed", work="failed")

# A one-off check that failed is told, a repeating one waits for its next time.
told = []
hb = SimpleNamespace(watches=[dict(id="a", title="Call the bank", once_at=1, runs=0), dict(id="b", title="News", daily="09:00", runs=0)],
                     _save_watches=lambda: None, m=SimpleNamespace(log=lambda e: None), alert=lambda key, title, body: told.append((title, body)))
for w in "ab":
    H.Heartbeat.check_done(hb, SimpleNamespace(dir=Path("nowhere"), watch=w, status="failed", error="Claude stopped: x"))
assert told == [("Call the bank", "I couldn't do this check. Claude stopped: x")], told
print("PASS checks retry once with the real reason, wait out lost connections, survive a restart; jobs never rerun; one-offs are told")
