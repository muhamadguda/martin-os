#!/usr/bin/env python3
"""Context governor (martin/context.py): the meter reads each brain's real usage shapes, and the policy compacts only
when the conversation (not the fixed baseline) has grown. Pure logic, no brain needed.
  PYTHONPATH=. python3 tests/context_check.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import context as C

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

m = C.Meter("claude")
check("an empty meter is inactive and decides nothing", not m.active and C.decide(m, {}) is None)
m.update(21304, window=200000, model="claude-haiku")
check("the first request becomes the baseline", m.baseline == 21304 and m.growth == 0 and m.active)
m.update(24000)
check("growth is what sits above the baseline", m.growth == 24000 - 21304 and abs(m.pct - 0.12) < 0.001)
check("a small conversation is left alone", C.decide(m, {}) is None)
m.update(21304 + 20500); m.turn(); m.turn()
v = C.decide(m, {"context_compact_at": 20000})
check("growth past the threshold compacts", v and v[0] == "compact" and "grown" in v[1])
check("auto can be switched off", C.decide(m, {"context_auto": False}) is None)
check("the threshold is configurable", C.decide(m, {"context_compact_at": 30000}) is None)
m.compacted()
check("compaction resets growth to the baseline plus a summary estimate", m.estimated and m.compactions == 1 and m.growth == C.SUMMARY_ESTIMATE)
m.update(21304 + 25000)
check("no compaction churn: not again within two turns", C.decide(m, {"context_compact_at": 20000}) is None)
m.turn(); m.turn(); m.last_compact_at -= 500
check("...but again once it has grown and some turns passed", C.decide(m, {"context_compact_at": 20000}) is not None)
big = C.Meter("codex", window=258000); big.update(100000); big.update(215000)
check("a nearly full window compacts even below the growth threshold", C.decide(big, {"context_compact_at": 999999})[1].endswith("full"))
q = C.Meter("quick"); q.update(3000); q.update(12500)
check("the quick lane restarts instead of compacting", C.decide_fast(q, {})[0] == "new" and C.decide_fast(q, {"context_auto": False}) is None)
m.reset()
check("a new session wipes the meter", not m.active and m.tokens == 0 and m.turns == 0)

# the exact shapes the brains emit
cm = C.Meter("claude")
u = {"input_tokens": 12, "cache_read_input_tokens": 18543, "cache_creation_input_tokens": 3010}
cm.update(u["input_tokens"] + u["cache_read_input_tokens"] + u["cache_creation_input_tokens"], window=200000)
check("Claude: input + cache read + cache write is the context", cm.tokens == 21565)
tu = {"tokenUsage": {"last": {"inputTokens": 40123, "cachedInputTokens": 30000, "outputTokens": 90, "totalTokens": 40213}, "modelContextWindow": 258400,
                     "total": {"inputTokens": 900000}}}
xm = C.Meter("codex"); last = tu["tokenUsage"]["last"]
xm.update(int(last.get("inputTokens") or last.get("totalTokens") or 0), window=tu["tokenUsage"]["modelContextWindow"])
check("Codex: the last request's input is the context, with its window", xm.tokens == 40123 and xm.window == 258400)

txt = C.render([cm.snapshot(), C.Meter("codex").snapshot()], "claude", {"context_compact_at": 20000, "session_idle_minutes": 30})
check("the screen shows every brain, marks the active one and states the policy",
      "claude" in txt and "codex   no session yet" in txt and "\\u25c0 active" in txt.replace("◀", "\\u25c0") and "compact at +20k" in txt, txt)
check("numbers read well", C.fmt(900) == "900" and C.fmt(2345) == "2.3k" and C.fmt(23400) == "23k" and C.fmt(1_500_000) == "1.5M")
print(); print(txt); print()
print("FAILED: " + ", ".join(fails) if fails else "PASS: context governor")
sys.exit(1 if fails else 0)
