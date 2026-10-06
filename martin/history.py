"""Conversation history: what you said, what he answered, by day, searchable. `martin history`, /history, the orb menu.

Reads the daily logs MARTIN already writes (~/Martin/logs/YYYY-MM-DD.jsonl: one record per exchange with who spoke, how
it was routed and which brain answered). Shows them as an artifact in MARTIN's own panel (a table you can scroll), so there is
nothing new to install. The brain's step-by-step work for a day is in ~/Martin/logs/transcripts/ (`martin transcript`), and
background jobs keep their own trace in ~/Martin/jobs/<id>/.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

LOGS = Path.home() / "Martin" / "logs"
ICON = {"voice": "\U0001F399", "typed": "⌨", "telegram": "✈", "phone": "\U0001F4F1", "unknown": "·"}


def day_file(day: str) -> Path:
    return LOGS / f"{day}.jsonl"


def exchanges(day: str) -> list[dict]:
    out = []
    try:
        for line in day_file(day).read_text().splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("heard") and e.get("reply") is not None:
                out.append(e)
    except OSError:
        pass
    return out


def days() -> list[str]:
    return sorted(p.stem for p in LOGS.glob("20??-??-??.jsonl"))


def resolve(arg: str) -> str:
    a = (arg or "today").strip().lower()
    if a == "today":
        return datetime.now().strftime("%Y-%m-%d")
    if a == "yesterday":
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    return a if len(a) == 10 else datetime.now().strftime("%Y-%m-%d")


def search(term: str, limit: int = 120) -> list[dict]:
    t = term.lower()
    hits = []
    for d in reversed(days()):
        for e in reversed(exchanges(d)):
            if t in (e.get("heard", "") + " " + str(e.get("reply", ""))).lower():
                hits.append(e)
                if len(hits) >= limit:
                    return hits
    return hits


def _row(e: dict, with_date: bool = False) -> list[str]:
    ts = (e.get("ts") or "")[:19].replace("T", " ")
    src = e.get("source", "unknown")
    return [ts if with_date else ts[11:16], f"{ICON.get(src, '·')} {src}", str(e.get("heard", ""))[:240],
            str(e.get("reply", ""))[:420], f"{e.get('brain', '')} · {e.get('route', '')} · {e.get('secs', '')}s"]


def build(arg: str = "today", query: str = "") -> dict:
    if query:
        ex = search(query)
        rows = [_row(e, True) for e in ex]
        return {"title": f"History: '{query}'", "subtitle": f"{len(rows)} matches across {len(days())} days",
                "blocks": [{"type": "table", "columns": ["When", "Via", "You", "MARTIN", "Brain"], "rows": rows or [["", "", "No matches.", "", ""]]}]}
    day = resolve(arg)
    ex = exchanges(day)
    if arg == "week":
        ex = [e for d in days()[-7:] for e in exchanges(d)]
    by = {}
    for e in ex:
        by[e.get("source", "unknown")] = by.get(e.get("source", "unknown"), 0) + 1
    local = sum(1 for e in ex if e.get("route") in ("local", "fast"))
    summary = (f"{len(ex)} exchanges" + ("" if not by else " (" + ", ".join(f"{n} {s}" for s, n in sorted(by.items(), key=lambda x: -x[1])) + ")")
               + (f". {local} answered locally with no model." if local else "."))
    older = [d for d in days() if d != day][-6:]
    nav = "Other days: " + ", ".join(older) + ".  Ask for one: `martin history 2026-10-05`, or search: `martin history search invoice`."
    return {"title": f"History: {day if arg != 'week' else 'last 7 days'}", "subtitle": summary,
            "blocks": [{"type": "table", "columns": ["Time" if arg != "week" else "When", "Via", "You", "MARTIN", "Brain"],
                        "rows": [_row(e, arg == "week") for e in ex] or [["", "", "Nothing logged for this day.", "", ""]]},
                       {"type": "text", "text": nav}]}


def show(arg: str = "today", query: str = "") -> str:
    art = build(arg, query)
    r = subprocess.run(["martin", "artifact", "show", "-"], input=json.dumps(art), capture_output=True, text=True, timeout=20)
    return (r.stdout or r.stderr).strip() or f"Opened: {art['title']}"


def text(n: int = 8, day: str = "today") -> str:
    ex = exchanges(resolve(day))[-n:]
    if not ex:
        return "Nothing logged yet today."
    return "\n\n".join(f"{(e.get('ts') or '')[11:16]} {ICON.get(e.get('source'), '·')}\nYou: {e['heard'][:160]}\nMe: {str(e['reply'])[:220]}" for e in ex)
