"""Apps by asking, and a way back for apps and settings.

  martin apps find "<name>" | install <id> | update [<id>|all] | remove <id>      through winget; asks first
  martin apps list                                                                 what is installed, with what can be updated
  martin undo-setting list | last | <number>                                       take back a setting or an install
  martin set-setting "HKCU\\…\\Key" <value name> <value> [--dword] --why "<what it does>"     a Windows setting, with its way back

Before the first install or setting of a day Windows makes a restore point where it can. Undoing an install removes the app;
what the app itself wrote stays. Only settings of this user (HKCU) can be changed this way.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

FILE = Path.home() / ".local/share/martin/changes.json"
_lock = threading.RLock()
_busy = {"what": ""}


def load() -> list[dict]:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(rows):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows[-300:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def note(kind: str, what: str, before, after, why: str = "") -> dict:
    with _lock:
        rows = load()
        r = {"n": max((x["n"] for x in rows), default=0) + 1, "at": time.time(), "kind": kind, "what": what, "before": before, "after": after, "why": why, "undone": 0}
        _save(rows + [r])
    return r


def _mark(n: int):
    with _lock:
        rows = load()
        for r in rows:
            if r["n"] == n:
                r["undone"] = time.time()
        _save(rows)


def restore_point(why: str) -> bool:
    """At most one a day; Windows itself allows no more. False when it can't."""
    today = f"{datetime.now():%Y-%m-%d}"
    if any(r["kind"] == "point" and f"{datetime.fromtimestamp(r['at']):%Y-%m-%d}" == today for r in load()):
        return True
    name = re.sub(r"[^A-Za-z0-9 .-]", "", why)[:40]
    r = subprocess.run(["powershell", "-NoProfile", "-Command", f"Checkpoint-Computer -Description 'MARTIN: before {name}' -RestorePointType MODIFY_SETTINGS -ErrorAction Stop"],
                       capture_output=True, timeout=240, creationflags=0x08000000)
    if r.returncode == 0:
        note("point", why, None, None)
    return r.returncode == 0


# ---- settings ----------------------------------------------------------------------------------------------------------
def _split(path: str):
    import winreg
    m = re.match(r"^(HKCU|HKEY_CURRENT_USER)[:\\/]+(.+)$", path.strip(), re.I)
    if not m:
        raise ValueError("Only settings of this user (HKCU) can be changed this way.")
    key = m[2].replace("/", "\\").strip("\\")
    if re.search(r"currentversion\\run(once)?$|\\policies\\|\\microsoft\\windows defender|\\security\\|\\uninstall", key, re.I):
        raise ValueError("That part of Windows is off limits here.")
    return winreg.HKEY_CURRENT_USER, key


def _value(path, name):
    import winreg
    root, key = _split(path)
    try:
        with winreg.OpenKey(root, key) as k:
            v, t = winreg.QueryValueEx(k, name)
            return {"v": v.hex() if isinstance(v, bytes) else v, "t": t}
    except OSError:
        return None


def _put(path, name, val):
    import winreg
    root, key = _split(path)
    with winreg.CreateKeyEx(root, key, 0, winreg.KEY_SET_VALUE) as k:
        if val is None:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
        else:
            v = bytes.fromhex(val["v"]) if val["t"] == winreg.REG_BINARY else val["v"]
            winreg.SetValueEx(k, name, 0, val["t"], v)


def set_setting(path: str, name: str, value: str, dword: bool = False, why: str = "") -> str:
    import winreg
    before = _value(path, name)
    t = winreg.REG_DWORD if dword else before["t"] if before else winreg.REG_SZ
    if t not in (winreg.REG_DWORD, winreg.REG_SZ, winreg.REG_EXPAND_SZ):
        raise ValueError("That kind of setting can't be changed this way.")
    after = {"v": int(value, 0) if t == winreg.REG_DWORD else value, "t": t}
    _put(path, name, after)
    r = note("setting", f"{path}|{name}", before, after, why)
    return f"Set. Take it back with: martin undo-setting {r['n']}"


