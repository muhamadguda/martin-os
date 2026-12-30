"""Teaching by showing: you do it once, he writes the steps down and can do it again.

  martin teach start "<name>" | stop | list | show "<name>" | run "<name>" [field=value …]

While you show it, a line at the top says so. He notes what you click (the button's name, not the place on the screen), which
windows you use and what ends up in the fields; password fields are left out, and the keys you press are never recorded. It becomes
a template: what you typed turns into a blank with your words as the example. Running it is a normal job that asks before anything risky.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from martin import store

FILE = Path.home() / ".cache/martin/teach.jsonl"
_on: dict = {}
MOST = 120


# ---- the recorder: a process of its own, so that a frozen app freezes only it --------------------------------------------------
def record(out: Path):
    import ctypes
    from ctypes import wintypes

    from martin import guardrails, uia
    from martin.screen import SECRET_APPS
    u, auto = ctypes.windll.user32, uia.automation()
    f = open(out, "a", encoding="utf-8")
    say = lambda **k: (f.write(json.dumps(k, ensure_ascii=False) + "\n"), f.flush())
    field, was, window = None, False, None

    def leave():
        """What is in the field they just left."""
        nonlocal field
        if field:
            try:
                v = field[0].GetCurrentPropertyValue(30045) or ""
                if v != field[2] and not field[0].CurrentIsPassword:
                    say(do="fill", what=field[1], text=str(v)[:500])
            except Exception:
                pass
        field = None
    end = time.time() + 1800
    while time.time() < end and out.with_suffix(".on").exists():
        time.sleep(0.02)
        down = bool(u.GetAsyncKeyState(1) & 0x8000)
        if not down or was:
            was = down
            continue
        was = True
        p = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(p))
        try:
            w = next((w for w in uia.windows() if w["id"] == u.GetAncestor(u.WindowFromPoint(p), 2)), None)
            if not w or w["hidden"] or w["exe"].lower() == "smooth" or SECRET_APPS.search(f"{w['exe']} {w['app']}") or guardrails.level("app", w["app"])[0] == "never":
                leave()
                continue
            el, walker = auto.ElementFromPoint(uia.UIA.tagPOINT(p.x, p.y)), auto.ControlViewWalker
            for _ in range(5):
                if uia.ROLES.get(el.CurrentControlType) in uia.ACTIVE | {"document"}:
                    break
                el = walker.GetParentElement(el) or el
            role, name = uia.ROLES.get(el.CurrentControlType, "control"), (el.CurrentName or el.CurrentHelpText or "").strip()[:80]
            leave()
            if w["id"] != window:
                window = w["id"]
                say(do="window", what=w["app"], text=w["title"][:120])
            if role in ("field", "document", "combo"):
                if not el.CurrentIsPassword:
                    field = (el, name or "the text field", el.GetCurrentPropertyValue(30045) or "")
                else:
                    say(do="password", what=name)
            else:
                say(do="click", what=name, role=role)
        except Exception as e:                       # this spot has no name; the step after it usually does
            say(do="unknown", what=type(e).__name__)
    leave()


# ---- from what was done to a template ----------------------------------------------------------------------------------------
def steps(rows: list[dict]) -> tuple[str, dict]:
    """(the instructions with {blanks}, what the user typed for each)"""
    out, values = [], {}
    for r in rows[:MOST]:
        if r["do"] == "window":
            out.append(f"In {r['what']} (window “{r['text']}”):")
        elif r["do"] == "click" and r["what"]:
            line = f"press the {r['role']} “{r['what']}”"
            if not out or out[-1] != line:
                out.append(line)
        elif r["do"] == "fill" and r["text"].strip():
            key = re.sub(r"[^\w ]+", " ", r["what"]).strip().lower()[:24].strip() or "text"
            n, base = 2, key
            while key in values and values[key] != r["text"]:
                key, n = f"{base} {n}", n + 1
            values[key] = r["text"]
            out.append(f"fill “{r['what']}” with {{{key}}}")
        elif r["do"] == "password":
            out.append(f"the user fills in the password field “{r['what']}” themselves: wait for them")
    n, lines = 0, []
    for x in out:
        if x.startswith("In "):
            lines.append(x)
        else:
            n += 1
            lines.append(f"  {n}. {x}")
    return "\n".join(lines), values


def start(m, name: str) -> str:
    name = " ".join(name.split())[:60]
    if not name:
        raise ValueError("What will you show me? Give it a name.")
    if _on:
        raise ValueError(f"I'm watching “{_on['name']}” already.")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text("", encoding="utf-8")
    FILE.with_suffix(".on").write_text(name, encoding="utf-8")
    _on.update(name=name, p=subprocess.Popen([sys.executable, "-X", "utf8", "-m", "martin.teach", str(FILE)], creationflags=0x08000000))
    m.notice("info", f"Show me: {name}", "Do it once, slowly. Then say “that's how”.", ttl=30)
    return "Show me. Say “that's how” when you're done."


def stop(m) -> str:
    from martin import templates
    if not _on:
        raise ValueError("You aren't showing me anything right now.")
    FILE.with_suffix(".on").unlink(missing_ok=True)
    try:
        _on["p"].wait(6)
    except subprocess.TimeoutExpired:
        _on["p"].kill()
    name = _on["name"]
    _on.clear()
    rows = [json.loads(x) for x in FILE.read_text(encoding="utf-8").splitlines() if x.strip()]
    FILE.write_text("", encoding="utf-8")
    text, values = steps(rows)
    if not values and text.count("press") == 0:
        raise ValueError("I didn't see any steps. Click things by their names, and I'll follow.")
    missed = sum(r["do"] == "unknown" for r in rows)
    templates.save(name, "Do what the user showed you, in this order. Work in programs with martin-ui, on your own desktop (`martin hidden`) when nothing there needs the user's screen. If something looks different from what is written here, find the thing that does the same; if you are not sure, ask. "
                   f"Stop before anything is sent, bought or deleted and ask.\n{text}" + ("\nWhat they typed when they showed it: " + "; ".join(f"{k} = {v}" for k, v in values.items()) if values else ""))
    return f"I know how to do “{name}” now: {text.count(chr(10) + '  ')} steps" + (f", with {', '.join(values)} to fill in" if values else "") + "." + (f" {missed} clicks had no name; check the steps." if missed else "")


def intent(m, text):
    t = text.strip().rstrip(".!?")
    if x := re.fullmatch(r"(?:martin\W+)?(?:let me|i'll|i will) (?:show|teach) you how (?:to|i) (.{3,60})", t, re.I):
        return start(m, x[1])
    if _on and re.fullmatch(r"(?:martin\W+)?(?:that's how|that is how|that's it|i'm done|done)(?: (?:it works|you do it|i do it))?", t, re.I):
        try:
            return stop(m)
        except ValueError as e:
            return str(e)
    return None


def _mine() -> dict:
    from martin import templates
    return {k: v for k, v in templates.load().items() if v["text"].startswith("Do what the user showed you")}


def page(m):
    rows = [{"id": "stop", "group": "Now", "glyph": "eye", "title": f"Watching “{_on['name']}”", "text": "", "actions": [{"id": "stop", "label": "That's how"}]}] if _on else []
    rows += [{"id": k, "group": "He knows how to", "glyph": "play", "title": k, "text": f"{v['text'].count(chr(10) + '  ')} steps", "actions": [{"id": "run", "label": "Do it"}, {"id": "rm", "label": "Forget", "sure": True}]} for k, v in _mine().items()]
    return {"title": "Shown to him", "glyph": "eye", "text": "Watching" if _on else "", "rows": rows, "ask": "What will you show me?", "empty": "Show him something once, and he can do it again"}


def press(m, row, action):
    if action == "stop":
        return stop(m)
    from martin import templates
    return templates.press(m, row, action)


def say(m, text):
    return start(m, text)


def call(m, cmd):
    return {"text": start(m, str(cmd.get("text", ""))) if cmd.get("action") == "start" else stop(m)}


@store.run
def cli(rest):
    from martin import abilities, templates
    act = rest[0] if rest else "list"
    if act in ("start", "stop"):
        return abilities.ask_cli("teach", action=act, text=" ".join(rest[1:]))
    if act == "list":
        return print("\n".join(_mine()) or "You haven't shown me anything yet.")
    if act in ("show", "run"):
        return templates.cli(rest)
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    record(Path(sys.argv[1]))
