"""System 1: MARTIN's small local decision model (Laya), for the decisions that don't need a brain.

Many of MARTIN's choices are tiny and bounded: does this need tools, what kind of request is it,
did the user say yes or no. A language model answers them in seconds and costs tokens; a decision
model answers in tens of milliseconds, locally, for nothing, with a probability attached so the
caller knows when to fall back.

  sidecar    martin/decision_server.py runs in its own venv (~/.local/share/martin/laya-venv: torch is
             heavy, and the daemon must never share its memory or its crashes) as martin-decision.service,
             a tiny line-JSON server on a unix socket. It loads the model once.
  client     this module. `ask(text, questions)` returns the answers, or None on ANY problem (sidecar
             down, slow, odd output). None always means "do what you did before": every caller keeps its
             old path, so this can only ever save work, never break it.
  ledger     every call that replaced a model or a regex is counted in ~/Martin/logs/decisions.jsonl
             (`martin decision stats`): calls, latency, and the estimated tokens not spent.

Where it is used (each behind its own switch and a confidence floor):
  action     daemon.decided_intent: "it's too loud", "skip this one" -> the instant local actions (ON)
  route      daemon.ask_brain: near-certain "needs the brain" skips the quick lane (OFF: decision_route)
  confirm    NOT wired: 71-79% on yes/no was measured, and a wrong "yes" at the gate is not acceptable

Config: decision = true, decision_min_conf = 0.85, decision_timeout = 0.6 (seconds)
"""

from __future__ import annotations

import json
import os
import socket
import time
from datetime import datetime
from pathlib import Path

from martin.host import WINDOWS

HOME = Path.home()
# The sidecar is a Linux service; where it can't run, the missing socket means "do what you did before".
SOCK = HOME / ".cache/martin/no-sidecar" if WINDOWS else Path(f"/run/user/{os.getuid()}/martin-decision.sock")
LEDGER = HOME / "Martin" / "logs" / "decisions.jsonl"

# What one avoided Sonnet quick-lane round trip costs, roughly: the persona prompt plus the request in,
# an ESCALATE (or a short reply) out. Used only for the "tokens saved" estimate, never for decisions.
TOKENS_PER_QUICK_CALL = 1800

_down_until = 0.0


def available() -> bool:
    return SOCK.exists() and time.monotonic() >= _down_until


def ask(text: str, questions: dict, timeout: float = 0.6):
    """Answers for `questions` about `text`, or None if the sidecar can't answer in time."""
    global _down_until
    if not text or not SOCK.exists() or time.monotonic() < _down_until:
        return None
    t0 = time.perf_counter()
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(str(SOCK))
        s.sendall((json.dumps({"text": text[:1500], "questions": list(questions)}, ensure_ascii=False) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        s.close()
        r = json.loads(buf)
        if not r.get("ok"):
            return None
        r["ms"] = round((time.perf_counter() - t0) * 1000)
        return r
    except (OSError, ValueError):
        _down_until = time.monotonic() + 30          # don't hammer a sidecar that isn't there
        return None


def route(text: str, min_conf: float = 0.85):
    """("brain" | "chat" | None, p_brain, ms). Only a confident answer is returned as a verdict."""
    r = ask(text, ["needs_brain"], timeout=0.8)      # one question: ~0.25 s; "kind" was no better than chance
    if not r:
        return None, 0.0, 0
    p = float(r["answers"]["needs_brain"]["noul"])
    return ("brain" if p >= min_conf else None), p, r["ms"]


def confirm(text: str, min_conf: float = 0.75):
    """"yes" | "no" | "unsure" | None (no verdict: use the old matcher)."""
    r = ask(text, ["reply"])
    if not r:
        return None
    a = r["answers"]["reply"]
    scores = a.get("probabilities") or {}
    top = max(scores.values()) if scores else 0.0
    return a["choice"] if top >= min_conf else None


_ACTION_VETO = __import__("re").compile(
    r"\d|\b(and|then|also|open|launch|remind|reminder|shut|shutdown|restart|set|download|downloads|file|app|"
    r"play\s+\S+\s+\S*|search|find|call|send|email|message)\b", __import__("re").I)


def action_ok(text: str) -> bool:
    """A cheap sanity check on top of the model's pick: a short, single-purpose request with no number,
    target or second job in it. The model alone was wrong on 7 of 31 confident picks ("play Bohemian
    Rhapsody" -> resume, "set the volume to 40" -> louder), so it only ever gets the plain ones."""
    return len(text.split()) <= 7 and not _ACTION_VETO.search(text)


def record(event: str, **kw):
    """The ledger line for a decision that replaced a model call or a regex."""
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with open(LEDGER, "a") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "event": event, **kw},
                               ensure_ascii=False) + "\n")
    except OSError:
        pass


def stats(days: int = 7) -> dict:
    cut = time.time() - days * 86400
    n, saved, ms, by = 0, 0, [], {}
    try:
        for line in open(LEDGER):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if datetime.fromisoformat(e["ts"]).timestamp() < cut:
                continue
            n += 1
            by[e["event"]] = by.get(e["event"], 0) + 1
            saved += e.get("saved_tokens", 0)
            if e.get("ms"):
                ms.append(e["ms"])
    except OSError:
        pass
    ms.sort()
    return {"decisions": n, "by": by, "tokens_saved_est": saved, "p50_ms": ms[len(ms) // 2] if ms else None,
            "sidecar": SOCK.exists()}


def choose_command(text, candidates, min_conf=.95):
    """Laya chooses only a supplied installed command ID, or abstains."""
    if not available() or not candidates:
        return None
    criteria = {r['id']: 'Perform ' + r['sub'] + ' / ' + r['title'] for r in candidates}
    criteria['none'] = 'Unrelated, a question, negated, compound, or needs parameters not given by these commands'
    request = {'text': text[:1500], 'command_candidates': criteria}
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(.8)
            client.connect(str(SOCK))
            client.sendall((json.dumps(request) + '\n').encode())
            stream = client.makefile('r')
            reply = json.loads(stream.readline(65536))
        answer = reply.get('answers', {}).get('desktop_command', {})
        choice = answer.get('choice')
        scores = answer.get('probabilities') or {}
        confidence = float(scores.get(choice, 0))
        if reply.get('ok') and choice in criteria and choice != 'none' and confidence >= min_conf:
            record('desktop-command', action=choice, conf=round(confidence, 3), text_len=len(text.split()), saved_tokens=TOKENS_PER_QUICK_CALL)
            return choice
    except (OSError, ValueError, TypeError):
        pass
    return None
