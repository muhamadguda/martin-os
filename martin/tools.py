"""MARTIN's own tools: small programs he writes, tests and keeps, for what he does again and again.

  martin tool make "<name>" "<what it should do>"     he writes it with a test, in the background
  martin tool test <name>                              run its test
  martin tool keep <name>                              make it usable; asks you first, and shows you what it touches
  martin tool run <name> [arguments]                   only a kept one, and only as it was when you said yes
  martin tool list | show <name> | rm <name>

A tool is ~/Martin/tools/<name>/ with tool.py (says what it does in its docstring, prints its answer), test.py and nothing
hidden: change one letter and it has to be kept again. rm moves it to ~/Martin/tools/removed.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path.home() / "Martin/tools"
KEPT = Path.home() / ".config/martin/tools.json"     # beside the limits: he can't change it without asking (gate.py)

MAKE = """Write a small tool for yourself, to use again and again.

Name: {name}
What it should do: {what}

Put it in {folder}:
- tool.py: Python 3.11+, standard library and what is installed in this Python ({python}). Start with a docstring: one line on what it does, then how to call it. \
It takes arguments from the command line, prints a short answer, and exits with 1 and a plain sentence when something is wrong. No network unless the task needs it; \
never deletes or overwrites files it didn't make; no secrets in the code.
- test.py: checks tool.py with small made-up data in a temporary folder, including one wrong input; exits with 0 only when all is well.
Run `martin tool test {name}` until it passes. Then run `martin tool keep {name}`: this asks the user. If they say no, leave it there and say so.
Finish with one sentence on what it does and one example of how to call it."""


def folder(name: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,39}", name):
        raise ValueError("A tool's name is small letters, digits and dashes.")
    return ROOT / name


def digest(name: str) -> str:
    """Every file in it, so nothing can be slipped in beside the program."""
    h = hashlib.sha256()
    d = folder(name)
    for f in sorted(p for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(f.relative_to(d).as_posix().encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def kept() -> dict:
    try:
        return json.loads(KEPT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def about(name: str) -> str:
    try:
        return (ast.get_docstring(ast.parse((folder(name) / "tool.py").read_text(encoding="utf-8"))) or "").strip()
    except (OSError, SyntaxError, ValueError):
        return ""


def touches(name: str) -> list[str]:
    """What the code uses, for the question whether to keep it."""
    src = (folder(name) / "tool.py").read_text(encoding="utf-8")
    names = {n.name.split(".")[0] for x in ast.walk(ast.parse(src)) if isinstance(x, ast.Import) for n in x.names} | {(x.module or "").split(".")[0] for x in ast.walk(ast.parse(src)) if isinstance(x, ast.ImportFrom)}
    out = []
    if names & {"urllib", "requests", "http", "socket", "httpx", "websockets", "smtplib", "ftplib", "curl_cffi"}:
        out.append("the internet")
    if names & {"subprocess", "ctypes", "winreg", "win32api", "pty"} or re.search(r"\bos\.(system|startfile|popen|exec\w*|spawn\w*)", src):
        out.append("other programs or Windows itself")
    if re.search(r"\b(unlink|rmtree|remove|rmdir)\(", src):
        out.append("deleting files")
    if re.search(r"write_text|write_bytes|open\([^)]*[\"'][wax]", src):
        out.append("writing files")
    if re.search(r"\b(eval|exec|compile|__import__)\(", src) or "importlib" in names:
        out.append("code it makes up while running")
    return out


def _run(name: str, script: str, args=(), timeout=120):
    from martin import host
    d = folder(name)
    if not (d / script).exists():
        raise ValueError(f"{name} has no {script}.")
    return subprocess.run([sys.executable, "-B", str(d / script), *args], cwd=d if script == "test.py" else None, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=host.NO_WINDOW)


def test(name: str) -> tuple[bool, str]:
    r = _run(name, "test.py")
    return r.returncode == 0, (r.stdout + r.stderr).strip()[-1500:]


def keep(name: str) -> str:
    """Only after the user's yes: `martin tool keep` is a risky command for the gate, which shows question()."""
    ok, out = test(name)
    if not ok:
        raise ValueError(f"Its test fails, so I'm not keeping it:\n{out[-600:]}")
    d = kept()
    d[name] = {"sha": digest(name), "at": time.time(), "count": d.get(name, {}).get("count", 0)}
    KEPT.parent.mkdir(parents=True, exist_ok=True)
    KEPT.write_text(json.dumps(d, indent=1), encoding="utf-8")
    return f"Kept: {name}. {about(name).splitlines()[0] if about(name) else ''}".strip()


