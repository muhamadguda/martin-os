#!/usr/bin/env python3
"""LIVE check of the context governor on the real brains (spends a few hundred tokens each; not in the routine suite).
  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/context_live.py [claude|codex]
Each brain: a first turn that plants a fact, growth, a native compaction, then a question that proves the fact survived
and (Codex) that no stale event was left in the pipe."""
import sys, time, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import martin.daemon as D

which = sys.argv[1:] or ["claude", "codex"]
cfg = dict(D.DEFAULTS) if hasattr(D, "DEFAULTS") else {}
cfg.update(model="haiku", effort="low", codex_effort="low", session_idle_minutes=30, connectors=False)
fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

for name in which:
    if not shutil.which(name):
        print(f"skip {name}: not installed"); continue
    print(f"--- {name}")
    b = D.BRAINS[name](cfg, lambda *_: None)
    try:
        r1 = b.ask("My project codename is MANGO-42. Please keep that in mind for our chat. Reply with just: noted.")
        check(f"{name}: a first turn runs and the meter reads real usage", b.meter.active and b.meter.tokens > 1000 and b.meter.turns == 1,
              str(b.meter.snapshot()))
        base = b.meter.baseline
        b.ask("Write a 150-word paragraph about tides, and end by repeating my project codename.")
        grown = b.meter.tokens
        check(f"{name}: the conversation grows above the baseline", grown > base, f"{base} -> {grown}")
        before, after = b.compact()
        check(f"{name}: native compaction runs and the meter drops", after <= before and b.meter.compactions == 1, f"{before} -> {after}")
        r3 = b.ask("What is my project codename? Reply with only the codename.")
        check(f"{name}: the fact survives compaction and the next turn is clean", "MANGO-42" in r3.upper().replace("MANGO 42", "MANGO-42"), repr(r3)[:80])
        check(f"{name}: the meter refreshes after the next turn", not b.meter.estimated and b.meter.turns >= 3, str(b.meter.snapshot()))
        print("   ", D.ctxmod.render([b.meter.snapshot()], name, cfg).splitlines()[0])
    except Exception as e:
        check(f"{name}: no exception", False, repr(e)[:200])
    finally:
        try: b.reset()
        except Exception: pass
print(); print("FAILED: " + ", ".join(fails) if fails else "PASS: live context governor")
sys.exit(1 if fails else 0)
