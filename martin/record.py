"""The record: everything MARTIN did, why, and what it cost.

  martin record [today|yesterday|week]      by request, newest first
  martin record <words>                     only what matches (last 30 days)

Each tool call leaves a line when it is allowed or refused: what it was, for which request or job, and who said yes. Secrets
are cut out before anything is written. The cost comes from the usage events in the day's log. In private mode only that
something was done is kept, not what. Files: ~/Martin/logs/record/<day>.jsonl, kept 90 days, only on this PC.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

LOGS = Path.home() / "Martin/logs"
KEEP_DAYS = 90
SECRET = re.compile(
    r"(?i)(\b(?:bearer|basic)\s+)[\w.~+/=-]{8,}"
    r"|((?:password|passwd|pwd|passphrase|secret|token|api[_-]?key|access[_-]?key|cookie)[\"']?\s*(?:[:=]|\s)\s*[\"']?)[^\s\"'&;|]{3,}"
    r"|(://[^/\s:@]+:)[^@/\s]+(?=@)"
    r"|\b(?:sk|pk|ghp|gho|ghs|github_pat|xox[abps]|AKIA|AIza|ya29|eyJ)[\w.-]{12,}"
    r"|\b(?=[\w-]*\d)(?=[\w-]*[a-zA-Z])[\w-]{40,}\b")


def clean(text: str) -> str:
    return SECRET.sub(lambda m: next((g for g in m.groups() if g), "") + "•••", " ".join(str(text).split()))


def what(tool: str, inp: dict) -> str:
    if tool in ("Bash", "PowerShell", "Monitor"):
        cmd = clean(inp.get("command", ""))
        said = clean(inp.get("description", ""))
        return (f"{said} · " if said else "") + (cmd if len(cmd) <= 160 else cmd[:159] + "…")
    path = inp.get("file_path") or inp.get("notebook_path")
    if path:
        return f"{tool} {path}"
    if tool.startswith("mcp__"):
        _, service, *name = tool.split("__")
        return f"{service.replace('claude_ai_', '').replace('_', ' ')}: {'__'.join(name).replace('_', ' ')}"
    return clean(inp.get("description") or inp.get("url") or tool)[:160]


def add(tool: str, inp: dict, allowed: bool, by: str = "", turn: str | None = None):
    """One line. Never stops the work it describes."""
    try:
        from martin import checkpoints, guardrails
        job = os.environ.get("MARTIN_JOB")
        row = {"ts": datetime.now().isoformat(timespec="seconds"), "turn": turn or ("job-" + job if job else checkpoints.current_turn()),
               "tool": tool, "what": "(in private)" if guardrails.private() else what(tool, inp), "ok": allowed}
        if by:
            row["by"] = by
        d = LOGS / "record"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{row['ts'][:10]}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"record: {e!r}", file=sys.stderr)


def lines(path):
    """The rows of a .jsonl file; what can't be read is passed over."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    yield row
    except OSError:
        return


def turns(days: int = 1, query: str = "", until=None) -> list[dict]:
    """What was done, by request: {turn, why, at, cost, steps: [{ts, what, ok, by}]}, newest first."""
    end = until or datetime.now()
    out: dict[str, dict] = {}
    get = lambda t: out.setdefault(t, {"turn": t, "why": "", "at": "", "cost": None, "steps": []})
    for back in range(days):
        day = (end - timedelta(days=back)).strftime("%Y-%m-%d")
        for r in lines(LOGS / "record" / f"{day}.jsonl"):
            t = get(str(r.get("turn")))
            t["steps"].append({k: r.get(k) for k in ("ts", "what", "ok", "by")})
            t["at"] = max(t["at"], str(r.get("ts", "")))
        for r in lines(LOGS / f"{day}.jsonl"):
            key = "job-" + str(r["job"]) if r.get("job") else r.get("turn")
            if not key:
                continue
            if r.get("event") == "usage":
                if isinstance(r.get("cost_usd"), (int, float)):
                    t = get(key)
                    t["cost"] = (t["cost"] or 0) + r["cost_usd"]
                    t["at"] = max(t["at"], str(r.get("ts", ""))[:19])
                    t["why"] = t["why"] or str(r.get("title", ""))
            elif "heard" in r:
                t = get(key)
                t["why"], t["at"] = str(r["heard"]), max(t["at"], str(r.get("ts", ""))[:19])
    for t in out.values():
        if not t["why"] and t["turn"].startswith("job-"):
            try:
                t["why"] = json.loads((Path.home() / "Martin/jobs" / t["turn"][4:] / "job.json").read_text())["title"]
            except (OSError, ValueError, KeyError):
                pass
        t["steps"].sort(key=lambda s: str(s["ts"]))
    q = query.lower().split()
    hits = [t for t in out.values() if (t["steps"] or t["cost"]) and
            all(w in (t["why"] + " " + " ".join(s["what"] or "" for s in t["steps"])).lower() for w in q)]
    return sorted(hits, key=lambda t: t["at"], reverse=True)


