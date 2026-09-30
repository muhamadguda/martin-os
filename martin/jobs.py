"""Background jobs: MARTIN works on something big while he keeps talking to you.

"Research the best espresso machines under 15,000 EGP and tell me when you're done" becomes
a job: a separate headless brain run (Claude; Codex if Claude is unavailable) in MARTIN's
home, with his persona, skills and confirmation gate, but told it's working in the
background — no speaking, nothing on screen, no questions. The conversation stays free.

  running   the Island shows the job (title, what it's doing now, elapsed); `martin job list`
  done      a notice with Show / Dismiss; if MARTIN is idle he says it in one line
            ("The espresso research is done."); the result is an artifact, shown on demand
  failed    a notice with the reason; `martin job log <id>` has the full trace

Started by the brain (`martin job start "<title>" "<instructions>"`, see persona.py), by you
from the CLI, or by voice through the brain. Jobs live in ~/Martin/jobs/<id>/ (job.json,
result.json, trace.jsonl). At most `jobs_parallel` run at once; the rest wait.

Config: jobs_parallel = 2, jobs_model = "sonnet", jobs_effort = "medium".
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
ROOT = HOME / "Martin" / "jobs"

RULES = """You are working on a BACKGROUND JOB for the user. They are not waiting in this conversation
and can't answer questions: make sensible assumptions and state them in the result.
- Never speak, notify or put anything on screen: no `martin say`, no `martin artifact show`,
  no notify-send, no opening windows. MARTIN announces the result himself.
- Do the work properly (research several good sources, check your numbers, write clearly).
- When finished, write the result as an artifact JSON file to {result} (format: the docstring
  of ~/src/martin/martin/artifacts.py — title, subtitle, blocks: text/table/chart/options/
  sources/images). Make it the best possible answer to look at.
