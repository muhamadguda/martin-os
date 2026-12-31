"""Background jobs: MARTIN works on something big while he keeps talking to you.

"Research the best espresso machines under 15,000 EGP and tell me when you're done" becomes
a job: a separate headless brain run (Claude; Codex if Claude is unavailable) in MARTIN's
home, with his persona, skills and confirmation gate, but told it's working in the
background — no speaking or windows, with asynchronous user decisions. The conversation stays free.

  running   the Island shows the job (title, what it's doing now, elapsed); `martin job list`
  done      a notice with Show / Dismiss; if MARTIN is idle he says it in one line
            ("The espresso research is done."); the result is an artifact, shown on demand
  failed    a notice with the reason; `martin job log <id>` has the full trace

Started by the brain (`martin job start "<title>" "<instructions>"`, see persona.py), by you
from the CLI, or by voice through the brain. Jobs live in ~/Martin/jobs/<id>/ (job.json,
result.json, trace.jsonl, pending.json). JobTalk supplies steering, questions, approvals
and details (see docs/job-talk.md). At most `jobs_parallel` run at once; the rest wait.

A job of kind "check" is the heartbeat's silent errand (heartbeat.py): a cheap, read-only
run that answers NOTHING or a line worth telling you. Checks have their own lane (one at a
time, never taking a slot from a real job), don't show on the Island unless they run long,
and are never announced here: heartbeat.check_done() decides whether you hear about it.

Config: jobs_parallel = 2, jobs_model = "auto" (budget.pick), jobs_effort = "medium",
heartbeat_model = "haiku" (checks).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import shlex
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path


def _nice(cmd):
    """Background jobs run at low priority so the voice loop (ears, transcription, speech) always wins the CPU."""
    n = shutil.which("nice")
    return [n, "-n", "10", *cmd] if n else cmd

from martin import host
from martin.job_talk import JobTalk

HOME = Path.home()
ROOT = HOME / "Martin" / "jobs"

RULES = """You are working on a BACKGROUND JOB for the user. They are not waiting in this conversation
and can answer asynchronously. Make sensible assumptions where possible.
- If a product decision cannot be inferred, use `martin job ask "<question>"`.
  Continue independent work meanwhile; MARTIN will deliver the answer in a later turn.
- If the gate says approval is waiting, continue other work. Retry only the exact
  action when MARTIN tells you the user approved it. Never approve your own actions.
- Never speak, notify or put anything on screen: no `martin say`, no `martin martifact`,
  no notify-send, no opening windows. MARTIN announces the result himself.
- Do the work properly (research several good sources, check your numbers, write clearly).
- When finished, write the result as a Martifact JSON file to {result} (format: the docstring
  of ~/src/martin/martin/artifacts.py — title, subtitle, blocks: text/table/chart/options/
  sources/images). Make it the best possible answer to look at.
- Don't start other background jobs (`martin job start` is refused inside a job).
- Your final message: one or two plain sentences MARTIN can say out loud about the outcome
  (no markdown, no lists)."""


HELPER_RULES = """You are MARTIN's connector helper: a short-lived session that has the claude.ai connectors (Gmail, Drive,
Vercel, Supabase, Hugging Face, DataCamp, Spotify, Indeed...) which MARTIN's main conversation does not carry. Do the task
below and reply with the answer only: plain sentences, under 150 words, no markdown, the most important thing first.
Read-only unless the task explicitly asks you to act; anything that changes or sends passes MARTIN's gate as usual.
If a connector isn't connected or fails, say exactly which one and why, in one line."""

CHECK_RULES = """You are running a SILENT CHECK for the user: a standing errand MARTIN does on his own.
The user is not waiting and nothing here should reach them unless it truly needs them.
- Read-only. Look, search, read, compare. Never change, send, delete, install or message anything.
- Be quick: a handful of steps, not a research project.
- Last time this check said: {last}
- If there is nothing new that needs the user's attention, reply with exactly: NOTHING
- Otherwise reply with one or two plain sentences MARTIN can say out loud (no markdown, no lists),
  most important first. Then, each on its own line:
    URGENCY: low|normal|urgent      (urgent = something is breaking or about to be missed)
    ACTION: <short button label> | <the request MARTIN should carry out if the user says yes>
  (at most two ACTION lines, only when there is a sensible next step)."""


