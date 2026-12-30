"""Limits: what MARTIN may touch, private mode, and the panic button.

  martin limits [list]
  martin limits set folder "D:/Taxes" never          app | folder | task | tool; never | look | ask | normal
  martin limits set app "WhatsApp" look
  martin limits rm folder "D:/Taxes"
  martin panic | panic off                           stop everything at once; nothing works again until "off"
  martin private on [30m] | off | status             nothing is written down or remembered

never   he can't open it at all       look    he may read, not change
ask     every use needs your yes      normal  the usual rules (his gate still asks before anything risky)

Limits only ever add to the gate; no level here skips a question the gate asks. They are checked in three places: the gate
in front of every command and connected service (cli.gate_hook), Claude Code's own deny rules for reading and writing files
(host.claude_settings), and his hands (uia.py). It is not an operating-system wall: a script he wrote himself could build a
path out of pieces, so a command he can't see through is asked about when a folder is closed.

Loosening a limit, leaving private mode or lifting a panic from inside MARTIN needs the user's yes (gate.py).
Files: ~/.config/martin/limits.json, PANIC, PRIVATE.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

from martin.host import WINDOWS

DIR = Path.home() / ".config/martin"
LEVELS = ("never", "look", "ask", "normal")
SCOPES = ("app", "folder", "task", "tool")
WORDS = {"never": "Never", "look": "Look only", "ask": "Ask every time", "normal": "Normal"}
PANICKED = "Everything is stopped. The user pressed the panic button; only they can start MARTIN again."


def _file():
    return DIR / "limits.json"


def rules() -> list[dict]:
    """The limits. A file that can't be read is an error for whoever asks, never "no limits"."""
    try:
        all_ = json.loads(_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(all_, list) or any(r.get("scope") not in SCOPES or r.get("level") not in LEVELS or not r.get("what") for r in all_):
        raise ValueError("The limits file can't be read.")
    return all_


def _save(all_):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(all_, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_file())


def norm(path: str) -> str:
    p = os.path.expandvars(os.path.expanduser(str(path).strip().strip("\"'")))
    if WINDOWS:
        p = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:", p.replace("\\", "/"))
        if re.fullmatch(r"[a-zA-Z]:", p):
            p += "/"
    p = os.path.normpath(p)
    return (p.replace("\\", "/").lower() if WINDOWS else p).rstrip("/") or "/"


def inside(path: str, folder: str) -> bool:
    p, f = norm(path), norm(folder)
    return p == f or p.startswith(f + "/")


def put(scope: str, what: str, level: str) -> str:
    what = " ".join(str(what).split())
    if scope not in SCOPES or level not in LEVELS or not what:
        raise ValueError("Say what kind (app, folder, task or tool), which one, and never, look, ask or normal.")
    if scope == "folder":
        full = Path(os.path.expandvars(os.path.expanduser(what)))
        if not full.is_absolute():
            raise ValueError("Give the whole path of the folder.")
        if level in ("never", "look") and inside(str(Path.home() / "Martin"), str(full)):
            raise ValueError("MARTIN himself lives in there, so that folder can't be closed.")
        what = str(full)
    same = (lambda a: norm(a) == norm(what)) if scope == "folder" else (lambda a: a.lower() == what.lower())
    rest = [r for r in rules() if not (r["scope"] == scope and same(r["what"]))]
    _save(rest + ([] if level == "normal" else [{"scope": scope, "what": what, "level": level, "since": time.time()}]))
    return f"{what}: {WORDS[level].lower()}."


def level(scope: str, *names: str) -> tuple[str, str]:
    """The strictest limit on any of these names, and what it was set on."""
    best = ("normal", "")
    for r in rules():
        if r["scope"] != scope:
            continue
        for n in names:
            hit = inside(n, r["what"]) if scope == "folder" else r["what"].lower() in str(n).lower()
            if n and hit and LEVELS.index(r["level"]) < LEVELS.index(best[0]):
                best = (r["level"], r["what"])
    return best


# ---- panic and private: a file each, so every process sees them at once -------------------------------------
def panicked() -> bool:
    return (DIR / "PANIC").exists()


def private() -> bool:
    f = DIR / "PRIVATE"
    try:
        until = float(f.read_text() or 0)
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    if until and time.time() > until:
        f.unlink(missing_ok=True)
        return False
    return True


def set_private(on: bool, minutes: float = 0):
    DIR.mkdir(parents=True, exist_ok=True)
    f = DIR / "PRIVATE"
    if on:
        f.write_text(str(time.time() + minutes * 60 if minutes else 0))
    else:
        f.unlink(missing_ok=True)


# ---- the check in front of every tool -----------------------------------------------------------------------
# A command is taken apart for paths; one that hides what it does can't be judged by its words.
_OPAQUE = re.compile(r"\b(python3?|py|node|perl|ruby|php|deno|bun)\b[^|;&]*(\s-(c|e)\b|<<|\s-\s*$)|frombase64|\biex\b|invoke-expression|\beval\b", re.I)
_PATHS = re.compile(r"""(?:[a-zA-Z]:[\\/]|~[\\/]|/[a-zA-Z](?=/)|\$HOME[\\/]|\$env:\w+[\\/]|%\w+%[\\/])[^"'|;&<>\n]*""", re.I)


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


def _mentions(text: str, folder: str, cwd: str) -> bool:
    """Does this command or input name something in the folder?"""
    flat = re.sub(r"[\"'`^]", "", text)
    env = re.sub(r"\$env:(\w+)", lambda m: os.environ.get(m.group(1).upper(), m.group(0)), flat, flags=re.I)
    env = env.replace("$HOME", str(Path.home())).replace("${HOME}", str(Path.home()))
    want = norm(folder)
    for m in _PATHS.finditer(env):
        words = m.group(0)
        # A path may hold spaces, so each shorter reading counts too.
        parts = words.split(" ")
        if any(inside(" ".join(parts[:n]), folder) for n in range(1, len(parts) + 1)):
            return True
    low = re.sub(r"/+", "/", env.replace("\\", "/").lower())
    if want in low or (WINDOWS and "/" + want[0] + want[2:] in low):
        return True
    # Relative words, from where the command runs.
    if cwd:
        for part in re.split(r"[|;&<>=\n]", flat[:20_000]):
            words = part.split()
            for i, w in enumerate(words):
                if not w.startswith("-") and any(inside(os.path.join(cwd, " ".join(words[i:i + n])), folder) for n in range(1, 6)):
                    return True
    return False


def check(tool: str, inp: dict, cwd: str = "") -> tuple[str, str] | None:
    """("deny" | "ask", why) when a limit has something to say about this tool call, else None."""
    if panicked():
        return "deny", PANICKED
    try:
        all_ = rules()
    except (OSError, ValueError):
        return "deny", "The user's limits can't be read, so nothing runs until ~/.config/martin/limits.json is put right."
    if not all_:
        return None
    from martin.checkpoints import paths_for_tool
    asks = None
    text = "\n".join(_strings(inp))
    shell = tool in ("Bash", "PowerShell", "Monitor")
    lvl, what = level("tool", tool)
    if lvl == "never":
        return "deny", f"The user has closed {what} to you. Don't look for a way around it."
    if lvl in ("look", "ask"):
        asks = f"use {what}, which you asked to be asked about"
    for r in (r for r in all_ if r["scope"] == "folder"):
        name = Path(r["what"]).name or r["what"]
        hit = inside(cwd, r["what"]) if cwd else False
        hit = hit or _mentions(text, r["what"], cwd if shell else "")
        if hit and r["level"] == "never":
            return "deny", f"The user has closed the folder {name} to you. Don't look for a way around it; say so if you need it."
        if hit and r["level"] == "look":
            writes = [p for p in paths_for_tool(tool, inp) if inside(p if os.path.isabs(p) or p.startswith("~") else os.path.join(cwd or ".", p), r["what"])]
            if writes or tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                return "deny", f"The user lets you look in {name}, not change it."
            if shell and (_OPAQUE.search(text) or not _reads(text)):
                asks = asks or f"run a command in {name}, where you may only look"
        if hit and r["level"] == "ask":
            asks = asks or f"work in {name}, which you asked to be asked about"
        if not hit and shell and r["level"] == "never" and _OPAQUE.search(text):
            asks = asks or f"run a script I can't see through, while {name} is closed to me"
    if shell and (m := re.search(r"\bmartin(?:\.exe)?\s+(?:launch|open)\s+(.+)", text)):
        lvl, what = level("app", m.group(1))
        if lvl == "never":
            return "deny", f"The user has closed {what} to you."
        if lvl == "ask":
            asks = asks or f"open {what}, which you asked to be asked about"
    return ("ask", asks) if asks else None


_READERS = re.compile(r"^(cd|ls|dir|cat|head|tail|less|grep|rg|find|wc|file|stat|du|tree|echo|pwd|sort|uniq|cut|diff|git (log|status|diff|show)|"
                      r"get-\w+|select-\w+|where-\w+|sort-\w+|measure-\w+|format-\w+|foreach-\w+|test-path|type|gc|gci|martin-web|martin (find|recall))\b", re.I)


def _reads(cmd: str) -> bool:
    if re.search(r"(?<![0-9&])>(?!&)|\s-(delete|exec)\b", cmd):
        return False
    return all(_READERS.match(p.strip()) for p in re.split(r"\|\||&&|[|;&\n]", cmd) if p.strip())


def app(exe: str, name: str, changes: bool = True):
    """His hands on a window (uia.py). Raises PermissionError when closed; returns True when the user must say yes."""
    if panicked():
        raise PermissionError(PANICKED)
    lvl, what = level("app", exe, name)
    if lvl == "never" or lvl == "look" and changes:
        raise PermissionError(f"The user {'has closed ' + what + ' to you' if lvl == 'never' else 'lets you look at ' + what + ', not use it'}.")
    return lvl == "ask"


def deny_rules() -> list[str]:
    """For Claude Code's own settings: closed folders can't be read or searched, look-only ones not written, and
    MARTIN's own limits are never his to edit."""
    def glob(p):
        p = str(p).replace("\\", "/").rstrip("/")
        return "/" + re.sub(r"^([a-zA-Z]):", lambda m: "/" + m.group(1).lower(), p) + "/**"
    out = [f"Edit({glob(DIR)})"]
    for r in rules():
        if r["scope"] == "folder" and r["level"] in ("never", "look"):
            out += [f"Edit({glob(r['what'])})"] + ([f"Read({glob(r['what'])})"] if r["level"] == "never" else [])
    return out


# ---- the daemon's side --------------------------------------------------------------------------------------
def stop_everything(m) -> str:
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "PANIC").write_text(str(time.time()))
    m.log({"event": "panic"})
    pend = m.confirm_pending
    if pend:
        pend["ok"] = False
        pend["event"].set()
    m.cancel()
    n = 0
    for j in list(m.jobs.jobs.values()):
        if j.status in ("running", "queued"):
            m.jobs.cancel(j.id)
            n += 1
    for b in [*m.brains.values(), m.fast]:
        proc = getattr(b, "proc", None)
        if proc and proc.poll() is None:
            from martin import host
            try:
                host.kill_tree(proc)
            except OSError:
                pass
        if b:
            b.proc = None
    if getattr(m, "browser", None):
        try:
            m.browser.call(["close"])
        except Exception:
            pass
    m.push()
    return "Everything is stopped" + (f", with {n} job{'s' if n != 1 else ''} cancelled" if n else "") + ". Start me again in mission control, under Limits."