- Don't start other background jobs (`martin job start` is refused inside a job).
- Your final message: one or two plain sentences MARTIN can say out loud about the outcome
  (no markdown, no lists)."""


def _now():
    return time.time()


class Job:
    def __init__(self, d: dict):
        self.__dict__.update(d)

    @property
    def dir(self) -> Path:
        return ROOT / self.id

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "job.json.tmp"
        tmp.write_text(json.dumps(self.public(full=True), ensure_ascii=False, indent=1))
        tmp.replace(self.dir / "job.json")

    def public(self, full=False) -> dict:
        keys = ["id", "title", "status", "created", "started", "finished", "activity", "steps",
                "summary", "brain", "error", "artifact", "not_before", "retries"]
        if full:
            keys += ["instructions", "pid"]
        return {k: getattr(self, k, None) for k in keys}


def slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
    return f"{datetime.now():%Y%m%d-%H%M%S}-{s or 'job'}"


class Jobs:
    def __init__(self, m):
        self.m = m                     # the daemon: cfg, push, notice, speak, state, show_artifact
        self.lock = threading.Lock()
        self.jobs: dict[str, Job] = {}
        self.procs: dict[str, subprocess.Popen] = {}
        self._last_push = 0.0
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
            if j.status == "running":                   # the daemon restarted under it
                j.status, j.error, j.finished = "failed", "MARTIN restarted while this was running", _now()
                j.save()
            self.jobs[j.id] = j

    def list(self, recent_hours=24) -> list[dict]:
        cut = _now() - recent_hours * 3600
        js = [j for j in self.jobs.values() if j.status in ("running", "queued") or (j.finished or 0) > cut]
        return [j.public() for j in sorted(js, key=lambda j: j.created)]

    def running(self) -> list[Job]:
        return [j for j in self.jobs.values() if j.status == "running"]

    def find(self, ref: str):
        """By id, or the newest whose title contains the words."""
        if ref in self.jobs:
            return self.jobs[ref]
        words = [w for w in re.findall(r"\w+", ref.lower()) if len(w) > 2]
        hits = [j for j in self.jobs.values() if all(w in j.title.lower() for w in words)]
        return max(hits, key=lambda j: j.created) if hits else None

    # ---- lifecycle ----
    def start(self, title: str, instructions: str) -> dict:
        title = (title or "Background job").strip()[:80]
        j = Job({"id": slug(title), "title": title, "instructions": instructions.strip(), "status": "queued",
                 "created": _now(), "started": None, "finished": None, "activity": "Waiting to start",
                 "steps": 0, "summary": "", "brain": "", "error": "", "artifact": None, "pid": None})
        j.save()
        with self.lock:
            self.jobs[j.id] = j
        self.m.log({"event": "job-start", "id": j.id, "title": title})
        self.m.cue("job-start")
        self._pump()
        self._push(force=True)
        return j.public()

    def cancel(self, ref: str) -> dict | None:
        j = self.find(ref)
        if not j or j.status not in ("running", "queued"):
            return None
        p = self.procs.get(j.id)
        j.status, j.finished, j.error = "cancelled", _now(), "cancelled"
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                pass
        j.save()
        self._push(force=True)
        self._pump()
        return j.public()

    def _pump(self):
        with self.lock:
            limit = int(self.m.cfg.get("jobs_parallel", 2))
            free = limit - len(self.running())
            waiting = sorted((j for j in self.jobs.values() if j.status == "queued"
                              and (getattr(j, "not_before", None) or 0) <= _now()), key=lambda j: j.created)
            for j in waiting[:max(0, free)]:
                j.status, j.started, j.activity = "running", _now(), "Starting"
                j.save()
                threading.Thread(target=self._run, args=(j,), daemon=True).start()

    def _run(self, j: Job):
        result = j.dir / "result.json"
        prompt = (self.m.situation() + "\n\n" + RULES.format(result=result) +
                  f"\n\nTHE JOB: {j.title}\n{j.instructions}")
        ok = self._run_claude(j, prompt)
        if ok is None and j.status == "running":        # Claude unavailable: try Codex
            ok = self._run_codex(j, prompt)
        if j.status == "cancelled":
            return
        if ok is None and j.status == "running" and (getattr(j, "retries", 0) or 0) < 8:
            # Both brains are out of quota: wait for the window to reset instead of failing.
            j.retries = (getattr(j, "retries", 0) or 0) + 1
            j.not_before = _now() + 1800
            j.status, j.pid = "queued", None
            j.activity = "Waiting for quota, retrying at " + datetime.fromtimestamp(j.not_before).strftime("%H:%M")
            j.save()
            self.m.log({"event": "job-waiting", "id": j.id, "retries": j.retries})
            if j.retries == 1:
                self.m.notice("job", j.title, "WAITING FOR QUOTA", sub=j.activity, ttl=8)
            _later(1805, self._pump)
            self._push(force=True)
            return
        if result.exists():
            try:
                from martin import artifacts as A
                art = A.prepare(json.loads(result.read_text()))
                j.artifact = art["id"] if art else None
            except Exception as e:
                j.error = f"result unreadable: {e}"[:200]
        j.finished = _now()
        j.status = "done" if ok else "failed"
        if not ok and not j.error:
            j.error = "the worker stopped without an answer"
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

    def _run_claude(self, j: Job, prompt: str):
        """True on success, False on failure, None if Claude isn't available at all."""
        claude = shutil.which("claude") or str(HOME / ".local/share/mise/shims/claude")
        if not Path(claude).exists():
            return None
        cmd = [claude, "-p", prompt, "--output-format", "stream-json", "--verbose",
               "--model", self.m.cfg.get("jobs_model", "sonnet"), "--effort", self.m.cfg.get("jobs_effort", "medium"),
               "--permission-mode", "auto"]
        if not self.m.cfg.get("connectors"):
            cmd.append("--strict-mcp-config")
        env = dict(os.environ, MARTIN_JOB=j.id)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        j.brain = "claude"
        try:
            p = subprocess.Popen(cmd, cwd=HOME / "Martin", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env, start_new_session=True)
        except OSError:
            return None
        self.procs[j.id], j.pid = p, p.pid
        j.save()
        final, is_error = "", False
        for line in p.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            t = m.get("type")
            if t == "assistant":
                for b in (m.get("message") or {}).get("content") or []:
                    if b.get("type") == "tool_use":
                        inp = b.get("input") or {}
                        what = inp.get("description") or inp.get("query") or inp.get("url") or inp.get("command") or ""
                        j.steps += 1
                        j.activity = self._activity(b.get("name", ""), str(what))
                        self._trace(j, "tool", f"{b.get('name')}: {what}")
                        self._push()
                    elif b.get("type") == "text" and b.get("text", "").strip():
                        self._trace(j, "note", b["text"])
            elif t == "result":
                final = m.get("result") or ""
                is_error = bool(m.get("is_error")) or m.get("subtype", "success") != "success"
        p.wait()
        self.procs.pop(j.id, None)
        if j.status == "cancelled":
            return False
        if is_error and re.search(r"limit|quota|overloaded|authenticat", final, re.I):
            self._trace(j, "note", f"Claude unavailable: {final[:200]}")
            return None
        j.summary = spoken(final)
        return not is_error and bool(final.strip())

    def _run_codex(self, j: Job, prompt: str):
        codex = shutil.which("codex") or str(HOME / ".local/share/mise/installs/codex/latest/bin/codex")
        if not Path(codex).exists():
            return False
        j.brain, j.activity = "codex", "Working (Codex)"
        self._push(force=True)
        out = j.dir / "codex-last.txt"
        try:
            # Writes stay inside the job's own folder; it can still read MARTIN's persona and memory.
            p = subprocess.Popen([codex, "exec", "-C", str(j.dir), "-s", "workspace-write",
                                  "-c", "sandbox_workspace_write.network_access=true",
                                  "--skip-git-repo-check", "-o", str(out), "--json", prompt],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=open(j.dir / "codex.err", "w"),
                                 text=True, bufsize=1, start_new_session=True)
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
                self._trace(j, "tool", j.activity)
                self._push()
        p.wait()
        self.procs.pop(j.id, None)
        final = out.read_text() if out.exists() else ""
        err = (j.dir / "codex.err").read_text(errors="replace") if (j.dir / "codex.err").exists() else ""
        if p.returncode and re.search(r"usage limit|rate limit|quota|try again (in|at)", err + final, re.I):
            self._trace(j, "note", "Codex unavailable: usage limit")
            return None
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
        self.m.cue("job-done" if j.status == "done" else "job-failed")
        if j.status == "done":
            self.m.notice("job", j.title, "DONE · " + dur(j.finished - (j.started or j.finished)),
                          sub=(j.summary or "")[:140], ttl=20,
                          actions=[{"id": "show:" + j.id, "label": "Show"}] if j.artifact else None)
            if self.m.state == "idle" and self.m.cfg.get("jobs_speak", True):
                self.m.say_line(j.summary or f"{j.title} is done.")
        elif j.status == "failed":
            self.m.notice("job", j.title, "FAILED", sub=(j.error or "")[:140], ttl=14)

    def show(self, ref: str) -> bool:
        j = self.find(ref) if ref else max((x for x in self.jobs.values() if x.artifact),
                                           key=lambda x: x.finished or 0, default=None)
        if not j or not j.artifact:
            return False
        from martin import artifacts as A
        self.m.show_artifact(A.load(j.artifact))
        return True

    def describe(self) -> str:
        """For "what are you working on?"."""
        run = [j for j in self.jobs.values() if j.status in ("running", "queued")]
        if not run:
            done = [j for j in self.jobs.values() if j.status == "done" and _now() - (j.finished or 0) < 3 * 3600]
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
