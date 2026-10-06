#!/usr/bin/env python3
"""Laya on the instant-action cases: ~/.local/share/martin/laya-venv/bin/python tests/action_bench.py
Prints accuracy and, at the daemon's 0.9 confidence floor, how many fire, how many are wrong, how many are
safe passes. A wrong action is the failure that matters (volume or media changed when it shouldn't be)."""
import json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin.decision_questions import ACTION  # noqa: E402
from martin.decision import action_ok  # noqa: E402
import laya  # noqa: E402

agent = laya.load("convaiinnovations/laya", subfolder="multilingual")
agent.predict("warm up", ACTION)
cases = json.loads((Path(__file__).parent / "action_cases.json").read_text())
rows, lat = [], []
for c in cases:
    t = time.perf_counter()
    a = agent.predict(c["text"], ACTION)["answers"]["action"]
    lat.append((time.perf_counter() - t) * 1000)
    sc = a.get("probabilities") or {}
    rows.append((c["text"], c["action"], a["choice"], max(sc.values()) if sc else 0.0))
print(f"p50 latency {statistics.median(lat):.0f} ms, accuracy {sum(r[1]==r[2] for r in rows)}/{len(rows)}")
for floor in (0.5, 0.7, 0.8, 0.9, 0.95):
    fired = [r for r in rows if r[3] >= floor and r[2] != "none" and action_ok(r[0])]
    wrong = [r for r in fired if r[1] != r[2]]
    print(f"floor {floor}: fires {len(fired)}, WRONG {len(wrong)}, of {sum(r[1]!='none' for r in rows)} real actions")
print("\nwrong at 0.95:")
for r in rows:
    if r[3] >= 0.95 and r[2] != "none" and action_ok(r[0]) and r[1] != r[2]:
        print("  ", r)