def start_again(m) -> str:
    (DIR / "PANIC").unlink(missing_ok=True)
    m.log({"event": "panic-over"})
    import threading
    threading.Thread(target=m.brain.warm, daemon=True).start()
    m.push()
    return "I'm back. The jobs I dropped stay cancelled."


def go_private(m, on: bool, minutes: float = 0) -> str:
    was = private()
    set_private(on, minutes)
    if was and not on:                               # what was said in private doesn't stay in the conversation either
        forget(m)
    m.push()
    if not on:
        return "Private mode is off. I kept nothing from it."
    return "Private mode is on" + (f" for {minutes:g} minutes" if minutes else "") + ". Nothing is written down or remembered."


def forget(m):
    for b in [*m.brains.values(), m.fast]:
        if b:
            b.reset()
    m.missed = {k: [] for k in m.missed}
    m.last_exchange = None
    m.topic = ""


_was = {"private": False}


def tick(m):
    now = private()
    if _was["private"] and not now:                  # its time ran out
        forget(m)
        m.push()
    _was["private"] = now


def intent(m, text):
    t = re.sub(r"^\W*(?:hey |ok(?:ay)? )?(?:martin\W+)?", "", text.lower()).strip(" .!?")
    if re.fullmatch(r"(panic|emergency stop|stop everything(?: now| you'?re doing)?|kill switch)", t):
        return stop_everything(m)
    if re.fullmatch(r"(?:go |turn on )?(private mode|private)(?: on)?|(?:let'?s )?go private|off the record", t):
        return go_private(m, True)
    if re.fullmatch(r"(?:turn off |leave |end |stop )private(?: mode)?|private(?: mode)? off|back on the record", t):
        return go_private(m, False)
    return None


