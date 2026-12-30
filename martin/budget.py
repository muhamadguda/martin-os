"""The usage budget: how much of your Claude limit MARTIN may use on his own, and the cheapest model for each job.

  martin budget                          where the limit stands, and what each watch used
  martin budget reserve 25               stop his own work when only 25% of the week (or of the 5 hours) is left
  martin budget day 1.50                 his own work may use this much a day, at list prices
  martin budget share "<watch>" 10       one watch gets at most this part of the day, in percent
  martin budget pick "<instructions>"    which model a job like this would get

What you ask for always runs: the reserve is for you. His own work (watches, check-ins, the nightly tidy, the day fetch)
stops at the reserve, at the day's amount, or at a watch's share, and goes on by itself when there is room again.

Where the limit stands comes from Claude itself: the note it sends along with answers (saw()), and the history the Claude
app keeps on this PC. Costs are what Claude reports per run, a measure of size and not a bill.
Config: budget_reserve = 20, budget_day = 2.0, jobs_model = "auto". Files: ~/.config/martin/budget.json, ~/.cache/martin/plan.json.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

FILE = Path.home() / ".config/martin/budget.json"
SEEN = Path.home() / ".cache/martin/plan.json"
LOGS = Path.home() / "Martin/logs"
WEEK, HOURS = 7 * 86400, 5 * 3600
SHARE = 15                                           # percent of the day, for a watch without one of its own
TIERS = ("haiku", "sonnet", "opus")


def _read(path, default):
    try:
        v = json.loads(Path(path).read_text(encoding="utf-8"))
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def _write(path, v):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


# ---- where the limit stands ---------------------------------------------------------------------------------
def saw(event: dict):
    """Claude's own note about the limit, sent along in its output."""
    i = event.get("rate_limit_info") or {}
    kind = {"five_hour": "hours", "seven_day": "week"}.get(i.get("rateLimitType"))
    used = 1.0 if i.get("status") == "rejected" else i.get("utilization")
    if not kind or not isinstance(used, (int, float)):
        return
    d = _read(SEEN, {})
    d[kind] = {"used": round(min(100.0, used * 100 if used <= 1 else used), 1), "resets": i.get("resetsAt") or 0, "seen": time.time()}
    try:
        _write(SEEN, d)
    except OSError:
        pass


def _app() -> dict:
    f = Path(os.environ.get("APPDATA", Path.home())) / "Claude/plan-usage-history.json"
    try:
        s = max(_read(f, {}).get("samples") or [], key=lambda s: s["t"])
        return {k: {"used": float(s["u"][n]), "resets": 0, "seen": s["t"] / 1000} for k, n in (("hours", "fh"), ("week", "sd")) if n in s["u"]}
    except (ValueError, KeyError, TypeError):
        return {}


def plan(now: float | None = None) -> dict:
    """{"week": {"used": 61.0, "resets": …}, "hours": …}; what isn't known, or is over since, is left out."""
    now = now or time.time()
    own, app, out = _read(SEEN, {}), _app(), {}
    for kind, length in (("week", WEEK), ("hours", HOURS)):
        best = max((x for x in (own.get(kind), app.get(kind)) if x), key=lambda x: x["seen"], default=None)
        if best and now - best["seen"] <= length and not (best["resets"] and now > best["resets"]):
            out[kind] = best
    return out


# ---- what was used today ------------------------------------------------------------------------------------
_today = {"day": "", "at": 0, "by": {}, "own": 0.0, "all": 0.0}


def today() -> dict:
    """Costs so far today: {"own": his own work, "all": everything, "by": {watch id: cost}}. Reads only what is new in the log."""
    day = f"{datetime.now():%Y-%m-%d}"
    if _today["day"] != day:
        _today.update(day=day, at=0, by={}, own=0.0, all=0.0)
    try:
        with open(LOGS / f"{day}.jsonl", "rb") as f:
            f.seek(_today["at"])
            for line in f:
                if not line.endswith(b"\n"):
                    break
                _today["at"] += len(line)
                if b'"usage"' not in line:
                    continue
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                c = r.get("cost_usd")
                if r.get("event") != "usage" or not isinstance(c, (int, float)):
                    continue
                _today["all"] += c
                if r.get("own"):
                    _today["own"] += c
                    w = str(r.get("watch") or r.get("title") or "other")
                    _today["by"][w] = _today["by"].get(w, 0) + c
    except OSError:
        pass
    return _today


