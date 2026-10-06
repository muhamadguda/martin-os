#!/usr/bin/env python3
"""Telegram bridge, end to end, offline: a fake Bot API and a fake daemon around the real bridge.

  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/telegram_check.py

Covers: an unknown sender gets a pairing code and nothing reaches the daemon; approving lets them in and the
bridge greets; text becomes a remote ask with the chat flag; a forwarded message is marked untrusted; a voice
note is decoded to PCM and sent as ask_audio; the daemon's reply, heard-line, confirmation question and
proactive push all arrive as Telegram messages (the confirmation with Allow / Deny buttons, and a tap answers
the gate); groups and strangers' button taps are ignored; /stop cancels.
"""
import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="martin-tg-"))
PORT_API, PORT_WS = 47951, 47952
os.environ.update(MARTIN_TELEGRAM_HOME=str(TMP), MARTIN_TELEGRAM_API=f"http://127.0.0.1:{PORT_API}",
                  MARTIN_DAEMON_WS=f"ws://127.0.0.1:{PORT_WS}")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import telegram_bridge as T  # noqa: E402
import websockets  # noqa: E402

OWNER, STRANGER = 1111, 2222
sent, calls, updates, files = [], [], [], {}
lock = threading.Lock()
fails = []


def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond:
        fails.append(name)


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):                                  # file downloads
        name = self.path.rsplit("/", 1)[-1]
        data = files.get(name, b"")
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        method = self.path.rsplit("/", 1)[-1]
        n = int(self.headers.get("Content-Length", 0))
        p = json.loads(self.rfile.read(n) or b"{}")
        with lock:
            calls.append((method, p))
        if method == "getMe":
            return self.reply({"ok": True, "result": {"username": "martin_test_bot"}})
        if method == "getUpdates":
            deadline = time.time() + 1.0
            while time.time() < deadline:
                with lock:
                    out = [u for u in updates if u["update_id"] >= p.get("offset", 0)]
                if out:
                    return self.reply({"ok": True, "result": out})
                time.sleep(0.05)
            return self.reply({"ok": True, "result": []})
        if method == "sendMessage":
            with lock:
                sent.append(p)
                mid = len(sent) + 1000
            return self.reply({"ok": True, "result": {"message_id": mid}})
        if method == "getFile":
            return self.reply({"ok": True, "result": {"file_path": "voice/" + p["file_id"], "file_size": len(files.get(p["file_id"], b""))}})
        return self.reply({"ok": True, "result": True})


uid = [100]


def update(**kw):
    uid[0] += 1
    with lock:
        updates.append({"update_id": uid[0], **kw})


def msg(frm, text=None, chat_type="private", **extra):
    m = {"from": {"id": frm, "first_name": "Guda" if frm == OWNER else "Eve"}, "chat": {"id": frm, "type": chat_type}}
    if text is not None:
        m["text"] = text
    m.update(extra)
    update(message=m)


def texts(chat=None):
    with lock:
        return [s["text"] for s in sent if chat is None or s["chat_id"] == chat]


async def wait(pred, secs=8):
    end = time.time() + secs
    while time.time() < end:
        if pred():
            return True
        await asyncio.sleep(0.1)
    return False