def call(m, cmd):
    act = cmd.get("action")
    if act == "panic":
        return stop_everything(m)
    if act == "panic_off":
        return start_again(m)
    if act == "private":
        return go_private(m, bool(cmd.get("on")), float(cmd.get("minutes") or 0))
    if act == "changed":                             # the open sessions still have the old rules
        for b in m.brains.values():
            if not b.busy:
                b.reset()
                b.warm()
        return "Done."
    raise ValueError("Unknown.")


def page(m):
    stopped, quiet = panicked(), private()
    rows = [{"id": "panic", "glyph": "stop", "title": "Everything is stopped" if stopped else "Stop everything",
             "text": "Nothing runs until you start MARTIN again" if stopped else "Jobs, his hands, the browser and his answers, at once",
             "actions": [{"id": "off", "label": "Start again"}] if stopped else [{"id": "on", "label": "Stop", "sure": True}]},
            {"id": "private", "glyph": "hide", "title": "Private mode", "text": "Nothing is written down or remembered", "on": quiet}]
    kinds = {"app": "App", "folder": "Folder", "task": "Task", "tool": "Tool"}
    for r in rules():
        rows.append({"id": f"{r['scope']}:{r['what']}", "glyph": "shield", "group": "Limits", "title": r["what"],
                     "text": f"{kinds[r['scope']]} · {WORDS[r['level']]}",
                     "actions": [{"id": LEVELS[(LEVELS.index(r["level"]) + 1) % 3], "label": WORDS[LEVELS[(LEVELS.index(r["level"]) + 1) % 3]]},
                                 {"id": "normal", "label": "Remove", "sure": True}]})
    if len(rows) == 2:
        rows.append({"id": "none", "glyph": "shield", "group": "Limits", "title": "No limits of your own yet",
                     "text": "Tell MARTIN \"never open my Taxes folder\" or \"ask me before you use WhatsApp\""})
    n = len(rules())
    text = "Everything is stopped" if stopped else "Private mode is on" if quiet else f"{n} set by you" if n else "None of your own yet"
    return {"title": "Limits", "glyph": "shield", "text": text, "rows": rows}


