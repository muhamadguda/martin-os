"""Feedback loop: "that was wrong" / "perfect" become lessons MARTIN keeps.

Detection is local and silent: the message still goes to the brain as usual (it usually
wants a fix), but the exchange it refers to is saved to ~/Martin/logs/feedback.jsonl with
the verdict. Once a few have piled up (or one has waited a day), a small tool-less Claude
run distils them into ~/Martin/memory/lessons.md: at most 25 short, general, dated rules,
merged with the existing ones. Both lanes read that file (persona.py, fast.py).

"that was wrong" after a quick-lane answer also teaches the router (router.py) that such
requests belong to the full brain. The idea follows Laya's classification learning
(github.com/aayushch/laya): corrections -> an LLM extracts rules -> rules go in the prompt.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
LOG = HOME / "Martin" / "logs" / "feedback.jsonl"
LESSONS = HOME / "Martin" / "memory" / "lessons.md"
STATE = HOME / ".local/share/martin/feedback-state.json"

NEGATIVE = re.compile(
    r"\b(that('s| is| was)( not| n't|n't)? (wrong|incorrect|not (right|correct|true|it|what i (asked|wanted|meant|said)))"
    r"|^(no[,.!]? )?(that'?s )?(the )?wrong( answer)?[.!]*$|you got (it|that) wrong|you('re| are) wrong|that didn'?t work|you misunderstood"
    r"|not what i (asked|wanted|meant)|that('s| is| was) (useless|unhelpful|bad)|bad answer|try again, that was)\b")
POSITIVE = re.compile(
    r"\b(perfect|spot on|well done|good job|great job|nice work|brilliant|exactly (it|right|what i (wanted|needed|meant))"
    r"|that('s| is| was) (great|perfect|exactly it|exactly right|really helpful|what i wanted)|love it)\b")

PROMPT = """You maintain the lessons file of a personal voice assistant called {name}. It lists short
rules learned from the user's feedback, which the assistant reads before every conversation.

Current lessons file:
<lessons>
{lessons}
</lessons>

New feedback (the user's request, the assistant's reply, and the user's verdict on it):
<feedback>
{items}
</feedback>

Update the lessons file:
- Turn each negative verdict into a general, actionable rule about what to do differently
  ("When asked to play music, use the Spotify app, not the browser."). Turn a positive verdict
  into a rule only if it shows a clear preference worth keeping.
- Skip feedback that is only about a one-off fact, that contradicts itself, or that you can't
  generalise. Never invent preferences.
- Merge duplicates, keep newer rules when they conflict, keep at most 25 rules.
- Format: a "# Lessons from your feedback" heading, then one "- " bullet per rule, each ending
  with the date it was learned in parentheses, e.g. (2026-09-30).
Reply with the complete new file and nothing else."""


def verdict(text: str) -> str | None:
    t = text.lower().strip(" .!?")
    if NEGATIVE.search(t):
        return "negative"
    if POSITIVE.search(t) and len(t.split()) <= 12:     # "perfect" alone, not inside a long ask
        return "positive"
    return None


def record(kind: str, said: str, last: dict | None) -> bool:
    """Save a verdict about the previous exchange. last: {"heard", "reply", "route", "ts"}."""
    if not last or not last.get("heard") or time.time() - last.get("ts", 0) > 600:
        return False                           # nothing recent it could be about
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "kind": kind,
                            "said": said[:300], "heard": last["heard"][:600], "reply": last.get("reply", "")[:800],
                            "route": last.get("route")}, ensure_ascii=False) + "\n")
    return True


def _pending() -> list[dict]:
    try:
        done = json.loads(STATE.read_text()).get("lines", 0)
    except (OSError, ValueError):
        done = 0
    try:
        lines = LOG.read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines[done:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def _mark_done():
    try:
        n = len(LOG.read_text().splitlines())
    except OSError:
        n = 0
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"lines": n, "at": time.time()}))


_running = threading.Lock()


def maybe_distil(name="Martin", model="sonnet", force=False) -> str | None:
    """Distil pending feedback into lessons.md when 3+ items wait, or 1+ has waited a day.
    Returns the new lessons text, or None if nothing was done. Safe to call from any thread."""
    items = _pending()
    if not items:
        return None
    oldest = datetime.fromisoformat(items[0]["ts"]).timestamp()
    if not force and len(items) < 3 and time.time() - oldest < 86400:
        return None
    if not _running.acquire(blocking=False):
        return None
    try:
        lessons = LESSONS.read_text().strip() if LESSONS.exists() else "(empty)"
        listed = "\n\n".join(
            f"[{i['ts'][:10]}] verdict: {i['kind'].upper()} (\"{i['said']}\")\nrequest: {i['heard']}\nreply: {i['reply']}"
            for i in items[-20:])
        claude = shutil.which("claude") or str(HOME / ".local/share/mise/shims/claude")
        r = subprocess.run([claude, "-p", PROMPT.format(name=name, lessons=lessons, items=listed),
                            "--model", model, "--effort", "low", "--output-format", "json",
                            "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                            "--disable-slash-commands", "--no-session-persistence"],
                           cwd=STATE.parent, capture_output=True, text=True, timeout=180)
        out = json.loads(r.stdout).get("result", "").strip()
        out = re.sub(r"^```\w*\n|\n```$", "", out).strip()
        if not out.startswith("#") or len(out) > 6000:
            return None                        # not a lessons file: try again next time
        LESSONS.parent.mkdir(parents=True, exist_ok=True)
        tmp = LESSONS.with_suffix(".tmp")
        tmp.write_text(out + "\n")
        tmp.replace(LESSONS)
        _mark_done()
        return out
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    finally:
        _running.release()


def lessons() -> str:
    try:
        return LESSONS.read_text().strip()
    except OSError:
        return ""
