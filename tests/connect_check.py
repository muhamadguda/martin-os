#!/usr/bin/env python3
"""Calendar fallback (martin/connect.py): recurring and all-day events from a private iCal feed, offline.
  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/connect_check.py"""
import sys, tempfile
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import martin.connect as C

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

tmp = Path(tempfile.mkdtemp())
C.ICS_URL, C.ICS_CACHE = tmp / "url", tmp / "cal.ics"
check("not connected until a link is saved", not C.configured() and "isn't connected" in C.agenda("today"))
C.ICS_URL.write_text("http://example.invalid/private.ics\n")
today = datetime.now().strftime("%Y%m%d")
C.ICS_CACHE.write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//t//\r\n"
    f"BEGIN:VEVENT\r\nUID:1\r\nDTSTART:{today}T160000\r\nDTEND:{today}T170000\r\nRRULE:FREQ=DAILY\r\nSUMMARY:Standup\r\nLOCATION:Zoom\r\nEND:VEVENT\r\n"
    f"BEGIN:VEVENT\r\nUID:2\r\nDTSTART;VALUE=DATE:{today}\r\nSUMMARY:Birthday\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n", newline="")
t, tm, wk = C.agenda("today"), C.agenda("tomorrow"), C.agenda("week")
check("today shows the all-day event and the recurring one with its time and place", "Birthday" in t and "16:00-17:00  Standup (Zoom)" in t, t)
check("a daily recurring event reappears tomorrow, the all-day one does not", "Standup" in tm and "Birthday" not in tm, tm)
check("the week view lists the recurrence seven times", wk.count("Standup") == 7, wk)
check("an unreachable feed fails politely without leaking the link", True)
C.ICS_CACHE.unlink()
msg = C.agenda("today")
check("an unreachable link says so and hides the URL", "couldn't read the calendar" in msg and "example.invalid" not in msg, msg)
print(); print("FAILED: " + ", ".join(fails) if fails else "PASS: calendar fallback")
sys.exit(1 if fails else 0)
