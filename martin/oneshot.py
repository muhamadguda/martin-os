"""One question to Claude in a session of its own, for features that need a mind for a moment.

ask(m, prompt, ...) -> the answer, or raises Unavailable with a reason in plain words. It reads (files, the web) and never
changes anything: the same gate hook as everywhere, set to read-only. Its cost is in the record and, when MARTIN does it on
his own, in the budget.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

READ = "Read,Glob,Grep,WebSearch,WebFetch"


class Unavailable(Exception):
    pass


def ask(m, prompt: str, model: str = "haiku", title: str = "A question", own: bool = False, tools: str = "", watch: str = "",
        effort: str = "low", timeout: float = 240, folders=()) -> str:
    from martin import budget, guardrails, host
    from martin.usage import TurnCapture
    if guardrails.panicked():
        raise Unavailable("everything is stopped")
    if own:
        ok, why = budget.allow(m.cfg, watch)
        if not ok:
            raise Unavailable(why)
    if not Path(host.claude_bin()).exists():
        raise Unavailable("Claude isn't installed")
    hook = {"matcher": "*", "hooks": [{"type": "command", "command": host.martin_hook("gate-hook --readonly"), "timeout": 15}]}
    settings = {"hooks": {"PreToolUse": [hook]}, "permissions": {"deny": guardrails.deny_rules()}}
    # Without the user's own Claude setup, so it starts fast and answers only what is asked.
    cmd = [host.claude_bin(), "-p", "--output-format", "stream-json", "--verbose", "--model", model, "--effort", effort,
           "--strict-mcp-config", "--settings", json.dumps(settings), "--tools", tools, "--disable-slash-commands", "--no-session-persistence"]
    for f in folders:
        cmd += ["--add-dir", str(f)]
    spent = TurnCapture("claude", model)
    spent.event.update(title=title, own=own and watch != "goals", watch=watch or None, job="ask-" + re.sub(r"\W+", "-", title.lower())[:40])
    run = Path.home() / ".cache/martin/ask"
    run.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in ("MARTIN_JOB", "MARTIN_CHECK")}
    final, bad = "", ""
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(cmd, cwd=run, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env,
                             encoding="utf-8", errors="replace", creationflags=host.LOW_PRIORITY | host.NO_WINDOW)
        try:
            out, _ = p.communicate(prompt, timeout=timeout)
        except subprocess.TimeoutExpired:
            host.kill_tree(p)
            p.communicate()
            raise Unavailable("it took too long")
        for line in out.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "rate_limit_event":
                budget.saw(e)
            elif e.get("type") == "result":
                spent.claude(e)
                final = e.get("result") or ""
                bad = final or e.get("subtype", "error") if e.get("is_error") else ""
        spent.finish(lambda e: m.log(e), OSError() if bad or not final else None)
        if not final and not bad:
            err.seek(0)
            bad = err.read()[-300:].decode("utf-8", "replace").strip() or "no answer"
    if bad:
        raise Unavailable("the Claude limit is used up" if re.search(r"limit|quota", bad, re.I) else " ".join(bad.split())[:160])
    return final.strip()


def data(text: str):
    """The JSON in an answer, whatever stands around it. ValueError when there is none."""
    text = re.sub(r"^```\w*\s*|\s*```$", "", text.strip())
    for a, b in (("{", "}"), ("[", "]")):
        i, j = text.find(a), text.rfind(b)
        if 0 <= i < j and (a == "{" or "{" not in text[:i]):
            try:
                return json.loads(text[i:j + 1])
            except ValueError:
                continue
    raise ValueError("The answer wasn't in the form I asked for.")
