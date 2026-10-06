#!/usr/bin/env python3
"""Benchmark Laya (a local decision model) on MARTIN's own kinds of request.

  ~/.local/share/martin/laya-venv/bin/python tests/decision_bench.py [--model multilingual|english]

Measures warm CPU latency per question and accuracy on tests/decision_cases.json
(needs the brain? what kind of request?) and tests/confirm_cases.json (yes / no / unsure),
and prints a threshold sweep for the needs-brain yes/no so the daemon can pick a safe cut.
Writes the raw predictions to /tmp for comparison with the current router (tests/decision_vs_router.py).
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin.decision_questions import QUESTIONS, CONFIRM, ACTION  # noqa: E402

HERE = Path(__file__).parent


def load(which):
    import laya
    if which == "multilingual":
        return laya.load("convaiinnovations/laya", subfolder="multilingual")
    if which == "english":
        return laya.load("convaiinnovations/laya")
    return laya.load(which)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="multilingual")
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    import torch
    torch.set_num_threads(a.threads)
    t0 = time.time()
    agent = load(a.model)
    print(f"loaded {a.model} in {time.time() - t0:.1f}s", flush=True)
    cases = json.loads((HERE / "decision_cases.json").read_text())
    conf = json.loads((HERE / "confirm_cases.json").read_text())
    agent.predict("warm up", QUESTIONS)

    lat, rows = [], []
    for c in cases:
        t = time.perf_counter()
        r = agent.predict(c["text"], QUESTIONS)
        lat.append((time.perf_counter() - t) * 1000)
        ans = r["answers"]
        rows.append(dict(c, p_brain=ans["needs_brain"]["noul"], intent_pred=ans["kind"]["choice"],
                         intent_scores=ans["kind"].get("probabilities")))
    print(f"latency, 3 questions per call: p50 {statistics.median(lat):.0f} ms, p90 {sorted(lat)[int(len(lat) * .9)]:.0f} ms")
    single = {"needs_brain": QUESTIONS["needs_brain"]}
    lat1 = []
    for c in cases[:30]:
        t = time.perf_counter()
        agent.predict(c["text"], single)
        lat1.append((time.perf_counter() - t) * 1000)
    print(f"latency, 1 question per call: p50 {statistics.median(lat1):.0f} ms")

    print("\nneeds_brain threshold sweep (skip the quick lane if p_brain >= t):")
    for th in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        pos = [r for r in rows if r["p_brain"] >= th]
        tp = sum(1 for r in pos if r["needs_brain"])
        pr = tp / len(pos) if pos else 1.0
        rc = tp / max(1, sum(1 for r in rows if r["needs_brain"]))
        print(f"  t={th:.1f}  precision {pr:.2f}  recall {rc:.2f}  ({len(pos)} flagged)")
    acc = sum(1 for r in rows if (r["p_brain"] >= .5) == r["needs_brain"]) / len(rows)
    print(f"needs_brain accuracy @0.5: {acc:.2f}")
    ia = sum(1 for r in rows if r["intent_pred"] == r["intent"]) / len(rows)
    print(f"kind accuracy: {ia:.2f}")
    bad = [(r["text"], r["intent"], r["intent_pred"]) for r in rows if r["intent_pred"] != r["intent"]]
    for b in bad[:25]:
        print("   miss:", b)

    ok = 0
    out = []
    for c in conf:
        r = agent.predict(c["text"], CONFIRM)["answers"]["reply"]
        out.append(dict(c, pred=r["choice"]))
        ok += r["choice"] == c["answer"]
    print(f"\nconfirm accuracy: {ok}/{len(conf)}")
    for o in out:
        if o["pred"] != o["answer"]:
            print("   miss:", o["text"], o["answer"], "->", o["pred"])
    acts = json.loads((HERE / "action_cases.json").read_text())
    ar, lat_a = [], []
    for c in acts:
        t = time.perf_counter()
        r = agent.predict(c["text"], ACTION)["answers"]["action"]
        lat_a.append((time.perf_counter() - t) * 1000)
        sc = r.get("scores") or {}
        ar.append(dict(c, pred=r["choice"], conf=max(sc.values()) if sc else None))
    print(f"\naction p50 {statistics.median(lat_a):.0f} ms")
    for th in (0.0, 0.6, 0.8, 0.9, 0.95):
        fire = [x for x in ar if x["pred"] != "none" and (x["conf"] or 1) >= th]
        good = sum(1 for x in fire if x["pred"] == x["action"])
        wrong_fire = [x for x in fire if x["pred"] != x["action"]]
        missed = sum(1 for x in ar if x["action"] != "none" and not any(f is x for f in fire if f["pred"] == x["action"]))
        print(f"  conf>={th}: fires {len(fire)}, correct {good}, WRONG {len(wrong_fire)}, missed {missed} of {sum(1 for x in ar if x['action'] != 'none')}")
    for x in ar:
        if x["pred"] != x["action"]:
            print("   miss:", x["text"], x["action"], "->", x["pred"], x["conf"])
    Path("/tmp/decision_bench.json").write_text(json.dumps({"model": a.model, "rows": rows, "confirm": out,
                                                            "p50_ms": statistics.median(lat)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
