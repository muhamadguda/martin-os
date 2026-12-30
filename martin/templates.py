"""Templates: a job you want again, with blanks to fill in.

  martin template save "<name>" "<instructions with {blanks}>"      e.g. "Write an invoice for {client} over {amount}"
  martin template from "<finished job>" "<name>"                     keep a job that went well
  martin template run "<name>" [client=Lena] [amount=300]            start it; it says which blanks are missing
  martin template list | show "<name>" | rm "<name>"
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

FILE = Path.home() / "Martin/templates.json"
BLANK = re.compile(r"\{([\w][\w -]{0,30})\}")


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


def blanks(text: str) -> list[str]:
    return list(dict.fromkeys(b.strip().lower() for b in BLANK.findall(text)))


def find(name: str) -> str:
    d, n = load(), name.strip().lower()
    hits = [k for k in d if k.lower() == n] or [k for k in d if n and all(w in k.lower() for w in n.split())]
    if len(hits) != 1:
        raise ValueError("No template like that." if not hits else "More than one template matches: " + ", ".join(hits) + ".")
    return hits[0]


def save(name: str, text: str) -> str:
    name, text = " ".join(name.split())[:60], text.strip()
    if not name or not text:
        raise ValueError("A template needs a name and instructions.")
    d = load()
    d[name] = {"text": text, "used": d.get(name, {}).get("used", 0), "count": d.get(name, {}).get("count", 0)}
    _save(d)
    b = blanks(text)
    return f"Saved the template {name}." + (f" Blanks: {', '.join(b)}." if b else "")


def fill(name: str, values: dict) -> str:
    text = load()[name]["text"]
    values = {k.strip().lower(): str(v).strip() for k, v in values.items()}
    missing = [b for b in blanks(text) if not values.get(b)]
    if missing:
        raise ValueError(f"{name} still needs: {', '.join(missing)}.")
    return BLANK.sub(lambda m: values.get(m[1].strip().lower(), m[0]), text)


def run(m, name: str, values: dict) -> str:
    name = find(name)
    text = fill(name, values)
    d = load()
    d[name].update(used=time.time(), count=d[name].get("count", 0) + 1)
    _save(d)
    shown = ", ".join(str(v) for v in values.values())
    j = m.jobs.start(name + (f": {shown}" if shown else ""), text)
    return f"Started: {j['title']}."


def from_job(m, ref: str, name: str) -> str:
    j = m.jobs.find(ref)
    if not j:
        raise ValueError("I don't know that job.")
    return save(name or j.title, j.instructions)


def page(m):
    rows = []
    for name, t in sorted(load().items(), key=lambda kv: -kv[1].get("used", 0)):
        b = blanks(t["text"])
        rows.append({"id": name, "glyph": "list", "title": name, "text": ("Needs " + ", ".join(b) + " · " if b else "") + " ".join(t["text"].split())[:120], "at": t.get("used", 0),
                     "actions": ([] if b else [{"id": "run", "label": "Run"}]) + [{"id": "rm", "label": "Remove", "sure": True}]})
    return {"title": "Templates", "glyph": "list", "text": f"{len(rows)} kept" if rows else "", "rows": rows, "empty": "Say \"keep that as a template\" after a job that went well"}


def press(m, row, action):
    if action == "run":
        return run(m, row, {})
    d = load()
    if d.pop(row, None) is None:
        raise ValueError("This template is gone.")
    _save(d)
    return f"Removed the template {row}."


def call(m, cmd):
    if cmd.get("action") == "from":
        return from_job(m, str(cmd.get("ref", "")), str(cmd.get("title", "")))
    return run(m, str(cmd.get("ref", "")), dict(cmd.get("values") or {}))


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if act == "list":
            print("\n".join(f"{k}: {' '.join(t['text'].split())[:110]}" for k, t in load().items()) or "No templates yet.")
        elif act == "save" and len(rest) > 1:
            print(save(rest[0], " ".join(rest[1:])))
        elif act == "show" and rest:
            print(load()[find(" ".join(rest))]["text"])
        elif act == "rm" and rest:
            print(press(None, find(" ".join(rest)), "rm"))
        elif act == "from" and rest:
            return abilities.ask_cli("template", action="from", ref=rest[0], title=" ".join(rest[1:]))
        elif act == "run" and rest:
            values = dict(x.split("=", 1) for x in rest if "=" in x)
            return abilities.ask_cli("template", action="run", ref=" ".join(x for x in rest if "=" not in x), values=values)
        else:
            print(__doc__.strip())
            return 2
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0