# ---- may he? ------------------------------------------------------------------------------------------------
def allow(cfg: dict, watch: str = "") -> tuple[bool, str]:
    """May he start something on his own now? And if not, why, in words for the user."""
    reserve = float(cfg.get("budget_reserve", 20))
    p = plan()
    for kind, name in (("week", "this week's"), ("hours", "the current")):
        if kind in p and 100 - p[kind]["used"] <= reserve:
            return False, f"{max(0, round(100 - p[kind]['used']))}% of {name} Claude limit is left, and I keep the last {reserve:g}% for you"
    from martin import modes
    if modes.saving():
        return False, "the battery has to last, and my own work waits for the charger"
    if watch == "goals":                            # the user named the outcome, so only the reserve holds it back
        return True, ""
    t, day = today(), float(cfg.get("budget_day", 2.0))
    if day and t["own"] >= day:
        return False, f"today's ${day:.2f} for my own work is used up"
    if watch and day:
        share_ = float(_read(FILE, {}).get("shares", {}).get(watch, SHARE))
        if t["by"].get(watch, 0) >= day * share_ / 100:
            return False, f"this watch used its {share_:g}% of today's budget"
    return True, ""


# ---- the cheapest model that can do it ----------------------------------------------------------------------
HARD = re.compile(r"\b(research|compare|comparison|analy[sz]e|analysis|investigate|plan|strategy|design|architect\w*|refactor|debug|"
                  r"root cause|report|essay|proposal|contract|legal|tax|medical|thesis|thorough\w*|in depth|deep)\b", re.I)
CODE = re.compile(r"\b(code|repo(sitory)?|build|compile|bug|test suite|function|typescript|python|rust|react|api|database|sql|deploy\w*)\b", re.I)
CARE = re.compile(r"\b(important|careful\w*|critical|exact\w*|double.?check|don'?t get (this|it) wrong|best possible)\b", re.I)
EASY = re.compile(r"^\W*(please )?(check|list|find|look up|tell me|what|when|which|count|convert|rename|translate|summari[sz]e|extract|fetch|get)\b", re.I)


def score(text: str) -> int:
    hard = len({w.group(0).lower() for w in HARD.finditer(text)})
    n = 2 * min(2, hard) + 2 * bool(CODE.search(text)) + 2 * bool(CARE.search(text))
    return n + (len(text) > 700) + (len(text) > 2500) - bool(EASY.match(text))


def pick(text: str, key: str = "", low: bool = False) -> tuple[str, str]:
    """(model, why). `key` is the errand it belongs to: one that failed with a small model gets a bigger one from then on."""
    n = score(text)
    tier = 0 if n <= 1 else 1 if n <= 6 else 2
    why = ("a simple look-up", "needs some thought", "hard, or it matters a lot")[tier]
    if low and tier == 2:
        tier, why = 1, "hard, but the limit is getting low"
    learned = _read(FILE, {}).get("learned", {}).get(key)
    if learned in TIERS and TIERS.index(learned) > tier:
        tier, why = TIERS.index(learned), "a smaller model didn't manage it before"
    return TIERS[tier], why


def bigger(model: str) -> str | None:
    i = TIERS.index(model) if model in TIERS else len(TIERS)
    return TIERS[i + 1] if i + 1 < len(TIERS) else None


def learn(key: str, model: str):
    d = _read(FILE, {})
    d.setdefault("learned", {})[key] = model
    _write(FILE, d)


def low() -> bool:
    return any(100 - w["used"] < 35 for w in plan().values())


# ---- showing it ---------------------------------------------------------------------------------------------
def _when(w):
    if not w.get("resets"):
        return ""
    t = datetime.fromtimestamp(w["resets"])
    return " · starts over " + (t.strftime("%H:%M") if t.date() == datetime.now().date() else t.strftime("%A %H:%M"))


MORE = [{"id": "up", "label": "More"}, {"id": "down", "label": "Less"}]


