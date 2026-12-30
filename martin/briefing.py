"""Your day from email, calendar and files, through your claude.ai connectors.

A background job, not the conversation: a one-shot headless Claude run that may only
*read* (a PreToolUse hook, `martin gate-hook --readonly`, blocks anything that sends,
changes or deletes), allowed only the mail/calendar/files connectors. It runs after the
first unlock of the day and then every 90 minutes while you're around, and writes
~/Martin/memory/day.json. The Island's briefing, the calendar countdowns and MARTIN's
context all read that file; nothing waits on the network.

Connectors are added once at claude.ai -> Settings -> Connectors (Gmail, Google Calendar,
Google Drive; Microsoft 365 also works). `martin day` shows what's connected and the
last fetch; `martin day refresh` fetches now.

Config: day_fetch = true, day_model = "sonnet".
"""

import json
import re
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from martin import host

HOME = Path.home()
DAY = HOME / "Martin/memory/day.json"
RUN = HOME / ".cache/martin/day"
SERVERS = RUN / "servers.json"
WANT = re.compile(r"gmail|google calendar|google drive|microsoft 365|outlook|onedrive", re.I)
EVERY = 90 * 60            # refresh interval while you're around
SERVER_TTL = 6 * 3600      # how long the "which connectors are connected" check is trusted

PROMPT = """Today is {today} ({tz}). Build my day briefing from my connected accounts.
Use only tools that read. Never send, reply, draft, label, move, accept or delete anything.

1. Calendar: every event today from now until midnight, plus tomorrow before 10:00.
2. Email: unread or recent (last 24 h) messages that genuinely need me: from a real person,
   addressed to me, asking something, time-sensitive, or from someone important. Skip
   newsletters, notifications, receipts and marketing. At most 5.
3. Files (if a files tool exists): at most 3 documents shared with me or changed by others
   in the last 24 h.

Reply with ONLY this JSON (no prose, no code fence):
{{"events": [{{"start": "ISO 8601 with offset, or YYYY-MM-DD for all-day", "end": "...",
   "title": "...", "where": "room, address or 'video call' or ''", "who": "organiser or ''"}}],
 "emails": [{{"from": "name", "subject": "...", "why": "a few words: what they need"}}],
 "files": [{{"name": "...", "by": "name", "what": "shared / edited"}}],
 "summary": "one or two short spoken sentences about the day, most important first",
 "sources": ["which services you actually read"]}}
If a service isn't connected or fails, leave its list empty and don't mention it in the summary."""


def load() -> dict:
    try:
        d = json.loads(DAY.read_text())
        return d if d.get("date") == datetime.now().strftime("%Y-%m-%d") else {}
    except (OSError, ValueError):
        return {}


def _claude():
    return host.claude_bin()


def connected_servers(refresh=False) -> list[str]:
    """claude.ai connectors for mail/calendar/files that are connected, e.g. ["claude.ai Gmail"]."""
    try:
        c = json.loads(SERVERS.read_text())
        if not refresh and time.time() - c["t"] < SERVER_TTL:
            return c["servers"]
    except (OSError, ValueError, KeyError):
        pass
    RUN.mkdir(parents=True, exist_ok=True)
    try:
        out = subprocess.run([_claude(), "mcp", "list"], cwd=RUN, capture_output=True, text=True,
                             timeout=180).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    servers = [m.group(1) for m in re.finditer(r"^(claude\.ai [^:]+):.*Connected\s*$", out, re.M)
               if WANT.search(m.group(1))]
    SERVERS.write_text(json.dumps({"t": time.time(), "servers": servers}))
    return servers


def tool_prefix(server: str) -> str:
    """"claude.ai Google Calendar" -> "mcp__claude_ai_Google_Calendar" (Claude Code's naming)."""
    return "mcp__" + re.sub(r"[^A-Za-z0-9_-]", "_", server)


def _settings():
    RUN.mkdir(parents=True, exist_ok=True)
    f = RUN / "settings.json"
    f.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": ".*", "hooks": [
        {"type": "command", "command": host.martin_hook("gate-hook --readonly"), "timeout": 10}]}]}}))
    return f


