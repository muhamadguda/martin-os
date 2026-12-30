#!/usr/bin/env python3
"""Mission control's data: offline, in a temp folder; no daemon, no model, nothing in ~/Martin is touched."""
import json
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import checkpoints as cp, heartbeat as H, history, memory_control as MC, memory_policy as MP, mission, resource_search as RS  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="mission-check-"))
now = time.time()


def job(id, **k):
    base = dict(id=id, title=id.title(), status="running", kind="job", created=now - 90, started=now - 80, finished=None,
                activity="Reading", summary="", error="", steps=3)
    return NS(**{**base, **k})


jobs = {j.id: j for j in (job("tidy"), job("look", kind="check"),
                          job("old", kind="check", status="done", finished=now - 5),
                          job("report", status="done", finished=now - 60, summary="Three  offers\ncompared."),
                          job("broke", status="failed", finished=now - 30, error="No connection"))}
exact = "run " + "x" * 900
pend = {"tidy": [{"id": "p1", "kind": "approval", "text": exact, "state": "pending", "created": now}]}
beat = NS(lock=threading.RLock(), describe_schedule=H.Heartbeat.describe_schedule if hasattr(H, "Heartbeat") else None,
          watches=[dict(id="w1", title="Mail", every=7200, active=False, last_run=now, last_said="Two  new"),
                   dict(id="w2", title="Disk", daily="08:00")],
          tasks=lambda: [dict(id="a1", kind="alert", title="Battery", body="Low", tone="warn", created=now, actions=[{"label": "Details"}])])
if beat.describe_schedule is None:
    beat.describe_schedule = next(v for v in vars(H).values() if hasattr(v, "describe_schedule")).describe_schedule
m = NS(confirm_pending={"desc": "delete the folder", "id": "c1", "at": now}, heartbeat=beat,
       jobs=NS(jobs=jobs, running=lambda: [j for j in jobs.values() if j.status == "running"], pending=lambda j: pend.get(j.id, []),
               list=lambda: [vars(j) for j in jobs.values()]))

logs = tmp / "Martin/logs"
notes = tmp / "Martin/memory"
logs.mkdir(parents=True)
notes.mkdir()
stamp = datetime.now().isoformat()
(logs / f"{stamp[:10]}.jsonl").write_text(json.dumps(dict(ts=stamp, heard="What time is it", reply="Late.")) + "\n"
                                          + json.dumps(dict(ts=stamp, event="usage")) + "\n")
(notes / "tea.md").write_text("# Tea\nNo sugar.")

with patch.object(cp, "ROOT", tmp / "cp"), patch.object(cp, "HOME", tmp), patch.object(history, "LOGS", logs), \
        patch.object(RS, "home", lambda: tmp), patch.object(RS, "database", lambda: tmp / "none.db"), \
        patch.object(MP, "path", lambda: tmp / "policy.json"):
    f = tmp / "a.txt"
    f.write_text("before")
    cp.save([f, tmp / "="], "Edit", "turn-1")               # "=" was a word in a command, never a file
    cp.save([tmp / "never.txt"], "Bash", "turn-2")
    f.write_text("after")
    r = json.loads(json.dumps(mission.request(m)))

    assert [n["kind"] for n in r["needs"]] == ["confirm", "approval", "alert"]
    assert r["needs"][0]["id"] == "c1" and r["needs"][1]["text"] == exact, "an approval shows its exact words"
    assert [j["id"] for j in r["jobs"]] == ["tidy", "look", "broke", "report"], "finished checks stay with their watch"
    assert r["jobs"][2]["text"] == "No connection" and r["jobs"][3]["text"] == "Three offers compared."
    assert [(w["id"], w["active"]) for w in r["watches"]] == [("w2", True), ("w1", False)]
    assert r["watches"][0]["when"] == "every day at 08:00" and r["watches"][1]["said"] == "Two new"
    files = [d for d in r["done"] if d["kind"] == "files"]
    assert len(files) == 1 and files[0]["files"] == ["a.txt"] and files[0]["can_undo"] and not files[0]["undone"]
    assert [d["id"] for d in r["done"] if d["kind"] == "job"] == ["broke", "report"]
    assert [d["title"] for d in r["done"] if d["kind"] == "said"] == ["What time is it"]
    assert [d["at"] for d in r["done"]] == sorted((d["at"] for d in r["done"]), reverse=True)

    assert cp.undo("turn-1")["ok"] and f.read_text() == "before"
    files = [d for d in mission.done(m) if d["kind"] == "files"]
    assert files[0]["undone"] and not files[0]["can_undo"]

    got = mission.memory(dict(action="list"))
    assert got["ok"] and [i["kind"] for i in got["items"]] == ["note", "exchange"]
    note = got["items"][0]
    assert mission.memory(dict(action="pin", item=note))["ok"] and mission.memory({})["items"][0]["pinned"]
    assert mission.memory(dict(action="forget", item=note))["ok"]
    hidden = next(i for i in mission.memory({})["items"] if i["kind"] == "note")
    assert hidden["forgotten"] and not hidden["pinned"] and (notes / "tea.md").exists(), "forgetting deletes nothing"
    assert mission.memory(dict(action="restore", item=hidden))["ok"]
    assert not mission.memory(dict(action="save", item=note))["ok"], "only pin, forget and restore are offered"
    assert not mission.memory(dict(action="forget", item=dict(note, path=str(f))))["ok"], "a path outside memory is refused"
    assert len(mission.memory(dict(action="list", query="sugar"))["items"]) == 1

print("mission checks passed")
