"""Context governor: how full each brain's conversation is, and when to compact it. Same for every brain.

Every turn re-sends the whole conversation, so a long session costs more with every message (cached reads at a tenth
of the price, but a cold cache pays full price again, and the cache goes cold after a few idle minutes). The fixed
part of the context, the system prompt, tool definitions and persona, is the *baseline*; what you talk about on top
of it is the *growth*. Growth is what compaction removes, so growth is what the policy watches.

  Meter     per brain: current context tokens (the size of its last request), window, baseline, turns, compactions.
            Fed by real usage: Claude's per-call usage and modelUsage.contextWindow, Codex's thread/tokenUsage/updated.
  decide()  "compact" when growth passes `context_compact_at` (default 20k tokens over baseline), or the window is
            80% full; nothing otherwise. Quick-lane sessions are simply restarted past `context_fast_reset_at`
            (they carry no state: the daemon cross-feeds exchanges between lanes).
  render()  the one-screen view for `martin context`, /context and the voice answer.

Compaction itself is native to each brain (Claude `/compact <focus>`, Codex `thread/compact/start`), with a
summary hand-off (ask for 120 words, start fresh, seed the summary) when native compaction fails.
Config: context_auto = true, context_compact_at = 20000, context_fast_reset_at = 8000, context_urgent_pct = 0.8.
"""

from __future__ import annotations

import time

DEFAULT_WINDOW = 200_000
COMPACT_FOCUS = ("Keep: open tasks and their current state, decisions made, what the user prefers, and the file paths, ids "
                 "and names in play. Drop: pleasantries, tool output details, resolved tangents, and anything already "
                 "saved in memory files.")
SUMMARY_ESTIMATE = 2500          # tokens a fresh summary adds on top of the baseline


class Meter:
    def __init__(self, name: str, window: int = DEFAULT_WINDOW):
        self.name = name
        self.window = window
        self.model = ""
        self.reset()

    def reset(self):
        """A fresh session: nothing used yet."""
        self.tokens = 0
        self.baseline = 0
        self.turns = 0
        self.started = time.time()
        self.compactions = 0
        self.last_compact_turn = 0
        self.last_compact_at = 0.0
        self.estimated = False
        self.active = False

    def update(self, tokens: int = 0, window: int | None = None, model: str | None = None):
        if tokens and tokens > 0:
            if not self.baseline or tokens < self.baseline:
                self.baseline = int(tokens)                   # the first request is all fixed overhead; it can only be lower
            self.tokens = int(tokens)
            self.estimated = False
            self.active = True
        if window:
            self.window = int(window)
        if model:
            self.model = model

    def turn(self):
        self.turns += 1

    def compacted(self, after: int | None = None):
        self.compactions += 1
        self.last_compact_turn = self.turns
        self.last_compact_at = time.time()
        self.tokens = int(after if after else min(self.tokens or 10 ** 9, self.baseline + SUMMARY_ESTIMATE))   # never "grows"
        self.estimated = after is None

    @property
    def growth(self) -> int:
        return max(0, self.tokens - self.baseline)

    @property
    def pct(self) -> float:
        return self.tokens / self.window if self.window else 0.0

    def snapshot(self) -> dict:
        return {"name": self.name, "model": self.model, "tokens": self.tokens, "window": self.window, "pct": round(self.pct, 3),
                "baseline": self.baseline, "growth": self.growth, "turns": self.turns, "compactions": self.compactions,
                "started": self.started, "estimated": self.estimated, "active": self.active}


def decide(m: Meter, cfg: dict, now: float | None = None):
    """("compact", why) or None. Pure: easy to test, no side effects."""
    if not cfg.get("context_auto", True) or not m.active:
        return None
    now = now or time.time()
    if m.tokens >= float(cfg.get("context_urgent_pct", 0.8)) * m.window:
        return "compact", f"the window is {round(100 * m.pct)}% full"
    if (m.growth >= int(cfg.get("context_compact_at", 20000)) and m.turns - m.last_compact_turn >= 2
            and now - m.last_compact_at > 120):
        return "compact", f"the conversation has grown {fmt(m.growth)} tokens past the baseline"
    return None


def decide_fast(m: Meter, cfg: dict):
    """The quick lane keeps no state worth compacting: restart it when it has grown."""
    if cfg.get("context_auto", True) and m.active and m.growth >= int(cfg.get("context_fast_reset_at", 8000)):
        return "new", f"the quick lane grew {fmt(m.growth)} tokens"
    return None


def fmt(n: float) -> str:
    n = int(n)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1000:.0f}k"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def bar(pct: float, width: int = 10) -> str:
    full = max(0, min(width, round(pct * width)))
    return "▓" * full + "░" * (width - full)


def ago(ts: float) -> str:
    s = max(0, time.time() - ts)
    return f"{int(s // 3600)}h{int(s % 3600 // 60):02d}m" if s >= 3600 else f"{int(s // 60)}m"


def render(snaps: list[dict], active: str, cfg: dict | None = None) -> str:
    """One line per brain, then the policy. Works the same for Claude, Codex and the quick lane."""
    cfg = cfg or {}
    lines = []
    for s in snaps:
        tag = "  ◀ active" if s["name"] == active else ""
        if not s["active"]:
            lines.append(f"{s['name']:7} no session yet{tag}")
            continue
        est = "~" if s["estimated"] else ""
        extra = f"{s['turns']} turns · {ago(s['started'])}" + (f" · compacted {s['compactions']}x" if s["compactions"] else "")
        lines.append(f"{s['name']:7} {bar(s['pct'])} {est}{fmt(s['tokens'])} / {fmt(s['window'])} ({round(100 * s['pct'])}%)"
                     f"  [base {fmt(s['baseline'])} + talk {est}{fmt(s['growth'])}]  {extra}"
                     + (f"  {s['model']}" if s["model"] else "") + tag)
    if cfg.get("context_auto", True):
        lines.append(f"auto: compact at +{fmt(int(cfg.get('context_compact_at', 20000)))} over baseline, or {round(100 * float(cfg.get('context_urgent_pct', 0.8)))}% full;"
                     f" new session after {cfg.get('session_idle_minutes', 30)} min idle")
    else:
        lines.append("auto-compaction is off (martin context auto on)")
    return "\n".join(lines)