def money(v) -> str:
    return "" if v is None else "under 1¢" if v < 0.01 else f"${v:.2f}"


_pruned = 0.0


def tick(m):
    global _pruned
    if time.time() - _pruned < 86400:
        return
    _pruned = time.time()
    old = (datetime.now() - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    for f in (LOGS / "record").glob("*.jsonl"):
        if f.stem < old:
            f.unlink(missing_ok=True)


def _stamp(iso):
    try:
        return datetime.fromisoformat(iso).timestamp()
    except ValueError:
        return 0


def page(m):
    rows = []
    for t in turns(2)[:60]:
        no = sum(1 for s in t["steps"] if not s["ok"])
        n = len(t["steps"])
        text = " · ".join(x for x in (f"{n} step{'s' if n != 1 else ''}" if n else "", f"{no} refused" if no else "", money(t["cost"])) if x)
        rows.append({"id": t["turn"], "glyph": "list", "at": _stamp(t["at"]), "text": text,
                     "title": t["why"] or ("On his own" if t["turn"].startswith("job-") else "At the keyboard"),
                     "actions": [{"id": "show", "label": "Details"}] if n else []})
    return {"title": "Record", "glyph": "list", "text": f"{len(rows)} requests and jobs in two days" if rows else "", "rows": rows, "empty": "What MARTIN does from now on shows up here"}


def press(m, row, action):
    t = next((t for t in turns(3) if t["turn"] == row), None)
    if not t:
        raise ValueError("That is no longer in the record.")
    from martin import artifacts as A
    allowed = lambda s: ("yes, " + s["by"] if s["by"] else "yes") if s["ok"] else "no"
    m.show_artifact(A.prepare({
        "title": t["why"] or "What I did", "subtitle": " · ".join(x for x in (t["at"].replace("T", " "), money(t["cost"])) if x),
        "blocks": [{"type": "table", "columns": ["Time", "What", "Allowed"],
                    "rows": [[str(s["ts"])[11:19], s["what"] or "", allowed(s)] for s in t["steps"][-80:]]}]}))
    return "Here it is."


def cli(rest):
    word = " ".join(rest) or "today"
    days = {"today": 1, "yesterday": 2, "week": 7}.get(word)
    found = turns(days or 30, "" if days else word)
    for t in found[:40]:
        print(f"\n{t['at'].replace('T', ' ')}  {t['why'] or t['turn']}  {money(t['cost'])}".rstrip())
        for s in t["steps"][-12:]:
            print(f"   {str(s['ts'])[11:19]} {' ' if s['ok'] else '✗'} {s['what']}" + (f"  ({s['by']})" if s["by"] else ""))
        if len(t["steps"]) > 12:
            print(f"   … {len(t['steps']) - 12} earlier steps")
    known = [t["cost"] for t in found if t["cost"] is not None]
    print(f"\n{len(found)} request(s) and jobs" + (f", {money(sum(known))} of usage at list prices" if known else "") + "." if found else "Nothing in the record.")
    return 0
