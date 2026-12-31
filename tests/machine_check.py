#!/usr/bin/env python3
"""Machine health senses (martin/machine.py): real readings parse, and the findings fire only on sustained problems."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import machine as M

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

r = M.readings()
check("a real snapshot has memory, load and uptime", r.get("mem_free_pct") is not None and r.get("load1") is not None and r.get("uptime_h") is not None, str(r)[:200])
check("the report is readable text", "Memory" in M.report(r) and "Disk" in M.report(r))

base = {"temp_c": 60, "mem_free_pct": 40, "swap_used_pct": 5, "on_ac": True, "battery_pct": 90, "top": [], "journal_errors_1h": 3}
h = {}
check("a healthy machine raises nothing", M.findings(base, h) == [])
hot = dict(base, temp_c=90)
check("one hot reading is a blip, two are an alert", M.findings(hot, h) == [] and [f["key"] for f in M.findings(hot, h)] == ["hot"])
check("a very hot machine is urgent", M.findings(dict(base, temp_c=98), {"hot": 5})[0]["urgency"] == "urgent")
check("tight memory is flagged", [f["key"] for f in M.findings(dict(base, mem_free_pct=4), {})] == ["mem"])
check("used swap with plenty of free memory is not", M.findings(dict(base, mem_free_pct=76, swap_used_pct=73), {}) == [])
check("used swap while memory is short is", [f["key"] for f in M.findings(dict(base, mem_free_pct=15, swap_used_pct=73), {})] == ["mem"])
h = {}
busy = dict(base, top=[{"pid": 42, "cpu": 99.0, "mem": 1.0, "name": "stuckproc"}])
res = [M.findings(busy, h) for _ in range(3)]
check("a runaway process needs three checks in a row", res[0] == [] and res[1] == [] and res[2] and res[2][0]["key"] == "busy:stuckproc")
check("known heavy tools are never called runaways",
      M.findings(dict(base, top=[{"pid": 1, "cpu": 99, "mem": 1, "name": "ffmpeg"}]), {"busy_name": "ffmpeg", "busy_n": 9}) == [])
h = {}
off = dict(base, on_ac=False, battery_pct=70)
check("a power cut is flagged after two checks", M.findings(off, h) == [] and [f["key"] for f in M.findings(off, h)] == ["battery"])
check("low battery off the charger is urgent", M.findings(dict(off, battery_pct=15), {"battery_n": 3})[0]["urgency"] == "urgent")
check("an error storm is flagged", [f["key"] for f in M.findings(dict(base, journal_errors_1h=900), {})] == ["journal"])
# A file whose program is gone: sound and film play anyway, for the rest Windows asks.
from unittest.mock import patch
from martin import host
def gone(t, how="open"):
    said.append(how)
    if how == "open":
        e = OSError("No application is associated"); e.winerror = 1155; raise e
if host.WINDOWS:
    for name, want in (("a.wav", "wmplayer"), ("b.mp3", "wmplayer"), ("c.flac", "wmplayer"), ("d.mp4", "wmplayer"), ("e.pdf", "openas"), ("f.odd", "openas")):
        said = []
        with patch.object(host.os, "startfile", gone), patch.object(host.subprocess, "Popen", lambda a, **k: said.append(Path(a[0]).stem)):
            host.open_target(name)
        if said != ["open", want]:
            fails.append(f"{name}: {said}")

print()
print("FAILED: " + ", ".join(fails) if fails else "PASS: machine health")
sys.exit(1 if fails else 0)
