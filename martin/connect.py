"""Connectors that work the same for both brains, and the helpers to set them up.

  martin calendar [today|tomorrow|week|YYYY-MM-DD]   your Google Calendar, read-only, from its private iCal link
  martin connect calendar     save that link (Google Calendar > Settings > your calendar > "Secret address in iCal format")
  martin connect spaceship    save a Spaceship API key and register the Spaceship MCP server with Claude AND Codex
  martin connect google       sign in to Google Tasks once (see martin/gtasks.py for the 5-minute setup)
  martin connect status       what each brain can reach right now

Why an iCal link for the calendar: Google's calendar tools need an OAuth consent that only claude.ai's own connector
can do, which Codex cannot use. A private iCal link is read-only, works for any brain through the shell, and needs
no sign-in. (The Claude brain can still use the claude.ai Google Calendar connector for writes once you add it.)

Secrets live in ~/.config/martin (mode 600) and are never printed or put on a command line.
"""

from __future__ import annotations

import getpass
import os
import re
import shutil
import stat
import subprocess
import time
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

HOME = Path.home()
CONF = HOME / ".config/martin"
ICS_URL = CONF / "calendar.url"
ICS_CACHE = HOME / ".cache/martin/calendar.ics"
SPACESHIP_ENV = CONF / "spaceship.env"
SPACESHIP_WRAPPER = HOME / ".local/bin/martin-mcp-spaceship"


def configured() -> bool:
    return ICS_URL.exists() and bool(ICS_URL.read_text().strip())


def _fetch() -> bytes:
    if ICS_CACHE.exists() and time.time() - ICS_CACHE.stat().st_mtime < 600:
        return ICS_CACHE.read_bytes()
    url = ICS_URL.read_text().strip()
    with urllib.request.urlopen(url, timeout=20) as r:
        data = r.read(8_000_000)
    ICS_CACHE.parent.mkdir(parents=True, exist_ok=True)
    ICS_CACHE.write_bytes(data)
    os.chmod(ICS_CACHE, 0o600)
    return data


def events(start: datetime, end: datetime) -> list[tuple]:
    import icalendar
    import recurring_ical_events
    cal = icalendar.Calendar.from_ical(_fetch())
    out = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        s, e = ev.get("DTSTART").dt, ev.get("DTEND").dt if ev.get("DTEND") else None
        allday = not isinstance(s, datetime)
        if not allday:
            s = s.astimezone() if s.tzinfo else s
            e = (e.astimezone() if getattr(e, "tzinfo", None) else e) if e else None
        out.append((datetime.combine(s, datetime.min.time()) if allday else s.replace(tzinfo=None), e, allday,
                    str(ev.get("SUMMARY", "(no title)")), str(ev.get("LOCATION", "") or "")))
    return sorted(out, key=lambda x: x[0])


def agenda(when: str = "today") -> str:
    if not configured():
        return "Calendar isn't connected. Run: martin connect calendar"
    now = datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    w = (when or "today").strip().lower()
    if w in ("tomorrow", "tmrw"):
        a, b, label = midnight + timedelta(days=1), midnight + timedelta(days=2), "tomorrow"
    elif w in ("week", "this week", "7d"):
        a, b, label = midnight, midnight + timedelta(days=7), "the next 7 days"
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", w):
        a = datetime.fromisoformat(w); b, label = a + timedelta(days=1), w
    elif w in ("today and tomorrow", "both"):
        a, b, label = midnight, midnight + timedelta(days=2), "today and tomorrow"
    else:
        a, b, label = midnight, midnight + timedelta(days=1), "today"
    try:
        evs = events(a.astimezone(), b.astimezone())
    except Exception as e:
        return f"I couldn't read the calendar: {re.sub(r'https?://\\S+', '<link>', str(e))[:120]}"
    if not evs:
        return f"Nothing on your calendar {label}."
    lines = [f"Calendar, {label}:"]
    for s, e, allday, title, loc in evs[:25]:
        when_ = f"{s:%a %d} all day" if allday else f"{s:%a %d %H:%M}" + (f"-{e:%H:%M}" if e else "")
        lines.append(f"{when_}  {title}" + (f" ({loc})" if loc else ""))
    return "\n".join(lines)


def _secret_file(path: Path, text: str):
    from martin.host import private
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        f.write(text)
        private(f.fileno())


def connect(argv: list[str]) -> int:
    sub = argv[0] if argv else "status"
    if sub == "calendar":
        url = getpass.getpass("Paste the secret iCal address (hidden): ").strip()
        if not url.startswith("http") or "ical" not in url.lower() and ".ics" not in url.lower():
            print("That doesn't look like an iCal link (it ends in .ics). Not saved."); return 1
        _secret_file(ICS_URL, url + "\n")
        ICS_CACHE.unlink(missing_ok=True)
        print(agenda("today")); return 0
    if sub == "spaceship":
        key = getpass.getpass("Spaceship API key (hidden): ").strip()
        secret = getpass.getpass("Spaceship API secret (hidden): ").strip()
        if not key or not secret:
            print("Both are needed. Not saved."); return 1
        _secret_file(SPACESHIP_ENV, f"SPACESHIP_API_KEY={key}\nSPACESHIP_API_SECRET={secret}\n")
        SPACESHIP_WRAPPER.parent.mkdir(parents=True, exist_ok=True)
        SPACESHIP_WRAPPER.write_text("#!/bin/sh\nset -a\n. \"$HOME/.config/martin/spaceship.env\"\nset +a\nexec npx -y spaceship-mcp \"$@\"\n")
        os.chmod(SPACESHIP_WRAPPER, 0o700)
        for cmd in (["claude", "mcp", "add", "--scope", "user", "spaceship", "--", str(SPACESHIP_WRAPPER)],
                    ["codex", "mcp", "add", "spaceship", "--", str(SPACESHIP_WRAPPER)]):
            if shutil.which(cmd[0]):
                subprocess.run(["claude", "mcp", "remove", "spaceship", "--scope", "user"], capture_output=True) if cmd[0] == "claude" else None
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                print(f"{cmd[0]}: " + ("registered" if r.returncode == 0 else (r.stderr or r.stdout).strip()[:120]))
        print("Spaceship is set up for both brains. Restart MARTIN so the brain picks it up: martin restart")
        return 0
    if sub == "google":
        from martin import gtasks
        return gtasks.setup()
    if sub == "status":
        from martin import doctor
        rows = [("Calendar (iCal, both brains)", configured()), ("Spaceship (both brains)", SPACESHIP_ENV.exists()),
                ("Google Tasks (two-way, both brains)", __import__("martin.gtasks", fromlist=["x"]).configured()),
                ("GitHub (gh CLI, both brains)", bool(shutil.which("gh") and subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0))]
        out = [f"{'connected' if ok else 'NOT connected':14} {name}" for name, ok in rows]
        cl = subprocess.run(["claude", "mcp", "list"], capture_output=True, text=True, timeout=90).stdout
        good = [m.group(1).replace("claude.ai ", "") for m in re.finditer(r"^(claude\.ai [^:]+):.*Connected\s*$", cl, re.M)]
        out.append("Claude (claude.ai): " + ", ".join(good))
        cx = [l.split()[0] for l in subprocess.run(["codex", "mcp", "list"], capture_output=True, text=True, timeout=30).stdout.splitlines()[1:] if l.strip()] if shutil.which("codex") else ["not installed"]
        out.append("Codex MCP: " + ", ".join(cx))
        print("\n".join(out)); return 0
    print(__doc__); return 2