def page(m):
    cfg, p, t = m.cfg, plan(), today()
    reserve, day = float(cfg.get("budget_reserve", 20)), float(cfg.get("budget_day", 2.0))
    ok, why = allow(cfg)
    rows = []
    for k, n in (("week", "This week"), ("hours", "These 5 hours")):
        w = p.get(k)
        rows.append({"id": k, "glyph": "gauge", "group": "Claude limit", "title": n,
                     "text": f"{round(w['used'])}% used{_when(w)}" if w else "Not known yet", **({"meter": w["used"] / 100} if w else {})})
    own = "What MARTIN does on his own"
    rows += [{"id": "own", "glyph": "clock", "group": own, "title": "Running as usual" if ok else "Waiting",
              "text": f"${t['own']:.2f} of ${day:.2f} used today" if ok else why[0].upper() + why[1:], "meter": min(1, t["own"] / day) if day else 0},
             {"id": "reserve", "glyph": "shield", "group": own, "title": f"Kept for you: {reserve:g}%", "text": "His own work stops there", "actions": MORE},
             {"id": "day", "glyph": "clock", "group": own, "title": f"A day: ${day:.2f}", "text": "At list prices, as Claude reports them", "actions": MORE}]
    shares = _read(FILE, {}).get("shares", {})
    titles = {w["id"]: w["title"] for w in m.heartbeat.watches}
    for w in sorted(titles, key=lambda w: (-t["by"].get(w, 0), titles[w])):
        s, used = float(shares.get(w, SHARE)), t["by"].get(w, 0)
        rows.append({"id": "w:" + w, "glyph": "eye", "group": "Watches", "title": titles[w], "text": f"Up to {s:g}% of a day · ${used:.2f} today",
                     "meter": min(1, used / (day * s / 100)) if day and s else 0, "actions": MORE})
    return {"title": "Budget", "glyph": "gauge", "text": f"${t['own']:.2f} of ${day:.2f} used on his own today" if ok else "Waiting: " + why, "rows": rows}


def _set(m, key, v):
    from martin.daemon import save_setting
    m.cfg[key] = v
    save_setting(key, v)
    return f"I keep {v:g}% for you." if key == "budget_reserve" else f"Up to ${v:.2f} a day on my own."


def press(m, row, action):
    up = action == "up"
    if row == "reserve":
        return _set(m, "budget_reserve", min(80, max(0, float(m.cfg.get("budget_reserve", 20)) + (5 if up else -5))))
    if row == "day":
        return _set(m, "budget_day", round(min(50, max(0.25, float(m.cfg.get("budget_day", 2.0)) + (0.25 if up else -0.25))), 2))
    if row.startswith("w:"):
        return share(row[2:], float(_read(FILE, {}).get("shares", {}).get(row[2:], SHARE)) + (5 if up else -5))
    raise ValueError("This row is gone.")


def share(watch: str, percent: float) -> str:
    percent = min(100.0, max(0.0, percent))
    d = _read(FILE, {})
    d.setdefault("shares", {})[watch] = percent
    _write(FILE, d)
    return f"Up to {percent:g}% of a day." if percent else "It won't run on its own."


def call(m, cmd):
    act = cmd.get("action")
    if act in ("reserve", "day"):
        v = float(cmd["value"])
        if not 0 <= v <= 100:
            raise ValueError("That isn't a sensible number.")
        return _set(m, "budget_" + act, v)
    if act == "share":
        w = m.heartbeat.find_watch(str(cmd["watch"]))
        if not w:
            raise ValueError("No single watch matches that.")
        return w["title"] + ": " + share(w["id"], float(cmd["value"]))
    return "\n".join(f"{r['title']:<34} {r['text']}" for r in page(m)["rows"])


def cli(rest):
    from martin import abilities
    act = rest[0] if rest else "show"
    try:
        if act == "pick" and len(rest) > 1:
            print(*pick(" ".join(rest[1:]), low=low()), sep=": ")
            return 0
        if act in ("reserve", "day") and len(rest) == 2:
            return abilities.ask_cli("budget", action=act, value=float(rest[1].strip("%$")))
        if act == "share" and len(rest) >= 3:
            return abilities.ask_cli("budget", action="share", watch=" ".join(rest[1:-1]), value=float(rest[-1].strip("%")))
        if act == "show":
            return abilities.ask_cli("budget", action="show")
    except ValueError:
        pass
    print(__doc__.strip())
    return 2
