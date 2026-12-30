"""Projects on the desktop: each with its folder, its windows, its notes and its own sound of work.

  martin project add "<name>" [--folder <path>] [--mode focus] [--routine "<phrase>"]
  martin project switch "<name>" | leave          puts the current project's windows away and brings the other one's back
  martin project list | open "<name>" | rm "<name>"

Switching remembers what was open, so every project comes back as you left it. A project's folder gets a shortcut on the
desktop. Removing a project removes only that shortcut and this memory, never the folder.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

FILE = Path.home() / "Martin/projects.json"


def load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"now": "", "all": {}}


def _save(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def desktop_dir() -> Path:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
    except OSError:
        return Path.home() / "Desktop"


def _link(name: str, folder: str):
    from martin import host
    import win32com.client
    host.com()
    f = desktop_dir() / f"{re.sub(r'[<>:/|?*]', ' ', name)}.lnk"
    if not f.exists():
        s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(f))
        s.TargetPath = folder
        s.Description = "A project of MARTIN's"
        s.Save()
    return str(f)


def find(name: str) -> str:
    d, n = load()["all"], name.strip().lower()
    hits = [k for k in d if k.lower() == n] or [k for k in d if n and n in k.lower()]
    if len(hits) != 1:
        raise ValueError("I don't know a project like that." if not hits else "More than one project matches: " + ", ".join(hits) + ".")
    return hits[0]


def add(name: str, folder: str = "", mode: str = "", routine_: str = "") -> str:
    from martin import modes, routine
    name = " ".join(name.split())[:50]
    if not name:
        raise ValueError("What is the project called?")
    p = Path(folder).expanduser().resolve() if folder else Path.home() / "Documents/Projects" / re.sub(r'[<>:"/\\|?*]', " ", name)
    if folder and not p.is_dir():
        raise ValueError("That folder isn't there.")
    if mode and mode not in modes.NAMES:
        raise ValueError("The mode can be focus, calm or presentation.")
    p.mkdir(parents=True, exist_ok=True)
    d = load()
    old = d["all"].get(name, {})
    d["all"][name] = {**old, "folder": str(p), "mode": mode or old.get("mode", ""), "routine": routine.find(routine_) if routine_ else old.get("routine", ""), "windows": old.get("windows", []), "at": time.time(), "link": _link(name, str(p))}
    if not d["now"]:
        d["now"] = name
    _save(d)
    return f"{name} is set up in {p}."


def _keep(d):
    from martin import windowing as W
    if d["now"] in d["all"]:
        d["all"][d["now"]]["windows"] = [w for w in W.picture() if w["show"] != "min"]


def leave(m) -> str:
    from martin import modes, windowing as W
    d = load()
    if not d["now"]:
        raise ValueError("You aren't in a project.")
    _keep(d)
    was, d["now"] = d["now"], ""
    _save(d)
    if modes.current() and modes.current() == d["all"].get(was, {}).get("mode"):
        modes.end(m, quiet=True)
    for w in W.look():
        if w["show"] != "min":
            W.user32.ShowWindowAsync(w["id"], 7)
    return f"{was} is put away."


def switch(m, name: str) -> str:
    from martin import host, modes, routine, windowing as W
    name = find(name)
    d = load()
    if d["now"] == name:
        raise ValueError(f"You are in {name} already.")
    if d["now"]:
        leave(m)
        d = load()
    else:
        for w in W.look():
            if w["show"] != "min":
                W.user32.ShowWindowAsync(w["id"], 7)
    p = d["all"][name]
    d["now"], p["at"] = name, time.time()
    _save(d)
    if p["windows"]:
        said = W.put(p["windows"])
    else:
        host.open_target(p["folder"])
        said = "its folder is open"
    if p.get("mode"):
        modes.set_mode(m, p["mode"])
    if p.get("routine"):
        routine.run(m, p["routine"])
    m.log({"event": "project", "name": name})
    return f"{name}: {said}."


def context() -> str:
    """For the brain: which project is on, and where it is."""
    d = load()
    p = d["all"].get(d["now"])
    return f"current project: {d['now']} in {p['folder']}" if p else ""


def intent(m, text):
    t = re.match(r"^(?:martin,? )?(?:switch to|go to|open|start working on) (?:the )?(?:project )?(.+?)(?: project)?[.!]?$", text.strip(), re.I)
    if not t:
        return None
    hit = next((k for k in load()["all"] if k.lower() == t[1].lower()), None)
    if not hit:
        return None
    try:
        return switch(m, hit)
    except ValueError as e:
        return str(e)


def page(m):
    d = load()
    rows = [{"id": k, "glyph": "folder", "title": k, "text": " · ".join(x for x in ("Here now" if k == d["now"] else "", ", ".join(dict.fromkeys(w["app"] for w in p["windows"])), p["mode"]) if x) or p["folder"], "at": p["at"],
             "actions": [{"id": "leave" if k == d["now"] else "switch", "label": "Put away" if k == d["now"] else "Switch"}, {"id": "open", "label": "Folder"}, {"id": "rm", "label": "Remove", "sure": True}]} for k, p in sorted(d["all"].items(), key=lambda kv: (kv[0] != d["now"], -kv[1]["at"]))]
    return {"title": "Projects", "glyph": "folder", "text": f"In {d['now']}" if d["now"] else f"{len(rows)} projects" if rows else "", "rows": rows, "ask": "Name a new project"}


def press(m, row, action):
    if action == "leave":
        return leave(m)
    if action == "switch":
        return switch(m, row)
    d = load()
    p = d["all"].get(row)
    if not p:
        raise ValueError("This project is gone.")
    if action == "open":
        from martin import host
        host.open_target(p["folder"])
        return ""
    link = Path(p.get("link") or "x")
    if link.suffix == ".lnk" and link.exists():
        link.unlink()
    del d["all"][row]
    d["now"] = "" if d["now"] == row else d["now"]
    _save(d)
    return f"Removed {row} from the list. The folder stays at {p['folder']}."


def say(m, text):
    return add(text)


def call(m, cmd):
    act, name = cmd.get("action"), str(cmd.get("text", ""))
    if act == "add":
        return add(name, str(cmd.get("folder", "")), str(cmd.get("mode", "")), str(cmd.get("routine", "")))
    return leave(m) if act == "leave" else press(m, find(name), act)


def cli(rest):
    from martin import abilities
    from martin.notes import _opt
    rest = list(rest)
    act = rest.pop(0) if rest else "list"
    if act == "list":
        d = load()
        print("\n".join(f"{'*' if k == d['now'] else ' '} {k}: {p['folder']}" for k, p in d["all"].items()) or "No projects yet.")
        return 0
    if act == "add" and rest:
        folder, mode, rout = _opt(rest, "--folder"), _opt(rest, "--mode"), _opt(rest, "--routine")
        return abilities.ask_cli("project", action="add", text=" ".join(rest), folder=str(Path(folder).expanduser().resolve()) if folder else "", mode=mode, routine=rout)
    if act == "leave" or act in ("switch", "open", "rm") and rest:
        return abilities.ask_cli("project", 45, action=act, text=" ".join(rest))
    print(__doc__.strip())
    return 2