def _now():
    return time.time()


class Job:
    def __init__(self, d: dict):
        self.__dict__.update(d)
        self._save_lock=threading.RLock()

    @property
    def dir(self) -> Path:
        return ROOT / self.id

    def save(self):
        with self._save_lock:self._save()

    def _save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "job.json.tmp"
        fd=os.open(tmp,os.O_CREAT | os.O_WRONLY | os.O_TRUNC,0o600)
        host.private(fd)
        with os.fdopen(fd,"w") as stream:json.dump(self.public(full=True),stream,ensure_ascii=False,indent=1)
        tmp.replace(self.dir / "job.json")

    def public(self, full=False) -> dict:
        keys = ["id", "title", "status", "created", "started", "finished", "activity", "steps",
                "summary", "brain", "error", "artifact", "not_before", "retries", "kind", "policy", "working_dir", "mission", "connectors"]
        if full:
            keys += ["instructions", "pid", "cwd", "model", "effort", "watch", "observed_plan", "own", "used_model", "goal", "one"]
        return {k: getattr(self, k, None) for k in keys}


def slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    return f"{datetime.now():%Y%m%d-%H%M%S}-{s or 'job'}"


class Jobs(JobTalk):
    def __init__(self, m):
        self.m = m                     # the daemon: cfg, push, notice, speak, state, show_artifact
        self.lock = threading.Lock()
        self.jobs: dict[str, Job] = {}
        self.procs: dict[str, subprocess.Popen] = {}
        self.unavailable: dict[str, str] = {}           # job id: what Claude is waiting for
        self._last_push = 0.0
        self._init_talk()
        self._load()
        for j in self.jobs.values():                    # queued before a restart: pick them up again
            if j.status == "queued":
                _later(max(5.0, (getattr(j, "not_before", None) or 0) - _now() + 5), self._pump)

    # ---- persistence ----
    def _load(self):
        ROOT.mkdir(parents=True, exist_ok=True)
        for f in sorted(ROOT.glob("*/job.json"))[-40:]:
            try:
                j = Job(json.loads(f.read_text()))
            except (OSError, ValueError):
                continue
            if j.status == "running" and getattr(j, "kind", None) == "check" and not getattr(j, "retries", 0) \
                    and _now() - (j.started or 0) < 6 * 3600:
                # A check only reads, so it can simply run again. Once: it may be what brought MARTIN down.
                j.status, j.pid, j.retries, j.activity = "queued", None, 1, "Interrupted by a restart, running again"
                j.save()
            elif j.status == "running":                 # the daemon restarted under it
                j.status, j.error, j.finished = "failed", "MARTIN restarted while this was running", _now()
                j.save()
            self.jobs[j.id] = j
            self.pending(j, True)

    def list(self, recent_hours=24) -> list[dict]:
        cut = _now() - recent_hours * 3600
        js = [j for j in self.jobs.values() if j.status in ("running", "queued") or (j.finished or 0) > cut]
        return [dict(j.public(), pending=self.pending(j)) for j in sorted(js, key=lambda j: j.created)]

    def running(self) -> list[Job]:
        return [j for j in self.jobs.values() if j.status == "running"]

    def find(self, ref: str):
        """By id or unambiguous title words, preferring live jobs."""
        if ref in self.jobs:
            return self.jobs[ref]
        words = [w for w in re.findall(r"\w+", ref.lower()) if len(w) > 2]
        words = [w for w in words if w not in ("the", "that", "this", "job", "research", "task")]
        hits = [j for j in self.jobs.values() if all(w in j.title.lower() for w in words)]
        live = [j for j in hits if j.status in ("running", "queued")]
        hits = live or hits
        # Never silently steer or approve a different job when a reference is ambiguous.
        return hits[0] if len(hits) == 1 else None

    # ---- lifecycle ----
    def start(self, title: str, instructions: str, kind: str = "job", model: str | None = None,
              effort: str | None = None, watch: str | None = None, connectors: bool = False,
              policy: str = "standard", working_dir: str | None = None, mission: str = "", own: bool = False, goal: str = "", one: str = "") -> dict:
        """own: MARTIN started it himself, so it counts against the budget for that. one: something only one job at a time can use."""
        from martin import guardrails
        title = (title or "Background job").strip()[:80]
        if guardrails.panicked():
            raise ValueError(guardrails.PANICKED)
        lvl, what = guardrails.level("task", title)
        if lvl == "never":
            raise ValueError(f"The user doesn't want me to do this: {what}.")
        if lvl in ("look", "ask") and policy == "standard" and kind == "job":
            policy = "read_only" if lvl == "look" else "review_changes"
        own = own or kind == "check" or title.startswith("Dream:")
        j = Job({"id": slug(title), "title": title, "instructions": instructions.strip(), "status": "queued",
                 "created": _now(), "started": None, "finished": None, "activity": "Waiting to start",
                 "steps": 0, "summary": "", "brain": "", "error": "", "artifact": None, "pid": None,
                 "kind": kind, "policy":policy,"working_dir":working_dir,"mission":mission,"model": model, "effort": effort, "watch": watch, "connectors": bool(connectors), "own": own, "goal": goal, "one": one})
        j.save()
        self.pending_cache[j.id] = []
        with self.lock:
            self.jobs[j.id] = j
        self.m.log({"event": "job-start", "id": j.id, "title": title, "kind": kind})
        if kind == "job":
            self.m.cue("job-start")
        self._pump()
        self._push(force=True)
        return j.public()

    def cancel(self, ref: str) -> dict | None:
        j = self.find(ref)
        if not j or j.status not in ("running", "queued"):
            return None
        p = self.procs.get(j.id)
        with self.talk:
            j.status, j.finished, j.error = "cancelled", _now(), "cancelled"
            self.inbox.pop(j.id, None)
            self.talk.notify_all()
        if p and p.poll() is None:
            try:
                host.kill_tree(p, force=False)
            except OSError:
                pass
        j.save()
        if getattr(j, "one", None) == "phone":
            from martin import phonework
            phonework.stop(self.m, key=j.id)
        self._push(force=True)
        self._pump()
        return j.public()

    def _pump(self):
        with self.lock:
            lanes = {"job": int(self.m.cfg.get("jobs_parallel", 2)), "check": 1, "helper": 2}
            for kind, limit in lanes.items():
                free = limit - sum(1 for j in self.running() if (getattr(j, "kind", None) or "job") == kind)
                waiting = sorted((j for j in self.jobs.values() if j.status == "queued"
                                  and (getattr(j, "kind", None) or "job") == kind
                                  and (getattr(j, "not_before", None) or 0) <= _now()), key=lambda j: j.created)
                taken = {getattr(j, "one", None) for j in self.running()} - {None, ""}
                for j in waiting:
                    if free <= 0:
                        break
                    if getattr(j, "one", None) in taken:
                        continue
                    free -= 1
                    taken |= {getattr(j, "one", None)} - {None, ""}
                    j.status, j.started, j.activity = "running", _now(), "Starting"
                    j.save()
                    threading.Thread(target=self._run, args=(j,), daemon=True).start()

    def _run(self, j: Job):
        result = j.dir / "result.json"
        if getattr(j, "kind", None) == "check":
            last = self.m.heartbeat.last_said(getattr(j, "watch", None)) if hasattr(self.m, "heartbeat") else "nothing yet"
            prompt = (self.m.situation() + "\n\n" + CHECK_RULES.format(last=last or "nothing yet") +
                      f"\n\nTHE CHECK: {j.title}\n{j.instructions}")
        elif getattr(j, "kind", None) == "helper":
            prompt = (self.m.situation() + "\n\n" + HELPER_RULES + f"\n\nTHE TASK:\n{j.instructions}")
        else:
            from martin import practice
            rules = practice.RULES if getattr(j, "policy", "") == "practice" else RULES.format(result=result)
            prompt = (self.m.situation() + "\n\n" + rules +
                      f"\n\nTHE JOB: {j.title}\n{j.instructions}")
        ok = self._run_claude(j, prompt)
        if ok is False and j.status == "running" and self._try_bigger(j):
            self._trace(j, "note", f"The smaller model didn't manage it; trying {j.model}")
            j.error = ""
            ok = self._run_claude(j, prompt)
        if ok is None and j.status == "running" and not self.pending(j):  # Keep decisions on Claude
            if getattr(j,"policy","standard") != "standard":
                ok=False;j.error="This scoped task requires Claude; unscoped fallback was not started."
            else:ok = self._run_codex(j, prompt)
        if j.status == "cancelled":
            return
        if ok is None and j.status == "running" and (getattr(j, "retries", 0) or 0) < 8:
            # Both brains are out of quota: wait for the window to reset instead of failing.
            j.retries = (getattr(j, "retries", 0) or 0) + 1
            j.not_before = _now() + 1800
            j.status, j.pid = "queued", None
            why = self.unavailable.get(j.id, "Claude")
            j.activity = f"Waiting for {why}, retrying at " + datetime.fromtimestamp(j.not_before).strftime("%H:%M")
            j.save()
            self.m.log({"event": "job-waiting", "id": j.id, "retries": j.retries})
            if j.retries == 1 and getattr(j, "kind", None) != "check":
                self.m.notice("job", j.title, f"WAITING FOR {why.upper()}", sub=j.activity, ttl=8)
            _later(1805, self._pump)
            self._push(force=True)
            return
        if ok is False and j.status == "running" and getattr(j, "kind", None) == "check" and not getattr(j, "retries", 0):
            # A check only reads, so one that broke off gets a second try before it counts as failed.
            self._trace(j, "note", "Stopped early, trying once more: " + (j.error or "no reason given"))
            self.m.log({"event": "job-retry", "id": j.id, "error": j.error})
            j.retries, j.not_before = 1, _now() + 60
            j.status, j.pid, j.error, j.activity = "queued", None, "", "Stopped early, trying again in a minute"
            j.save()
            _later(65, self._pump)
            self._push(force=True)
            self._pump()
            return
        if getattr(j, "policy", "") == "practice" and ok:
            from martin import artifacts as A, practice
            j.artifact = A.prepare(practice.result(j))["id"]
        elif result.exists():
            try:
                from martin import artifacts as A
                data = json.loads(result.read_text())
                data["mission"] = j.mission
                data["jobId"] = j.id
                art = A.prepare(data)
                j.artifact = art["id"] if art else None
            except Exception as e:
                j.error = f"result unreadable: {e}"[:200]
        j.finished = _now()
        j.status = "done" if ok else "failed"
        if not ok and not j.error:
            j.error = f"gave up waiting for {self.unavailable.get(j.id, 'Claude')}" if ok is None else "the worker stopped without an answer"
        self.unavailable.pop(j.id, None)
        j.activity = ""
        j.save()
        self.m.log({"event": "job-" + j.status, "id": j.id, "title": j.title,
                    "secs": round(j.finished - (j.started or j.finished)), "brain": j.brain})
        self._announce(j)
        self._push(force=True)
        self._pump()

    def _trace(self, j, kind, text):
        with open(j.dir / "trace.jsonl", "a") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind,
                                "text": text[:600]}, ensure_ascii=False) + "\n")

    def _model(self, j: Job) -> str:
        if getattr(j, "model", None):
            return j.model
        from martin import budget
        check = getattr(j, "kind", None) == "check"
        wanted = self.m.cfg.get("heartbeat_model", "haiku") if check else self.m.cfg.get("jobs_model", "auto")
        if check and wanted == "haiku":              # small unless this very watch has failed with it before
            return budget.pick("check", self._errand(j))[0]
        if wanted != "auto":
            return wanted
        model, why = budget.pick(f"{j.title}. {j.instructions}", self._errand(j), budget.low())
        self._trace(j, "note", f"Model: {model}, {why}")
        return model

    @staticmethod
    def _errand(j) -> str:
        return getattr(j, "watch", None) or re.sub(r"\W+", "-", j.title.lower()).strip("-")

    def _try_bigger(self, j) -> bool:
        """A job whose model was picked for it and that failed gets the next bigger one, now and from then on."""
        from martin import budget
        used = getattr(j, "used_model", "")
        nxt = budget.bigger(used)
        if getattr(j, "model", None) or not nxt or j.id in self.conversations or (nxt == "opus" and budget.low()) \
                or re.search(r"stream failed|restarted|cancel", j.error or ""):
            return False
        budget.learn(self._errand(j), nxt)
        j.model = nxt
        return True

    @staticmethod
    def _save_final(j: Job, final: str):
        """The worker's last message as written (spoken() flattens its lines; checks need them)."""
        try:
            (j.dir / "final.txt").write_text(final or "")
        except OSError:
            pass

    def _run_claude(self, j: Job, prompt: str):
        """True on success, False on failure, None if Claude isn't available at all."""
        claude = host.claude_bin()
        if not Path(claude).exists():
            return None
        from martin import budget
        from martin.usage import TurnCapture
        j.used_model = self._model(j)
        spent = TurnCapture("claude", j.used_model)
        spent.event.update(job=j.id, kind=getattr(j, "kind", None) or "job", title=j.title, own=bool(getattr(j, "own", False)),
                           watch=getattr(j, "watch", None))
        cmd = [claude, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--replay-user-messages",
               "--model", j.used_model, "--effort", getattr(j, "effort", None) or self.m.cfg.get("jobs_effort", "medium"),
               "--permission-mode", "auto"]
        # Connectors (Gmail, Drive, Vercel, Supabase...) for real jobs; a silent check loads them only when its
        # watch asks (`martin watch add ... --connectors`), because they add a few seconds to every start.
        kind_ = getattr(j, "kind", None) or "job"
        use_conn = (kind_ == "check" and getattr(j, "connectors", False)) or \
                   (kind_ in ("job", "helper") and self.m.cfg.get("jobs_connectors", True))
        if getattr(j,"policy","standard") in ("read_only","review_changes","practice"):use_conn=bool(getattr(j,"connectors",False)) and self.m.cfg.get("jobs_connectors",True)
        if getattr(j,"policy","standard") in ("read_only","review_changes","practice"):
            settings={"hooks":{"PreToolUse":[{"matcher":"*","hooks":[{"type":"command","command":host.martin_hook("gate-hook"),"timeout":10}]}]}}
            cmd += ["--restricted","--settings",json.dumps(settings),"--add-dir",str(j.dir),"--tools","Read,Glob,Grep,Write,Edit,WebSearch,WebFetch,Bash,PowerShell,TodoWrite,TaskCreate,TaskUpdate,TaskGet,TaskList"]
            prompt += "\n\nREVIEWED TASK BOUNDARY: "+j.policy+". Use Read/Glob/Grep for inspection. Save result files inside "+str(j.dir)+". Other tools are checked by MARTIN’s gate; do not bypass it."
        else:
            cmd += host.claude_settings()
            if kind_ != "check":
                cmd += host.claude_tools()
        if not use_conn:
            cmd.append("--strict-mcp-config")
        if getattr(j, "kind", None) == "check":              # a silent check needs no planning, agents or scheduling tools
            cmd += ["--disallowedTools", str(self.m.cfg.get("brain_deny_tools") or "").replace(" ", "")] if self.m.cfg.get("brain_deny_tools") else []
        env = dict(os.environ, MARTIN_JOB=j.id)
        if self.m.cfg.get("brain_skill_budget"):
            env["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = str(self.m.cfg["brain_skill_budget"])
        if getattr(j, "kind", None) == "check":
            env["MARTIN_CHECK"] = str(j.dir)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        j.brain = "claude"
        errors = tempfile.TemporaryFile()                    # why it died, if it dies
        try:
            p = subprocess.Popen(_nice(cmd), cwd=Path(getattr(j,"working_dir",None) or HOME / "Martin"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=errors, text=True, bufsize=1, env=env, start_new_session=True,
                                 creationflags=host.LOW_PRIORITY)
        except OSError:
            errors.close()
            return None
        final, is_error, ended = "", False, ""
        try:
            with self.talk:
                self.closing.discard(j.id)
                if j.status == "cancelled":
                    raise ValueError("Job cancelled before worker startup")
                self._write_user(p, prompt)
                self.procs[j.id], j.pid = p, p.pid
                for message in self.inbox.pop(j.id, []):
                    self._send(j, message)
            j.cwd = str(getattr(j,"working_dir",None) or HOME / "Martin")
            j.save()
            for line in p.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                t = m.get("type")
                if t == "rate_limit_event":
                    budget.saw(m)
                if t == "result":
                    spent.claude(m)
                if t == "user":
                    with self.talk:
                        self.unacked.get(j.id, set()).discard(m.get("uuid"))
                if t == "system" and m.get("cwd"):
                    j.cwd = m["cwd"]
                if t == "assistant":
                    for b in (m.get("message") or {}).get("content") or []:
                        if b.get("type") == "tool_use":
                            inp = b.get("input") or {}
                            if b.get("name")=="TodoWrite" and isinstance(inp.get("todos"),list):
                                j.observed_plan=[dict(text=str(todo.get("content", ""))[:1000],status=todo.get("status") if todo.get("status") in ("pending","in_progress","completed") else "pending") for todo in inp["todos"][:30] if isinstance(todo,dict) and str(todo.get("content", "")).strip()]
                                j.save()
                            what = inp.get("description") or inp.get("query") or inp.get("url") or inp.get("command") or ""
                            j.steps += 1
                            j.activity = self._activity(b.get("name", ""), str(what))
                            # Only plain activity reaches the trace: commands may contain secrets.
                            self._trace(j, "activity", j.activity.split(":", 1)[0] if j.activity.startswith("Searching:") else j.activity)
                            cd = re.match(r"^cd\s+([^;&]+?)\s*&&", str(inp.get("command", "")))
                            if cd:
                                candidate = Path(cd.group(1).strip("\"'")).expanduser()
                                if candidate.is_absolute() and candidate.is_dir():
                                    j.cwd = str(candidate)
                            self._push()
                        elif b.get("type") == "text" and b.get("text", "").strip():
                            self._trace(j, "note", "Worker posted an update")
                elif t == "result":
                    final = m.get("result") or ""
                    is_error = bool(m.get("is_error")) or m.get("subtype", "success") != "success"
                    ended = m.get("subtype", "success")
                    if not is_error and self._next_turn(j, p):
                        continue
                    with self.talk:
                        self.closing.add(j.id)
                    p.stdin.close()
                    break
        except (OSError, ValueError) as e:
            is_error = True
            j.error = "Worker stream failed: " + type(e).__name__
        finally:
            with self.talk:
                self.closing.add(j.id)
                self.procs.pop(j.id, None)
                self.unacked.pop(j.id, None)
            spent.finish(lambda e: self.m.log(e), OSError() if is_error else None)
            if p.stdin and not p.stdin.closed:
                try:
                    p.stdin.close()
                except OSError:
                    pass
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                host.kill_tree(p, force=False)
                try:
                    p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    host.kill_tree(p)
                    p.wait()
            p.stdout.close()
            with errors:
                errors.seek(0)
                said = errors.read()[-2000:].decode("utf-8", "replace").strip()
        if j.status == "cancelled":
            return False
        offline = re.search(r"connection error|unable to connect|ENOTFOUND|ECONN|ETIMEDOUT|fetch failed", final, re.I)
        if is_error and (offline or re.search(r"limit|quota|overloaded|authenticat", final, re.I)):
            if j.id in self.conversations:
                j.error = "Claude became unavailable after a job conversation; restart with updated instructions."
                return False
            with self.talk:
                self.closing.discard(j.id)
            self.unavailable[j.id] = "the internet" if offline else \
                "the Claude sign-in" if re.search("authenticat", final, re.I) else "quota"
            self._trace(j, "note", "Claude unavailable: " + self.unavailable[j.id])
            return None
        self._save_final(j, final)
        j.summary = spoken(final)
        ok = p.returncode == 0 and not is_error and bool(final.strip())
        if not ok and not j.error:
            why = (is_error and final.strip()) or (said.splitlines() or [""])[-1] or (ended if ended != "success" else "")
            j.error = "Claude stopped: " + " ".join(why.split())[:200] if why else \
                "Claude finished without an answer" if ended else f"Claude quit before answering (exit code {p.returncode})"
        return ok

    def _run_codex(self, j: Job, prompt: str):
        codex = shutil.which("codex") or str(HOME / ".local/share/mise/installs/codex/latest/bin/codex")
        if not Path(codex).exists():
            return None                     # nothing to fall back on: wait for Claude
        j.brain, j.activity = "codex", "Working (Codex; steering unavailable)"
        with self.talk:
            updates = self.inbox.pop(j.id, [])
        if updates:
            prompt += "\n\nAdditional user guidance:\n" + "\n".join(updates)
        self._push(force=True)
        out = j.dir / "codex-last.txt"
        try:
            # Writes stay inside the job's own folder; it can still read MARTIN's persona and memory.
            p = subprocess.Popen(_nice([codex, "exec", "-C", str(j.dir), "-s", "workspace-write",
                                  "-c", "sandbox_workspace_write.network_access=true",
                                  "--skip-git-repo-check", "-o", str(out), "--json", prompt]),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=open(j.dir / "codex.err", "w"),
                                 text=True, bufsize=1, start_new_session=True, env=dict(os.environ, MARTIN_JOB=j.id),
                                 creationflags=host.LOW_PRIORITY)
        except OSError:
            return False
        self.procs[j.id], j.pid = p, p.pid
        for line in p.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            item = ev.get("item") or {}
            if ev.get("type") == "item.started" and item.get("type") in ("command_execution", "web_search", "mcp_tool_call"):
                j.steps += 1
                j.activity = self._activity(item.get("type", ""), str(item.get("command") or item.get("query") or ""))
                self._trace(j, "activity", j.activity.split(":", 1)[0] if j.activity.startswith("Searching:") else j.activity)
                self._push()
        p.wait()
        self.procs.pop(j.id, None)
        final = out.read_text() if out.exists() else ""
        err = (j.dir / "codex.err").read_text(errors="replace") if (j.dir / "codex.err").exists() else ""
        if p.returncode and re.search(r"usage limit|rate limit|quota|try again (in|at)", err + final, re.I):
            self._trace(j, "note", "Codex unavailable: usage limit")
            return None
        self._save_final(j, final)
        j.summary = spoken(final)
        return p.returncode == 0 and bool(final.strip())

    @staticmethod
    def _activity(tool: str, what: str) -> str:
        """What the Island shows for a step: plain words, never the raw command (it can hold
        paths, queries or secrets)."""
        t = tool.lower()
        what = re.sub(r"\s+", " ", what).strip()
        where = ""
        m = re.match(r"^(?:cd\s+(\S+)\s*(?:&&|;)\s*)+", what)
        if m:                                           # "cd ~/src/horusrepair && ..." -> in horusrepair
            where = Path(m.group(1).strip("'\"")).name
            what = what[m.end():]
        inside = f" in {where}" if where and where not in ("Martin", "~") else ""
        if "search" in t or "martin-web search" in what:
            q = re.search(r"martin-web search\s+(\"[^\"]*\"|'[^']*'|\S+)", what)
            query = q.group(1).strip(chr(34) + chr(39)) if q else (what if "search" in t and what else "the web")
            return f"Searching: {query}"[:70]
        if "fetch" in t or re.search(r"martin-web (fetch|browse)", what):
            u = re.search(r"https?://(?:www\.)?([^/\s\"']+)", what)
            return f"Reading {u.group(1) if u else 'a web page'}"[:70]
        if t in ("write", "edit", "multiedit") or "result.json" in what:
            return "Writing it up"
        if t in ("read", "glob", "grep"):
            return "Looking through files" + inside
        if re.search(r"\bmartin phone (do|wait)\b", what):
            return "Working on your phone"
        cmd = (what.split() or [""])[0].rsplit("/", 1)[-1]
        plain = {"python": "Running an analysis", "python3": "Running an analysis", "node": "Running a script",
                 "sed": "Reading files", "cat": "Reading files", "head": "Reading files", "tail": "Reading files",
                 "less": "Reading files", "grep": "Searching files", "rg": "Searching files", "find": "Searching files",
                 "ls": "Looking through files", "tree": "Looking through files", "git": "Checking the history",
                 "sqlite3": "Querying the database", "psql": "Querying the database", "curl": "Fetching data",
                 "npm": "Running npm", "pnpm": "Running pnpm", "pdftotext": "Reading a document",
                 "martin-ui": "Working on the desktop", "martin": "Asking MARTIN's tools"}
        if cmd in plain:
            return (plain[cmd] + inside)[:70]
        return ("Working" + inside)[:70]

    # ---- telling the user ----
    def _push(self, force=False):
        if not force and time.monotonic() - self._last_push < 1.0:
            return
        self._last_push = time.monotonic()
        self.m.push({"type": "jobs", "jobs": self.list()})

    def _announce(self, j: Job):
        if getattr(j, "kind", None) == "helper":         # the answer goes back to the conversation that asked
            return
        if getattr(j, "kind", None) == "check":         # the heartbeat decides whether you hear of it
            self.m.heartbeat.check_done(j)
            return
        if getattr(j, "goal", ""):                       # a step of a goal: it speaks up when the whole is done or stuck
            from martin import goals
            goals.job_done(self.m, j)
            return
        self.m.cue("job-done" if j.status == "done" else "job-failed")
        if j.status == "done" and not getattr(j, "own", False) and getattr(j, "policy", "") != "practice":
            from martin import notes
            notes.job_done(j)
        if j.status in ("done", "failed") and (self.m.cfg.get("chat_push_always", True) or not self.m.attention.present()):
            # On chat too (always, or when you're not at the machine), in a line.
            self.m.chat_push(f"{j.title}: " + ("done" if j.status == "done" else "failed"),
                             ((j.summary if j.status == "done" else j.error) or "")[:600], "normal")
        if j.status == "done":
            if not self.m.islands:               # with an Island up, the job's own Island turns into its DONE card
                self.m.notice("job", j.title, "DONE · " + dur(j.finished - (j.started or j.finished)),
                              sub=(j.summary or "")[:140], ttl=20,
                              actions=[{"id": "show:" + j.id, "label": "Show"}] if j.artifact else None)
            if self.m.state == "idle" and self.m.cfg.get("jobs_speak", True):
                self.m.say_line(j.summary or f"{j.title} is done.")
        elif j.status == "failed" and not self.m.islands:
            self.m.notice("job", j.title, "FAILED", sub=(j.error or "")[:140], ttl=14)

    def show(self, ref: str) -> bool:
        j = self.find(ref)
        if not j:
            return False
        from martin import artifacts as A
        self.m.show_artifact(A.prepare(self.details(j.id)))
        return True

    def show_result(self, ref: str) -> bool:
        """Completed-job notice keeps opening the finished answer, not just its details."""
        j = self.find(ref) if ref else max((x for x in self.jobs.values() if x.artifact),
                                           key=lambda x: x.finished or 0, default=None)
        if not j or not j.artifact:
            return False
        from martin import artifacts as A
        self.m.show_artifact(A.load(j.artifact))
        return True

    def describe(self) -> str:
        """For "what are you working on?"."""
        run = [j for j in self.jobs.values() if j.status in ("running", "queued") and getattr(j, "kind", None) not in ("check", "helper")]
        if not run:
            done = [j for j in self.jobs.values() if j.status == "done" and _now() - (j.finished or 0) < 3 * 3600
                    and getattr(j, "kind", None) not in ("check", "helper")]
            if done:
                return "Nothing running. Recently finished: " + ", ".join(j.title for j in done[-3:]) + "."
            return "Nothing in the background right now."
        parts = []
        for j in run:
            if j.status == "queued":
                parts.append(f"{j.title}, " + (j.activity.lower() if getattr(j, "not_before", None) else "waiting to start"))
            else:
                parts.append(f"{j.title}, {dur(_now() - j.started)} in" + (f": {j.activity.lower()}" if j.activity else ""))
        return ("I'm working on " if len(parts) == 1 else f"{len(parts)} things: ") + "; ".join(parts) + "."


def _later(secs: float, fn):
    t = threading.Timer(secs, fn)
    t.daemon = True                    # never hold up MARTIN's shutdown
    t.start()


def dur(s: float) -> str:
    s = int(max(0, s))
    return f"{s}s" if s < 60 else f"{s // 60}m {s % 60:02d}s" if s < 3600 else f"{s // 3600}h {s % 3600 // 60:02d}m"


def spoken(text: str) -> str:
    t = re.sub(r"[*_`#>]+", "", text or "").strip()
    t = re.sub(r"\s+", " ", t)
    return t[:400]