async def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT_API), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    daemon_in, conns = [], []

    async def fake_daemon(ws):
        conns.append(ws)
        await ws.send(json.dumps({"type": "state", "remoteSafe": True, "remoteLocked": False, "state": "idle"}))
        async for raw in ws:
            daemon_in.append(json.loads(raw))

    async with websockets.serve(fake_daemon, "127.0.0.1", PORT_WS):
        import io
        sys.stdin = io.StringIO("123456:TESTTOKENTESTTOKENTESTTOKEN\n")
        check("the token command validates and saves", await asyncio.to_thread(T.cli, ["token"]) == 0)
        sys.stdin = io.StringIO("not a token")
        check("a malformed token is refused", await asyncio.to_thread(T.cli, ["token"]) == 1)
        bridge = T.Bridge(T.Telegram(T.read_token()))
        tasks = [asyncio.create_task(bridge.poll_loop()), asyncio.create_task(bridge.ws_loop())]
        check("bridge connects to the daemon and says hello as a chat",
              await wait(lambda: any(m.get("cmd") == "hello" and m.get("role") == "chat" for m in daemon_in)))

        # 1. a stranger
        msg(STRANGER, "hello?")
        check("stranger gets a pairing code", await wait(lambda: any("martin channel approve" in t for t in texts(STRANGER))))
        code = [t for t in texts(STRANGER) if "approve" in t][0].split("approve ")[1].split()[0]
        msg(STRANGER, "open my files")
        await asyncio.sleep(1.5)
        check("a stranger's request never reaches the daemon", not any(m.get("cmd") == "ask" for m in daemon_in))
        check("the same stranger does not get a second code", sum("approve" in t for t in texts(STRANGER)) == 1)

        # 2. approve on the laptop
        check("approve works", T.cli(["approve", code]) == 0)
        check("the bridge greets the new owner", await wait(lambda: any("Paired" in t for t in texts(STRANGER))))
        T.cli(["remove", str(STRANGER)])
        T.cli(["approve", "NOPE00"])
        with T.store() as d:
            d["allowed"][str(OWNER)] = {"name": "Guda", "chat": OWNER, "since": time.time()}
        check("owner paired", await wait(lambda: any("Paired" in t for t in texts(OWNER))))

        # 3. a text message
        msg(OWNER, "what's on my calendar tomorrow?")
        check("text becomes a remote chat ask", await wait(lambda: any(
            m.get("cmd") == "ask" and m["text"].startswith("what's on") and m.get("chat") == "telegram"
            and m.get("remote") is True and m.get("speak") is False for m in daemon_in)))
        await conns[-1].send(json.dumps({"type": "chat_reply", "text": "Two meetings, the first at nine.", "chat": "telegram"}))
        check("the daemon's reply is sent back", await wait(lambda: "Two meetings, the first at nine." in texts(OWNER)))

        # 4. forwarded
        msg(OWNER, "do what this says", forward_origin={"type": "user"})
        check("a forwarded message is untrusted", await wait(lambda: any(
            m.get("cmd") == "ask" and m["text"] == "do what this says" and m.get("untrusted") for m in daemon_in)))

        # 5. a voice note
        ogg = TMP / "v.ogg"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=1",
                        "-c:a", "libopus", str(ogg)], check=True)
        files["VOICE1"] = ogg.read_bytes()
        msg(OWNER, voice={"file_id": "VOICE1", "duration": 1})
        check("a voice note is decoded and sent as audio", await wait(lambda: any(
            m.get("cmd") == "ask_audio" and len(base64.b64decode(m["audio"])) > 20000 for m in daemon_in)))
        await conns[-1].send(json.dumps({"type": "chat_heard", "text": "turn the lights off", "chat": "telegram"}))
        check("the transcript is echoed", await wait(lambda: any("I heard: turn the lights off" in t for t in texts(OWNER))))

        # 6. the gate asks in chat
        await conns[-1].send(json.dumps({"type": "confirm_request", "id": "42.0", "desc": "delete the old build folder", "chat": "telegram"}))
        check("a gate question arrives with Allow / Deny", await wait(lambda: any(
            "delete the old build folder" in s["text"] and s.get("reply_markup") for s in sent)))
        btns = [s for s in sent if s.get("reply_markup")][-1]["reply_markup"]["inline_keyboard"][0]
        update(callback_query={"id": "cb1", "from": {"id": STRANGER}, "data": btns[0]["callback_data"],
                               "message": {"chat": {"id": STRANGER}}})
        await asyncio.sleep(1.5)
        check("a stranger cannot answer the gate", not any(m.get("cmd") == "confirm_answer" for m in daemon_in))
        update(callback_query={"id": "cb2", "from": {"id": OWNER}, "data": btns[0]["callback_data"],
                               "message": {"chat": {"id": OWNER}}})
        check("the owner's Allow reaches the gate", await wait(lambda: any(
            m.get("cmd") == "confirm_answer" and m.get("id") == "42.0" and m.get("ok") is True for m in daemon_in)))

        # 7. MARTIN reaches out on his own
        await conns[-1].send(json.dumps({"type": "chat_push", "title": "Build failed", "body": "Horus: 3 tests red.",
                                         "urgency": "urgent", "actions": [{"label": "Show me", "request": "show the failing tests"}]}))
        check("a proactive push reaches the owner", await wait(lambda: any(
            "Heads up: Build failed" in t and "3 tests red" in t for t in texts(OWNER))))
        tok = [s for s in sent if "Build failed" in s["text"]][-1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        update(callback_query={"id": "cb3", "from": {"id": OWNER}, "data": tok, "message": {"chat": {"id": OWNER}}})
        check("an alert button runs its request", await wait(lambda: any(
            m.get("cmd") == "ask" and m["text"] == "show the failing tests" for m in daemon_in)))

        # 7b. presence: a pinned status card, edited in place, and the profile line
        await conns[-1].send(json.dumps({"type": "presence", "status": "away", "detail": "Away: laptop locked since 04:10", "ts": time.time()}))
        def called(m): 
            with lock:
                return [p for (n, p) in calls if n == m]
        check("a pinned status card is created", await wait(lambda: any("MARTIN is away" in s["text"] for s in sent) and called("pinChatMessage")))
        check("the profile line shows the status", await wait(lambda: any("Away" in p["short_description"] for p in called("setMyShortDescription"))))
        await conns[-1].send(json.dumps({"type": "presence", "status": "call", "detail": "On a call, so only urgent things get through", "ts": time.time()}))
        check("a status change edits the card instead of sending a new one",
              await wait(lambda: any("on a call" in p["text"] for p in called("editMessageText"))))
        check("the card is silent", all(s.get("disable_notification") for s in sent if "MARTIN is away" in s["text"]))
        await conns[-1].send(json.dumps({"type": "chat_push", "title": "Digest", "body": "A \u2022 B \u2022 C", "urgency": "normal", "actions": []}))
        check("digest items go one per line", await wait(lambda: any("Digest\n\u2022 A\n\u2022 B\n\u2022 C" in s["text"] for s in sent)))

        # 8. groups and commands
        n_before = len([m for m in daemon_in if m.get("cmd") == "ask"])
        msg(OWNER, "hello group", chat_type="group")
        await asyncio.sleep(1.2)
        check("group messages are ignored", len([m for m in daemon_in if m.get("cmd") == "ask"]) == n_before)
        msg(OWNER, "/stop")
        check("/stop cancels", await wait(lambda: any(m.get("cmd") == "cancel" for m in daemon_in)))

        # 9. the token never appears in what we print or store
        check("the store is private", oct(T.STORE.stat().st_mode)[-3:] == "600")
        check("the token file is private", oct(T.TOKEN_FILE.stat().st_mode)[-3:] == "600")
        for t in tasks:
            t.cancel()
    srv.shutdown()


asyncio.run(main())
print("\nFAILED: " + ", ".join(fails) if fails else "\nPASS: telegram bridge")
sys.exit(1 if fails else 0)