def press(m, row, action):
    if row == "panic":
        return start_again(m) if action == "off" else stop_everything(m)
    if row == "private":
        return go_private(m, not private())
    scope, _, what = row.partition(":")
    said = put(scope, what, action)
    call(m, {"action": "changed"})
    return said


def cli(rest):
    from martin import abilities
    name = sys.argv[1] if len(sys.argv) > 1 else "limits"
    if name == "panic":
        if rest[:1] == ["off"]:
            return abilities.ask_cli("panic", action="panic_off")
        r = abilities.ask("panic", action="panic", timeout=30)
        if not r.get("ok"):                          # no daemon to ask: the gate still closes at once
            DIR.mkdir(parents=True, exist_ok=True)
            (DIR / "PANIC").write_text(str(time.time()))
        print(r["text"]); return 0
    if name == "private":
        if rest[:1] in ([], ["status"]):
            print("Private mode is " + ("on." if private() else "off.")); return 0
        from martin.heartbeat import parse_every
        on = rest[0] == "on"
        return abilities.ask_cli("private", action="private", on=on, minutes=parse_every(rest[1]) / 60 if on and len(rest) > 1 else 0)
    if not rest or rest[0] == "list":
        for r in rules():
            print(f"{r['scope']:<7} {WORDS[r['level']]:<15} {r['what']}")
        if not rules():
            print("No limits set. MARTIN's gate still asks before anything risky.")
        return 0
    try:
        if rest[0] == "set" and len(rest) >= 4:
            print(put(rest[1], " ".join(rest[2:-1]), rest[-1]))
        elif rest[0] == "rm" and len(rest) >= 3:
            print(put(rest[1], " ".join(rest[2:]), "normal"))
        else:
            print(__doc__.strip()); return 2
    except ValueError as e:
        print(e, file=sys.stderr); return 1
    abilities.ask("limits", action="changed", timeout=20)
    return 0