def question(name: str) -> str:
    try:
        t = touches(name)
        return f"use a new tool of mine from now on, {name}: {(about(name) or 'no description').splitlines()[0][:120]}" + (f" It uses {', '.join(t)}." if t else " It only computes.")
    except (OSError, ValueError, SyntaxError):
        return f"use a new tool of mine from now on: {name}"


def state(name: str) -> str:
    k = kept().get(name)
    return "not kept yet" if not k else "kept" if k["sha"] == digest(name) else "changed since you said yes"


def names() -> list[str]:
    return sorted(p.name for p in ROOT.iterdir() if (p / "tool.py").exists()) if ROOT.is_dir() else []


def remove(name: str) -> str:
    d = folder(name)
    if not d.is_dir():
        raise ValueError("There is no such tool.")
    (ROOT / "removed").mkdir(parents=True, exist_ok=True)
    shutil.move(str(d), str(ROOT / "removed" / f"{name}-{int(time.time())}"))
    return f"Removed {name}; it is in {ROOT / 'removed'}."


def page(m):
    rows = []
    for n in names():
        s = state(n)
        rows.append({"id": n, "glyph": "code", "title": n, "text": f"{s.capitalize()} · {(about(n) or 'no description').splitlines()[0]}", "at": kept().get(n, {}).get("at", 0),
                     "actions": ([{"id": "keep", "label": "Keep", "sure": True}] if s != "kept" else []) + [{"id": "show", "label": "Code"}, {"id": "rm", "label": "Remove", "sure": True}]})
    return {"title": "His own tools", "glyph": "code", "text": f"{len(rows)} written" if rows else "", "rows": rows, "empty": "Small programs he writes and tests himself show up here"}


def press(m, row, action):
    if action == "show":
        from martin import artifacts as A
        code = (folder(row) / "tool.py").read_text(encoding="utf-8")
        t = touches(row)
        m.show_artifact(A.prepare({"title": row, "subtitle": state(row), "blocks": [{"type": "text", "text": about(row) + (f"\n\nIt uses {', '.join(t)}." if t else "")}, {"type": "code", "lang": "python", "code": code[:20000]}]}))
        return ""
    return {"keep": keep, "rm": remove}[action](row)      # a press in mission control is the user's own yes


def call(m, cmd):
    name, what = str(cmd.get("tool", "")), str(cmd.get("text", "")).strip()
    d = folder(name)
    if (d / "tool.py").exists():
        raise ValueError("There is a tool of that name already; look at it with `martin tool show`.")
    if not what:
        raise ValueError("What should it do?")
    d.mkdir(parents=True, exist_ok=True)
    j = m.jobs.start(f"Tool: {name}", MAKE.format(name=name, what=what, folder=d, python=sys.executable))
    return f"Writing it: {j['title']}."


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if act == "list":
            print("\n".join(f"{n} ({state(n)}): {(about(n) or '-').splitlines()[0]}" for n in names()) or "No tools yet.")
        elif act == "make" and len(rest) > 1:
            return abilities.ask_cli("tool", tool=rest[0], text=" ".join(rest[1:]))
        elif act == "show" and rest:
            print(f"{about(rest[0])}\n\n[{state(rest[0])}]")
        elif act == "test" and rest:
            ok, out = test(rest[0])
            print(out or ("passed" if ok else "failed"))
            return 0 if ok else 1
        elif act == "keep" and rest:
            print(keep(rest[0]))
        elif act == "rm" and rest:
            print(remove(rest[0]))
        elif act == "run" and rest:
            s = state(rest[0]) if folder(rest[0]).is_dir() else "not there"
            if s != "kept":
                print(f"{rest[0]} is {s}. Test it, then `martin tool keep {rest[0]}`.", file=sys.stderr)
                return 1
            r = _run(rest[0], "tool.py", rest[1:], timeout=900)
            sys.stdout.write(r.stdout)
            sys.stderr.write(r.stderr)
            return r.returncode
        else:
            print(__doc__.strip())
            return 2
    except (ValueError, OSError, SyntaxError, subprocess.TimeoutExpired) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
