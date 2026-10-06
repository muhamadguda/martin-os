#!/usr/bin/env python3
"""Google Tasks two-way sync (martin/gtasks.py) against a fake Google, offline.
  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/gtasks_check.py"""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import gtasks as G, telegram_commands as TC

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

tmp = Path(tempfile.mkdtemp())
G.TODOS = TC.TODOS = tmp / "todo.md"; G.NOTES = tmp / "notes.md"; G.STATE = tmp / "state.json"; TC.NOTES = G.NOTES

class Fake:
    """A tiny Google Tasks: one list, tasks with id/title/status/notes/due."""
    def __init__(self):
        self.tasks = {"t1": {"id": "t1", "title": "Renew passport", "status": "needsAction"},
                      "t2": {"id": "t2", "title": "Call the bank", "status": "needsAction", "due": "2026-10-09T00:00:00.000Z"},
                      "t3": {"id": "t3", "title": "Old finished thing", "status": "completed"}}
        self.calls = []
    def __call__(self, method, path, params=None, body=None):
        self.calls.append((method, path, body))
        if path == "/users/@me/lists":
            return {"items": [{"id": "L1", "title": "My Tasks"}]}
        if method == "GET" and path.endswith("/tasks"):
            return {"items": list(self.tasks.values())}
        if method == "POST":
            tid = f"n{len(self.tasks) + 1}"; self.tasks[tid] = {"id": tid, "status": "needsAction", **body}; return self.tasks[tid]
        if method == "PATCH":
            tid = path.rsplit("/", 1)[1]; self.tasks[tid].update(body); return self.tasks[tid]
        return {}
F = Fake()
G.api = F
G.configured = lambda: True
seen = []

r = G.sync(on_new=lambda t, d, n: seen.append(t), call=F)
lines = G._read_lines()
check("the first sync is a quiet baseline: open tasks imported, nothing announced", r["baseline"] and len(lines) == 2 and not seen, str((r, lines)))
check("each task carries its hidden marker and a due date", all("<!--gt:L1/" in l for l in lines) and "(due Fri 09 Oct)" in "\n".join(lines))
check("completed tasks are not imported", "Old finished" not in "\n".join(lines))

F.tasks["t4"] = {"id": "t4", "title": "Buy a birthday gift for Sara", "status": "needsAction", "notes": "she likes ceramics"}
r = G.sync(on_new=lambda t, d, n: seen.append((t, n)), call=F)
check("a task Gemini adds later is announced once", seen == [("Buy a birthday gift for Sara", "she likes ceramics")], str(seen))
check("it lands in todo.md and its note in notes.md", "Buy a birthday gift" in "\n".join(G._read_lines()) and "ceramics" in G.NOTES.read_text())
G.sync(on_new=lambda *a: seen.append("dup"), call=F)
check("syncing again announces nothing new", "dup" not in seen)

F.tasks["t1"]["status"] = "completed"
r = G.sync(call=F)
check("completing a task in Google ticks it here", r["completed"] == ["Renew passport"] and any("[x] Renew passport" in l for l in G._read_lines()))

out = TC.h_todos("")
check("/todos shows the open list without the markers", "Call the bank" in out and "<!--" not in out and "Renew passport" not in out, out)
n = [i + 1 for i, l in enumerate(G._read_lines()) if "Call the bank" in l][0]
res = TC.h_done(str(n))
check("/done ticks it in Google Tasks too", F.tasks["t2"]["status"] == "completed" and "Ticked in Google Tasks" in res, res)

res = TC.h_todo("email the landlord")
new_id = list(F.tasks)[-1]
check("/todo also creates the task in Google (so it shows on your phone) and keeps the marker",
      F.tasks[new_id]["title"] == "email the landlord" and "(and in Google Tasks)" in res and f"/{new_id}" in G._read_lines()[-1], res)
G.sync(on_new=lambda *a: seen.append("echo"), call=F)
check("a task MARTIN created is not announced back to you", "echo" not in seen)
G.configured = lambda: False
check("without a connection /todo stays local and /tasks explains how to connect",
      "Google" not in TC.h_todo("local only") and "martin connect google" in TC.h_tasks(""))
print(); print("FAILED: " + ", ".join(fails) if fails else "PASS: google tasks sync")
sys.exit(1 if fails else 0)