def parse(raw: str) -> dict | None:
    m = re.search(r"\{.*\}", raw or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return {k: d.get(k) or ([] if k != "summary" else "") for k in ("events", "emails", "files", "summary", "sources")}


def fetch(model="sonnet") -> dict:
    """Run the read-only fetch now. Returns the saved day (or {"error": ...})."""
    servers = connected_servers()
    if not servers:
        return {"error": "no-connectors"}
    now = datetime.now().astimezone()
    prompt = PROMPT.format(today=now.strftime("%A %Y-%m-%d %H:%M"), tz=now.strftime("%Z %z"))
    cmd = [_claude(), "-p", prompt, "--model", model, "--output-format", "json",
           "--settings", str(_settings()), "--allowedTools", *[tool_prefix(s) for s in servers]]
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=RUN, capture_output=True, text=True, timeout=300)
        result = json.loads(r.stdout).get("result", "")
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return {"error": repr(e)[:200]}
    day = parse(result)
    if day is None:
        return {"error": "unreadable reply: " + result[:200]}
    day.update(date=now.strftime("%Y-%m-%d"), fetched=time.time(), secs=round(time.monotonic() - t0, 1),
               connectors=servers)
    DAY.parent.mkdir(parents=True, exist_ok=True)
    tmp = DAY.with_suffix(".tmp")
    tmp.write_text(json.dumps(day, ensure_ascii=False, indent=1))
    tmp.replace(DAY)
    return day


# ---- reading the day --------------------------------------------------------------------
def event_time(e) -> float | None:
    """Start as a timestamp; None for all-day events."""
    s = (e.get("start") or "").strip()
    if not s or len(s) <= 10:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return (dt if dt.tzinfo else dt.astimezone()).timestamp()
    except ValueError:
        return None


def upcoming_events(day: dict, within: float = 24 * 3600) -> list[dict]:
    now = time.time()
    out = []
    for e in day.get("events") or []:
        t = event_time(e)
        if t is not None and 0 < t - now <= within:
            out.append(dict(e, at=t))
    return sorted(out, key=lambda e: e["at"])


def headline(day: dict) -> list[str]:
    """Short facts for the briefing card: "3 MEETINGS", "2 EMAILS NEED YOU"."""
    parts = []
    today = datetime.now().date()
    n = sum(1 for e in day.get("events") or []
            if (event_time(e) is None and (e.get("start") or "")[:10] == today.isoformat())
            or (event_time(e) and datetime.fromtimestamp(event_time(e)).date() == today))
    if day:
        parts.append(f"{n} meeting{'s' if n != 1 else ''}" if n else "no meetings")
    k = len(day.get("emails") or [])
    if k:
        parts.append(f"{k} email{'s' if k != 1 else ''} need{'s' if k == 1 else ''} you")
    return parts


def next_line(day: dict) -> str:
    ev = upcoming_events(day, 12 * 3600)
    if not ev:
        return ""
    e = ev[0]
    where = f" · {e['where']}" if e.get("where") else ""
    return f"Next: {e['title']} at {datetime.fromtimestamp(e['at']):%H:%M}{where}"


def context_line(day: dict) -> str:
    """For MARTIN's [Now: ...] line."""
    ev = upcoming_events(day, 6 * 3600)
    if not ev:
        return ""
    e = ev[0]
    mins = round((e["at"] - time.time()) / 60)
    return f"next event: {e['title']} at {datetime.fromtimestamp(e['at']):%H:%M} (in {mins} min)"


class DayWatch:
    """Keeps day.json fresh while you're around; tells the Island when there's news."""

    def __init__(self, m):
        self.m = m
        self.busy = False
        self.last_try = 0.0
        self.day = load()

    def due(self) -> bool:
        if not self.m.cfg.get("day_fetch", True) or self.busy or self.m.locked():
            return False
        now = datetime.now()
        if now.hour < 5 or time.time() - self.last_try < 20 * 60:
            return False
        d = load()
        return not d or time.time() - d.get("fetched", 0) > EVERY

    def tick(self):
        from martin import budget, guardrails
        if self.due() and not guardrails.panicked() and budget.allow(self.m.cfg)[0]:
            threading.Thread(target=self.refresh, daemon=True).start()

    def refresh(self, announce=True):
        if self.busy:
            return self.day
        self.busy, self.last_try = True, time.time()
        first_today = not load()
        try:
            d = fetch(self.m.cfg.get("day_model", "sonnet"))
        finally:
            self.busy = False
        if d.get("error"):
            if d["error"] != "no-connectors":
                print("day:", d["error"], flush=True)
            return d
        self.day = d
        print(f"day: {len(d['events'])} events, {len(d['emails'])} emails, {len(d['files'])} files "
              f"in {d['secs']} s", flush=True)
        if announce and first_today and self.m.state == "idle":
            facts = headline(d)
            self.m.notice("brief", "Your day", "  ·  ".join(facts).upper(),
                          sub=next_line(d) or (d.get("summary") or "")[:120], ttl=12)
        self.m.push()          # the Island's countdown may have a meeting now
        return d
