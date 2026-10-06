#!/usr/bin/env python3
"""Conversation history viewer (martin/history.py): by day, by week, search, and the Telegram text, on fake logs."""
import json, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import history as H

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

tmp = Path(tempfile.mkdtemp()); H.LOGS = tmp
today = datetime.now(); y = today - timedelta(days=1)
def log(day, rows):
    (tmp / f"{day:%Y-%m-%d}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
log(today, [{"ts": f"{today:%Y-%m-%d}T09:00:00", "heard": "how's the battery", "reply": "100% plugged in", "route": "local", "source": "voice", "brain": "claude", "secs": 0.1},
            {"ts": f"{today:%Y-%m-%d}T09:05:00", "event": "usage"},
            {"ts": f"{today:%Y-%m-%d}T09:10:00", "heard": "draft the invoice email", "reply": "Drafted. Subject: October invoice.", "route": "brain", "source": "telegram", "brain": "codex", "secs": 7.2}])
log(y, [{"ts": f"{y:%Y-%m-%d}T21:00:00", "heard": "remind me about the invoice", "reply": "Set for 6 pm.", "route": "brain", "source": "voice", "brain": "claude", "secs": 3}])
a = H.build("today")
check("today shows only real exchanges, newest context in the table", len(a["blocks"][0]["rows"]) == 2 and "2 exchanges" in a["subtitle"], str(a["subtitle"]))
check("the summary counts sources and local answers", "1 voice" in a["subtitle"] and "1 telegram" in a["subtitle"] and "1 answered locally" in a["subtitle"])
check("rows carry time, channel icon, both sides and the brain", a["blocks"][0]["rows"][1][0] == "09:10" and "telegram" in a["blocks"][0]["rows"][1][1] and "codex" in a["blocks"][0]["rows"][1][4])
check("yesterday works", "remind me about the invoice" in json.dumps(H.build("yesterday")))
w = H.build("week")
check("the week view merges days and shows dates", len(w["blocks"][0]["rows"]) == 3 and len(w["blocks"][0]["rows"][0][0]) > 5)
s = H.build(query="invoice")
check("search finds matches across days, newest first", len(s["blocks"][0]["rows"]) == 2 and "telegram" in s["blocks"][0]["rows"][0][1], str(s["blocks"][0]["rows"]))
check("a search with no matches says so", "No matches" in json.dumps(H.build(query="zzz")))
t = H.text(5)
check("the Telegram text is short and readable", "You: how's the battery" in t and "Me: Drafted." in t)
(tmp / f"{today:%Y-%m-%d}.jsonl").unlink(); (tmp / f"{y:%Y-%m-%d}.jsonl").unlink()
check("an empty day is handled", "Nothing logged" in json.dumps(H.build("today")) and "Nothing logged" in H.text())
print(); print("FAILED: " + ", ".join(fails) if fails else "PASS: history viewer")
sys.exit(1 if fails else 0)