# ---- apps -------------------------------------------------------------------------------------------------------------------
def _winget(*a, timeout=900):
    return subprocess.run(["winget", *a, "--accept-source-agreements", "--disable-interactivity"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=0x08000000)


def table(text: str) -> list[dict]:
    """winget's columns, found by their headings' places."""
    lines = [x.split("\r")[-1] for x in text.splitlines()]
    i = next((n for n, x in enumerate(lines) if re.match(r"^-{20,}$", x.strip())), 0)
    if not i:
        return []
    heads = [(m.group(), m.start()) for m in re.finditer(r"\S+", lines[i - 1])]
    out = []
    for x in lines[i + 1:]:
        if not x.strip() or len(x) < heads[1][1]:
            continue
        row = {h.lower(): x[a:heads[n + 1][1] if n + 1 < len(heads) else None].strip() for n, (h, a) in enumerate(heads)}
        if row.get("id"):
            out.append(row)
    return out


def find(name: str) -> list[dict]:
    return table(_winget("search", name, "--source", "winget", timeout=60).stdout)[:12]


def installed() -> list[dict]:
    return table(_winget("list", timeout=90).stdout)


def _id(x: str) -> str:
    if not re.fullmatch(r"[\w][\w.+-]{1,120}", x):
        raise ValueError("That isn't an app id. Look it up with `martin apps find`.")
    return x


def install(app: str) -> str:
    _id(app)
    if any(a["id"].lower() == app.lower() for a in installed()):
        return f"{app} is installed already."
    restore_point(app)
    r = _winget("install", "--id", app, "-e", "--silent", "--source", "winget", "--accept-package-agreements")
    if r.returncode:
        raise ValueError(f"{app} couldn't be installed: " + ([x for x in r.stdout.splitlines() if x.strip()] or ["no reason given"])[-1].strip())
    note("app", app, None, {"installed": True})
    return f"{app} is installed."


def update(app: str = "all") -> str:
    before = {a["id"]: a.get("version", "") for a in installed()}
    if app != "all":
        _id(app)
    restore_point("updates")
    r = _winget("upgrade", *(["--all"] if app == "all" else ["--id", app, "-e"]), "--silent", "--accept-package-agreements", timeout=3600)
    now = {a["id"]: a.get("version", "") for a in installed()}
    done = [f"{i} {before.get(i)} to {v}" for i, v in now.items() if before.get(i) and before[i] != v]
    for d in done:
        note("update", d, None, None)
    return ("Updated: " + ", ".join(done) + ".") if done else "Everything is up to date." if r.returncode in (0, 0x8A15002B, -1978335189) else "Nothing was updated: " + ([x for x in r.stdout.splitlines() if x.strip()] or ["no reason given"])[-1].strip()


def remove(app: str) -> str:
    _id(app)
    r = _winget("uninstall", "--id", app, "-e", "--silent")
    if r.returncode:
        raise ValueError(f"{app} couldn't be removed: " + ([x for x in r.stdout.splitlines() if x.strip()] or ["no reason given"])[-1].strip())
    note("removed", app, {"installed": True}, None)
    return f"{app} is removed."


# ---- the way back --------------------------------------------------------------------------------------------------------------
def can_undo(r) -> bool:
    return not r["undone"] and r["kind"] in ("setting", "startup", "app", "removed")


def words(r) -> str:
    return {"setting": r.get("why") or r["what"].split("|")[-1], "startup": f"{r['what']} {'starts' if (r['after'] or {}).get('on') else 'no longer starts'} with Windows", "app": f"Installed {r['what']}", "removed": f"Removed {r['what']}",
            "update": f"Updated {r['what']}", "point": f"Restore point before {r['what']}"}.get(r["kind"], r["what"])


def undo(n: int) -> str:
    r = next((r for r in load() if r["n"] == n), None)
    if not r or not can_undo(r):
        raise ValueError("That can't be taken back." if r else "I don't know that change.")
    if r["kind"] == "setting":
        path, name = r["what"].split("|")
        if _value(path, name) != r["after"]:
            raise ValueError("This setting was changed again since. I leave it as it is.")
        _put(path, name, r["before"])
    elif r["kind"] == "startup":
        from martin import care
        care.set_startup(r["what"], r["before"]["on"])
    elif r["kind"] == "app":
        remove(r["what"])
    else:
        install(r["what"])
    _mark(n)
    return f"Taken back: {words(r)}."


# ---- MARTIN ---------------------------------------------------------------------------------------------------------------------
_list = {"at": 0.0, "new": []}


def tick(m):
    if sys.platform == "win32" and time.time() - _list["at"] > 12 * 3600:
        _list["at"] = time.time()
        _list["new"] = [a for a in table(_winget("upgrade", timeout=120).stdout) if a.get("available")]


def page(m):
    rows = []
    if _busy["what"]:
        rows.append({"id": "busy", "group": "Updates", "glyph": "refresh", "title": _busy["what"], "text": "This can take a while"})
    for a in _list["new"][:30]:
        rows.append({"id": "u:" + a["id"], "group": "Updates", "glyph": "download", "title": a["name"], "text": f"{a.get('version', '')} to {a['available']}", "actions": [{"id": "update", "label": "Update", "sure": True}]})
    for r in reversed(load()[-60:]):
        rows.append({"id": f"c:{r['n']}", "group": "Changes", "glyph": {"setting": "edit", "startup": "play", "app": "app", "removed": "app", "update": "download"}.get(r["kind"], "clock"), "title": words(r), "text": "Taken back" if r["undone"] else "", "at": r["at"],
                     "actions": [{"id": "undo", "label": "Undo", "sure": True}] if can_undo(r) else []})
    return {"title": "Apps and changes", "glyph": "download", "text": f"{len(_list['new'])} updates" if _list["new"] else "", "rows": rows, "ask": "Which app do you want?", "empty": "Apps he installs and settings he changes show up here, each with a way back"}


def press(m, row, action):
    from martin import care
    kind, _, key = row.partition(":")
    if action == "undo":
        r = next(r for r in load() if r["n"] == int(key))
        return undo(int(key)) if r["kind"] in ("setting", "startup") else care._behind(m, f"Taking back: {words(r)}", lambda: undo(int(key)))

    def go():
        said = update(key)
        _list["new"] = [a for a in _list["new"] if a["id"] != key]
        return said
    return care._behind(m, f"Updating {key}", go)


def say(m, text):
    threading.Thread(target=m.handle_text, args=(f"Find this app and install it after I say yes: {text}",), kwargs=dict(speak=True, source="page"), daemon=True).start()
    return "I'm looking for it."


def cli(rest):
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if act == "find" and rest:
            print("\n".join(f"{a['id']}: {a['name']} {a.get('version', '')}" for a in find(" ".join(rest))) or "winget knows no app like that.")
        elif act == "list":
            print("\n".join(f"{a['id']}: {a['name']} {a.get('version', '')}" + (f" (update: {a['available']})" if a.get("available") else "") for a in installed()))
        elif act == "install" and rest:
            print(install(rest[0]))
        elif act == "update":
            print(update(rest[0] if rest else "all"))
        elif act == "remove" and rest:
            print(remove(rest[0]))
        else:
            print(__doc__.strip())
            return 2
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def cli_undo_setting(rest):
    try:
        if not rest or rest[0] == "list":
            print("\n".join(f"{r['n']}. {datetime.fromtimestamp(r['at']):%m-%d %H:%M} {words(r)}" + (" (taken back)" if r["undone"] else "" if can_undo(r) else " (no way back)") for r in load()[-40:]) or "Nothing changed yet.")
        else:
            n = next((r["n"] for r in reversed(load()) if can_undo(r)), 0) if rest[0] == "last" else int(rest[0])
            print(undo(n))
    except (ValueError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def cli_set_setting(rest):
    from martin.notes import _opt
    rest = list(rest)
    why = _opt(rest, "--why")
    dword = "--dword" in rest
    rest = [x for x in rest if x != "--dword"]
    try:
        print(set_setting(rest[0], rest[1], " ".join(rest[2:]), dword, why))
    except (ValueError, OSError, IndexError) as e:
        print(e or "Needs a key, a name and a value.", file=sys.stderr)
        return 1
    return 0
