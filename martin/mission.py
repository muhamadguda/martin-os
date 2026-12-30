"""Mission control: what MARTIN is doing, watching, remembering and has done, as data for one panel.

Everything here only reads, except the memory actions, which go through memory_control (nothing is deleted: "forget" keeps
a source out of recall and "restore" brings it back). Answering, stopping and undoing use the commands that already exist:
job, watch, checkpoint, confirm_answer.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from martin import abilities, checkpoints as cp, history, memory_control

DONE_MAX = 80
UNDO_DAYS = 7


def _cut(text, limit: int) -> str:
    """One line, whole words, an ellipsis when something was left out."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"


def needs(m) -> list[dict]:
    """What waits for the user: a spoken permission question, jobs' questions and approvals, then alerts."""
    out = []
    # An approval is for one exact action, so its words are never shortened here.
    ask = m.confirm_pending
    if ask:
        out.append({"kind": "confirm", "id": ask.get("id", ""), "ref": "", "title": "", "text": str(ask["desc"]), "at": ask.get("at", 0)})
    for j in m.jobs.running():
        for p in m.jobs.pending(j):
            out.append({"kind": p["kind"], "id": p["id"], "ref": j.id, "title": j.title, "text": str(p["text"]), "at": p.get("created") or 0})
    for a in m.heartbeat.tasks():
        chips = [{"id": str(c.get("id", c.get("label"))), "label": str(c.get("label", ""))} for c in a["actions"] if c.get("label")]
        out.append({"kind": "alert", "id": a["id"], "ref": "", "title": a["title"], "text": _cut(a["body"], 400), "at": a["created"],
                    "actions": chips[:2]})
    return out


def jobs(m) -> list[dict]:
    """Running and waiting first, then what finished in the last day. A watch's own checks count only while they run."""
    rows = []
    for j in m.jobs.list():
        if j["kind"] == "check" and j["status"] not in ("running", "queued"):
            continue
        rows.append({"id": j["id"], "title": j["title"], "status": j["status"], "kind": j["kind"] or "job",
                     "since": j["started"] or j["created"] or 0, "finished": j["finished"] or 0,
                     "text": _cut(j["error"] or j["summary"] or "" if j["finished"] else j["activity"], 160)})
    live = [r for r in rows if not r["finished"]]
    return live + sorted((r for r in rows if r["finished"]), key=lambda r: -r["finished"])[:12]


def watches(m) -> list[dict]:
    h = m.heartbeat
    with h.lock:
        items = [dict(w) for w in h.watches]
    rows = [{"id": w["id"], "title": w["title"], "when": h.describe_schedule(w), "active": bool(w.get("active", True)),
             "last_run": w.get("last_run") or 0, "said": _cut(w.get("last_said"), 160)} for w in items]
    return sorted(rows, key=lambda r: (not r["active"], r["title"].lower()))


def _changes(m) -> list[dict]:
    """Turns whose files can be put back, or were. Words the shell reader mistook for files are left out."""
    out = []
    since = (datetime.now() - timedelta(days=UNDO_DAYS)).timestamp()
    for d in reversed(cp.turns()):
        at = d.stat().st_mtime
        if at < since:
            break
        try:
            undone = (d / "UNDONE").exists()
            real = [e for e in cp.entries(d) if undone or e.get("copy") or e.get("existed") or Path(e["path"]).exists()]
        except (OSError, ValueError, KeyError):
            continue
        if not real:
            continue
        job = m.jobs.jobs.get(d.name[4:]) if m and d.name.startswith("job-") else None
        out.append({"kind": "files", "id": d.name, "at": at, "title": job.title if job else "",
                    "files": list(dict.fromkeys(Path(e["path"]).name for e in real))[:6], "count": len({e["path"] for e in real}),
                    "undone": undone, "can_undo": not undone and any(not e.get("skipped") for e in real), "own": cp.own_errand(d)})
    return out


def done(m) -> list[dict]:
    """The last two days, newest first: file changes, finished jobs, and what was asked and answered."""
    today = datetime.now()
    rows = _changes(m)
    since = (today - timedelta(days=1)).replace(hour=0, minute=0, second=0).timestamp()
    for j in m.jobs.jobs.values():
        if j.finished and j.finished > since and j.kind != "check":
            rows.append({"kind": "job", "id": j.id, "at": j.finished, "title": j.title, "status": j.status, "text": _cut(j.error or j.summary, 160)})
    for day in (today, today - timedelta(days=1)):
        for e in history.exchanges(day.strftime("%Y-%m-%d")):
            try:
                at = datetime.fromisoformat(str(e["ts"])).timestamp()
            except (KeyError, ValueError):
                continue
            rows.append({"kind": "said", "id": str(e["ts"]), "at": at, "title": _cut(e["heard"], 160), "text": _cut(e["reply"], 200)})
    return sorted(rows, key=lambda r: -r["at"])[:DONE_MAX]


def request(m) -> dict:
    return {"type": "mission", "needs": needs(m), "jobs": jobs(m), "watches": watches(m), "done": done(m), "pages": abilities.pages(m)}


def memory(cmd: dict) -> dict:
    action = str(cmd.get("action") or "list")
    try:
        if action == "list":
            result = memory_control.listing(str(cmd.get("query") or ""))
            result["items"] = [dict(i, preview=_cut(i["preview"], 200), title=_cut(i["title"], 120)) for i in result["items"]]
        elif action in ("pin", "forget", "restore") and isinstance(cmd.get("item"), dict):
            result = memory_control.modify(cmd["item"], action)
        else:
            raise ValueError("Unknown memory action.")
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        result = {"ok": False, "text": str(error)}
    return dict(result, type="memory_result", action=action)
