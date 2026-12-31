"""The Android app's connection code against the real phone server, with a stand-in for MARTIN behind it.

python tests/android_link.py <command that runs :app:testDebugUnitTest>   (MARTIN_LINK is set for it)
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from websockets.sync.server import serve
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace as NS
from martin import abilities, phonework, remote

asked = threading.Event()
phonework.FILE = Path(tempfile.mkdtemp()) / "phonework.json"
m = NS(push=lambda e: None, locked=lambda: False, jobs=NS(jobs={}), heartbeat=NS(alert=lambda *a, **k: None))
stepped = {}


def step():
    """What `martin phone do volume percent=100` does, while the phone is there."""
    stepped.update(phonework.do(m, "volume", {"percent": "100"}, limit=100))


def handler(ws):
    base = {"type": "state", "remoteSafe": True, "remoteLocked": False, "name": "MARTIN"}
    ws.send(json.dumps({**base, "state": "thinking" if asked.is_set() else "idle", "heard": "Hello" if asked.is_set() else "", "reply": ""}))
    if asked.is_set():
        for i in range(4):
            ws.send(json.dumps({**base, "state": "speaking", "level": i / 10, "heard": "Hello", "reply": "Hello to you."}))
        ws.send(json.dumps({**base, "state": "idle", "heard": "Hello", "reply": "Hello to you."}))
        ws.send(json.dumps({"type": "push", "title": "Build done", "body": "", "urgency": "normal"}))
    for raw in ws:
        got = json.loads(raw)
        if got["cmd"] == "ask":
            assert got == {"cmd": "ask", "text": "Hello", "speak": False, "notify": False, "remote": True}, got
            asked.set()
        elif got["cmd"] == "status":
            ws.send(json.dumps({**base, "state": "idle", "heard": "", "reply": ""}))
        elif got["cmd"] == "ability":
            if got["action"] == "hands":
                ws.send(json.dumps(abilities.call(m, got)))
                continue
            threading.Thread(target=step, daemon=True).start()
            ws.send(json.dumps({"type": "ability_result", "items": [{"id": "1", "text": got["text"], "link": True}], "tasks": []}))


with tempfile.TemporaryDirectory() as tmp, serve(handler, "127.0.0.1", 0) as daemon:
    threading.Thread(target=daemon.serve_forever, daemon=True).start()
    remote.DAEMON = "ws://127.0.0.1:" + str(daemon.socket.getsockname()[1])
    server = remote.make_server("127.0.0.1", 0, tmp)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    link = f"https://127.0.0.1:{server.server_port}/#pair={server.store.pair_code()}&fp={remote.fingerprint(tmp)}"
    code = subprocess.run(sys.argv[1:], env={**os.environ, "MARTIN_LINK": link}).returncode
    for _ in range(50):
        if stepped or code: break
        time.sleep(0.1)
    if not code and stepped.get("text") != "The volume is 100 percent.":
        print("the step:", stepped); code = 1
    server.shutdown()
    daemon.shutdown()
print("PASS: android link" if code == 0 else "FAILED")
sys.exit(code)
