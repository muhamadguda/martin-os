"""`martin doctor` (and /doctor on Telegram): is everything actually working?

One screen, one line per thing: ✓ fine, ⚠ worth a look, ✗ broken, each with the fix. Fast by default (a few
seconds); `--deep` also asks Claude which connectors are connected (about 30 s).

Also `martin skills list|sync`: the shared skills folder ~/Martin/skills is linked into ~/.claude/skills,
~/.codex/skills and ~/.agents/skills, so Claude and Codex have exactly the same skills.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from martin import host

HOME = Path.home()
CONFIG = HOME / ".config/martin/config.toml"
SKILLS = HOME / "Martin" / "skills"
SKILL_TARGETS = (HOME / ".claude/skills", HOME / ".codex/skills", HOME / ".agents/skills")
OK, WARN, BAD = "✓", "⚠", "✗"


def _run(cmd, timeout=10) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str))
        return (r.stdout or r.stderr or "").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _cfg() -> dict:
    out = {}
    try:
        for line in CONFIG.read_text().splitlines():
            m = re.match(r'^(\w+)\s*=\s*"?([^"#]*?)"?\s*(?:#.*)?$', line)
            if m:
                out[m.group(1)] = m.group(2).strip()
    except OSError:
        pass
    return out


def checks(deep: bool = False) -> list[tuple[str, str, str]]:
    """[(symbol, what, detail or fix)]"""
    rows: list[tuple[str, str, str]] = []

    def add(sym, what, detail=""):
        rows.append((sym, what, detail))

    # services
    from martin.host import WINDOWS
    if WINDOWS:
        from martin.host import supervise
        checks = [("martin", "daemon", supervise.daemon_process()),
                  ("martin-telegram", "Telegram bridge", supervise.service_process("martin.telegram_bridge")),
                  ("martin-remote", "phone companion", supervise.service_process("martin.remote"))]
        for unit, label, proc in checks:
            add(OK if proc else (WARN if unit == "martin-remote" else BAD),
                f"{label} {'is running' if proc else 'is not running'}",
                "" if proc else ("martin remote start" if unit == "martin-remote"
                                 else "martin channel start" if unit == "martin-telegram" else "martin restart"))
    else:
        for unit in ("martin", "martin-island", "martin-decision", "martin-telegram"):
            st = _run(["systemctl", "--user", "is-active", unit], 5)
            if st == "active":
                add(OK, f"{unit} is running")
            else:
                add(BAD if unit in ("martin", "martin-telegram") else WARN, f"{unit} is {st or 'unknown'}", f"systemctl --user restart {unit}")
    # the daemon answers
    status = _run(["martin", "status"], 8)
    add(OK if '"state"' in status else BAD, "daemon answers" if '"state"' in status else "daemon does not answer", "" if '"state"' in status else "martin restart")
    # config
    cfg = _cfg()
    for key, why in (("quiet_hours", "your sleep hours"), ("shift", "your shift"), ("connectors", "claude.ai connectors in the brain")):
        add(OK if key in cfg else WARN, f"config {key} = {cfg.get(key, 'not set')}", "" if key in cfg else f"set {key} in ~/.config/martin/config.toml ({why})")
    if cfg.get("connectors") not in ("true", "True"):
        add(OK, "connectors run in the helper, not the conversation", "by design: saves ~16k tokens a session; martin helper \"<task>\"")
    # Telegram
    try:
        from martin import telegram_bridge as T
        tok = T.read_token()
        if not tok:
            add(WARN, "Telegram: no token", 'echo "$TOKEN" | martin channel token')
        else:
            me = T.Telegram(tok).call("getMe", timeout=10)
            with T.store() as d:
                paired = len(d["allowed"])
            add(OK if paired else WARN, f"Telegram bot @{me.get('username')} is reachable, {paired} paired", "" if paired else "message the bot, then martin channel approve CODE")
    except Exception as e:
        add(BAD, "Telegram is not reachable", re.sub(r"\d{6,}:[\w-]{20,}", "<token>", str(e))[:100])
    # brains
    claude = shutil.which("claude") or str(HOME / ".local/share/mise/shims/claude")
    add(OK if Path(claude).exists() else BAD, "Claude CLI found" if Path(claude).exists() else "Claude CLI missing")
    try:                                            # its words when signed in name the account: only yes or no here
        signed = json.loads(_run([claude, "auth", "status"], 20)).get("loggedIn")
    except (ValueError, AttributeError):
        signed = None
    if signed is not None:
        add(OK if signed else BAD, "Claude is signed in" if signed else "Claude is signed out, so MARTIN can't think",
            "" if signed else "claude auth login")
    codex = shutil.which("codex")
    if codex:
        n = len([l for l in _run(["codex", "mcp", "list"], 15).splitlines()[1:] if l.strip()])
        add(OK, f"Codex CLI found, {n} MCP servers configured")
    else:
        add(WARN, "Codex CLI missing", "the second brain won't be available")
    # skills parity
    names = sorted(p.name for p in SKILLS.iterdir() if (p / "SKILL.md").exists()) if SKILLS.is_dir() else []
    missing = [n for n in names for t in SKILL_TARGETS if not (t / n).exists()]
    add(OK if not missing else WARN, f"{len(names)} shared skills, linked for Claude and Codex" if not missing else f"{len(set(missing))} shared skills aren't linked everywhere",
        "" if not missing else "martin skills sync")
    # machine
    try:
        from martin import machine as M
        r = M.readings()
        du = shutil.disk_usage(str(HOME))
        free = du.free // 2**30
        add(OK if free > 30 else WARN, f"disk: {free} GB free", "" if free > 30 else "clean up: martin ask 'find big files'")
        if r.get("temp_c") is not None:
            add(OK if r["temp_c"] < 85 else WARN, f"CPU {r['temp_c']:.0f} C")
        if r.get("battery_health_pct"):
            add(OK if r["battery_health_pct"] > 60 else WARN, f"battery health {r['battery_health_pct']:.0f}%" + (", on AC" if r.get("on_ac") else ", ON BATTERY"))
        if r.get("on_ac") is False:
            add(WARN, "the laptop is on battery", "plug it in: it is meant to run 24/7")
    except Exception as e:
        add(WARN, "machine readings failed", str(e)[:80])
    # Google Tasks
    try:
        from martin import gtasks
        if gtasks.configured():
            st = gtasks._state()
            age = (time.time() - st.get("synced", 0)) / 60
            add(OK if age < 30 else WARN, f"Google Tasks connected, last synced {age:.0f} min ago", "" if age < 30 else "check the heartbeat: martin heartbeat tick")
        else:
            add(WARN, "Google Tasks isn't connected", "martin connect google (what Gemini saves on your phone)")
    except Exception as e:
        add(WARN, "Google Tasks check failed", str(e)[:80])
    # watches
    try:
        ws = json.loads((HOME / "Martin/memory/watches.json").read_text())
        failed = [w["title"] for w in ws if str(w.get("last_said", "")).startswith("(check failed")]
        add(OK if not failed else WARN, f"{len(ws)} watches" + (f", {len(failed)} failing: {', '.join(failed[:3])}" if failed else ", none failing"),
            "" if not failed else "martin watch run <name> and read ~/Martin/jobs/<id>/trace.jsonl")
    except (OSError, ValueError):
        add(WARN, "no watches file")
    # memory freshness
    try:
        age = (time.time() - (HOME / "Martin/memory/dreams.md").stat().st_mtime) / 86400
        add(OK if age < 3 else WARN, f"memory last tidied {age:.0f} day(s) ago", "" if age < 3 else "/dream")
    except OSError:
        add(WARN, "memory has never been tidied", "/dream (it also runs nightly)")
    # connectors (slow)
    if deep:
        out = _run(["claude", "mcp", "list"], 90)
        good = [m.group(1) for m in re.finditer(r"^(claude\.ai [^:]+):.*Connected\s*$", out, re.M)]
        add(OK if good else WARN, f"{len(good)} claude.ai connectors connected: " + ", ".join(g.replace("claude.ai ", "") for g in good[:8]))
    return rows


def text(deep: bool = False) -> str:
    rows = checks(deep)
    bad = sum(1 for s, *_ in rows if s == BAD)
    warn = sum(1 for s, *_ in rows if s == WARN)
    head = "All good." if not (bad or warn) else f"{bad} broken, {warn} to look at." if bad else f"{warn} to look at."
    lines = [head]
    for sym, what, fix in rows:
        lines.append(f"{sym} {what}" + (f"  ->  {fix}" if fix else ""))
    return "\n".join(lines)


def skills(action: str = "list") -> str:
    names = sorted(p.name for p in SKILLS.iterdir() if (p / "SKILL.md").exists()) if SKILLS.is_dir() else []
    if action == "sync":
        made = []
        for t in SKILL_TARGETS:
            t.mkdir(parents=True, exist_ok=True)
            for n in names:
                dest = t / n
                if dest.is_symlink() or not dest.exists():
                    if dest.is_symlink():
                        dest.unlink()
                    host.link(dest, SKILLS / n)
                    made.append(f"{t.parent.name}/{n}")
        return f"Linked {len(names)} skills into {len(SKILL_TARGETS)} places." + (f" New: {', '.join(made[:6])}" if made else " Already in sync.")
    return ("Shared skills (~/Martin/skills):\n" + "\n".join(names)) if names else "No shared skills yet. Put a folder with a SKILL.md in ~/Martin/skills, then: martin skills sync"
