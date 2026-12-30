#!/usr/bin/env python3
"""`martin open` and chains of presses don't wait longer than they have to. Nothing on the screen is touched."""
import asyncio, contextlib, io, json, os, sys, time
from pathlib import Path
from unittest.mock import patch
if os.name != "nt":
    print("SKIP Windows only"); sys.exit(0)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import cli, uia as U  # noqa: E402


class Socket:
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass
    async def recv(self): return json.dumps({"type": "done", "error": ""})
    async def send(self, text): pass


def win(w, title, exe="C:/chrome.exe"): return dict(w=w, id=w, title=title, exe=exe, app="x", min=False, pid=1)


def start(cmd, before, after):
    looks = iter([before])
    with patch.object(cli.websockets, "connect", lambda *a, **k: Socket()), patch.object(U, "windows", lambda: next(looks, after)), \
            contextlib.redirect_stdout(io.StringIO()) as out:
        t = time.monotonic()
        assert asyncio.run(cli.start({"cmd": cmd})) == 0
    return out.getvalue().strip(), time.monotonic() - t


said, took = start("open", [win(1, "Mail"), win(2, "Notes")], [win(1, "Telegram"), win(2, "Notes")])
assert said == 'opened: 1 "Telegram"' and took < 1, (said, took)
said, took = start("open", [win(1, "Mail")], [win(1, "Mail"), win(3, "New")])
assert said == 'opened: 3 "New"' and took < 1
term = "C:/WindowsTerminal.exe"                     # its title changes by itself: that isn't what was opened
said, took = start("open", [win(1, "building 1", term)], [win(1, "building 2", term)])
assert said.startswith("started, but no new window"), said

waits = []
def fake_act(w, do, patience=None, inside=True): waits.append(patience or U.PATIENCE); return ["ok"]
with patch.object(U, "act", fake_act), patch.object(U, "find_window", lambda a: win(1, "x")), contextlib.redirect_stdout(io.StringIO()):
    U.main(["do", "min x", "min x", "min x"]); U.main(["min", "x"])
assert waits == [0.8, 0.8, 2.0, 2.0], waits
with patch.object(U, "snapshot", lambda w, look: (1, {})):          # nothing ever changes: patience is what it costs
    U.PATIENCE = 0.8; t = time.monotonic(); U.act({}, lambda: None); assert time.monotonic() - t < 1.3
print("PASS open reports a changed browser page at once, chains wait 0.8 s between presses, the last still 2 s")
