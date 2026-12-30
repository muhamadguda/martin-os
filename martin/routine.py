"""Routines: one phrase runs many steps, at once and without a model.

  martin routine save "<phrase>" "<step>" "<step>" …      e.g. "work time" "open notion" "mode focus" "volume 20" "wait 2" "say Let's go."
  martin routine run|show|rm "<phrase>" | list

Steps: open <app, file or address> · close <app> · windows <saved name> · mode <focus|calm|presentation|off> · sound <device>
       volume <0-100> · mute · unmute · brightness <0-100> · play · pause · next · say <words> · wait <seconds>
       template <name> [blank=value] · ask <a request in plain words> · martin <an ability, as in `martin help`>
Saying or typing the phrase runs it. A step that fails is named at the end; the others still run.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

FILE = Path.home() / "Martin/routines.json"
MOST = 20
# What would loosen a limit, download or install stays a request of its own, with its own question.
BARRED = {"limits", "panic", "private", "parts", "tool", "vault", "apps", "repair", "shell", "backup", "undo", "routine", "habits", "teach"}
STEPS = ("open", "close", "windows", "mode", "sound", "volume", "mute", "unmute", "brightness", "play", "pause", "next", "say", "wait", "template", "ask", "martin")


def load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def check(step: str) -> str:
    """The step as it is kept; ValueError with what is wrong."""
    step = " ".join(step.split())
    verb, _, rest = step.partition(" ")
    verb = verb.lower()
    if verb not in STEPS:
        raise ValueError(f"I don't know the step \"{step}\". There is: {', '.join(STEPS)}.")
    if verb in ("volume", "brightness") and not (rest.rstrip("%").isdigit() and int(rest.rstrip("%")) <= 100):
        raise ValueError(f"{verb} needs a number from 0 to 100.")
    if verb == "wait" and not (rest.isdigit() and int(rest) <= 120):
        raise ValueError("wait needs seconds, up to 120.")
    if verb not in ("mute", "unmute", "play", "pause", "next") and not rest:
        raise ValueError(f"{verb} what?")
    if verb == "martin" and rest.split()[0] in BARRED:
        raise ValueError(f"\"{rest.split()[0]}\" can't be part of a routine; it needs you each time.")
    return f"{verb} {rest}".strip()


def save(phrase: str, steps: list[str]) -> str:
    phrase = norm(phrase)
    if len(phrase) < 3 or not steps:
        raise ValueError("A routine needs a phrase and at least one step.")
    if len(steps) > MOST:
        raise ValueError(f"At most {MOST} steps.")
    d = load()
    d[phrase] = {"steps": [check(s) for s in steps], "used": d.get(phrase, {}).get("used", 0)}
    _save(d)
    return f"Saved. Say \"{phrase}\" to run {len(steps)} step{'s' if len(steps) != 1 else ''}."


def _allowed(name: str):
    from martin import guardrails
    lvl, what = guardrails.level("app", name)
    if lvl in ("never", "ask"):
        raise ValueError(f"your limits for {what or name} say no")


def step(m, s: str):
    """Do one step. ValueError or OSError with the reason when it didn't work."""
    from martin import host
    verb, _, rest = check(s).partition(" ")
    if verb == "open":
        if re.match(r"https?://", rest) or Path(rest).expanduser().exists():
            host.open_target(str(Path(rest).expanduser()) if not rest.startswith("http") else rest)
        else:
            _allowed(rest)
            host.launch(rest.split())
    elif verb == "close":
        from martin import windowing
        _allowed(rest)
        if not windowing.close_app(rest):
            raise ValueError("it isn't open")
    elif verb == "windows":
        from martin import windowing
        windowing.restore(rest)
    elif verb == "mode":
        from martin import modes
        modes.set_mode(m, rest)
    elif verb == "sound":
        from martin import devices
        devices.use_sound(rest)
    elif verb in ("volume", "brightness", "mute", "unmute", "play", "pause", "next"):
        from martin.host import desktop as D
        n = int(rest.rstrip("%")) if rest else 0
        ok = {"volume": lambda: D.set_volume(n), "brightness": lambda: D.set_brightness(n), "mute": lambda: D.set_mute(True), "unmute": lambda: D.set_mute(False)}.get(verb, lambda: D.media(verb))()
        if not ok:
            raise ValueError("nothing here can do that")
    elif verb == "say":
        m.say_line(rest)
    elif verb == "wait":
        time.sleep(int(rest))
    elif verb == "template":
        from martin import templates
        words = shlex.split(rest)
        templates.run(m, " ".join(w for w in words if "=" not in w), dict(w.split("=", 1) for w in words if "=" in w))
    elif verb == "ask":
        threading.Thread(target=m.handle_text, args=(rest,), kwargs=dict(speak=True, source="routine"), daemon=True).start()
    elif verb == "martin":
        r = subprocess.run([sys.executable, "-m", "martin.cli", *shlex.split(rest)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, creationflags=host.NO_WINDOW)
        if r.returncode:
            raise ValueError((r.stderr or r.stdout).strip().splitlines()[-1][:140] if (r.stderr or r.stdout).strip() else "it didn't work")


def run(m, phrase: str) -> str:
    from martin import guardrails
    if guardrails.panicked():
        raise ValueError(guardrails.PANICKED)
    d = load()
    if phrase not in d:
        raise ValueError("I have no routine like that.")
    steps = d[phrase]["steps"]
    d[phrase]["used"] = time.time()
    _save(d)

    def go():
        bad = []
        for s in steps:
            if guardrails.panicked():
                return
            try:
                step(m, s)
            except Exception as e:
                bad.append(f"{s}: {e}")
        m.log({"event": "routine", "phrase": phrase, "steps": len(steps), "failed": len(bad)})
        if bad:
            m.heartbeat.alert(f"routine:{phrase}", f"{phrase.capitalize()}: {len(bad)} of {len(steps)} steps didn't work", "; ".join(bad)[:300], island=True)
    threading.Thread(target=go, daemon=True, name="routine").start()
    return "On it."


def intent(m, text):
    t = re.sub(r"^(hey |ok |okay )?(martin )?(please |start |run |do )?(my |the )?|( routine)?( please)?( now)?$", "", norm(text))
    d = load()
    hit = t if t in d else norm(text) if norm(text) in d else None
    return run(m, hit) if hit else None


def find(phrase: str) -> str:
    d, p = load(), norm(phrase)
    hits = [k for k in d if k == p] or [k for k in d if p and p in k]
    if len(hits) != 1:
        raise ValueError("I have no routine like that." if not hits else "More than one routine matches: " + ", ".join(hits) + ".")
    return hits[0]


def page(m):
    rows = [{"id": k, "glyph": "play", "title": k.capitalize(), "text": " · ".join(r["steps"]), "at": r.get("used", 0),
             "actions": [{"id": "run", "label": "Run"}, {"id": "rm", "label": "Remove", "sure": True}]} for k, r in sorted(load().items(), key=lambda kv: -kv[1].get("used", 0))]
    return {"title": "Routines", "glyph": "play", "text": f"{len(rows)} phrases" if len(rows) != 1 else "1 phrase", "rows": rows,
            "empty": "Say \"when I say work time, open Notion, turn on focus and set the volume to 20\""}


def press(m, row, action):
    if action == "run":
        return run(m, row)
    d = load()
    if d.pop(row, None) is None:
        raise ValueError("This routine is gone.")
    _save(d)
    return f"Removed: {row}."


def call(m, cmd):
    return run(m, find(str(cmd.get("ref", ""))))


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if act == "list":
            print("\n".join(f"{k}: {' · '.join(r['steps'])}" for k, r in load().items()) or "No routines yet.")
        elif act == "save" and len(rest) > 1:
            print(save(rest[0], rest[1:]))
        elif act == "show" and rest:
            print("\n".join(load()[find(" ".join(rest))]["steps"]))
        elif act == "rm" and rest:
            print(press(None, find(" ".join(rest)), "rm"))
        elif act == "run" and rest:
            return abilities.ask_cli("routine", ref=" ".join(rest))
        else:
            print(__doc__.strip())
            return 2
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0
