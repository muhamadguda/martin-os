"""Telegram: MARTIN as a 24/7 chat partner. Opt-in, off until you give it a bot token and pair.

  martin channel token          read a BotFather token from stdin (echo "$TOKEN" | martin channel token)
  martin channel start|stop     the martin-telegram.service unit
  martin channel pending        who asked to pair; `martin channel approve CODE` lets them in
  martin channel status|remove ID|test "text"

How it works (the way OpenClaw's gateway does it, but small): a long-polling loop on Telegram's Bot API
(no public URL, no webhook) and one WebSocket to the local daemon, where it says hello as role "chat".
  you -> bot      text, voice notes (transcribed by the same Parakeet), forwarded messages (marked untrusted)
  MARTIN -> you   the answer; Allow / Deny buttons when the confirmation gate needs you; and, on his own,
                  alerts and finished jobs when you are away from the laptop (heartbeat.alert, jobs)

Security:
  * Unknown senders get a pairing code and nothing else. Only `martin channel approve CODE`, typed on the
    laptop, lets a Telegram user id in. Private chats only; groups are ignored.
  * Messages go to the daemon as remote asks: the hard confirmation gate still applies, and a gate question
    goes back to this chat as buttons (no answer in two minutes is a no).
  * The token lives in ~/.config/martin/telegram.token (mode 600) and is never logged.
MARTIN_TELEGRAM_HOME, MARTIN_TELEGRAM_API and MARTIN_DAEMON_WS override the config dir, the API origin and the
daemon address (for tests).
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import fcntl
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("MARTIN_TELEGRAM_HOME", Path.home() / ".config/martin"))
TOKEN_FILE = HOME / "telegram.token"
STORE = HOME / "telegram.json"
API = os.environ.get("MARTIN_TELEGRAM_API", "https://api.telegram.org")
DAEMON = os.environ.get("MARTIN_DAEMON_WS", "ws://127.0.0.1:47800")

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_TTL = 10 * 60
MAX_PENDING = 5
CHUNK = 3900
MAX_VOICE_BYTES = 10 * 1024 * 1024


# ---- the store: shared with the CLI, so every change is under a file lock ----
@contextlib.contextmanager
def store():
    HOME.mkdir(parents=True, exist_ok=True)
    lock = open(HOME / "telegram.lock", "a+")
    fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        try:
            data = json.loads(STORE.read_text())
        except (OSError, ValueError):
            data = {}
        data.setdefault("allowed", {})
        data.setdefault("pending", {})
        data.setdefault("offset", 0)
        yield data
        tmp = STORE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        os.chmod(tmp, 0o600)
        tmp.replace(STORE)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


def read_token() -> str:
    try:
        return TOKEN_FILE.read_text().strip()
    except OSError:
        return ""


def redact(text: str, token: str) -> str:
    return text.replace(token, "<token>") if token else text


class Telegram:
    """The few Bot API calls we need, over plain HTTPS."""

    def __init__(self, token: str):
        self.token = token

    def call(self, method: str, params: dict | None = None, timeout: float = 35):
        req = urllib.request.Request(f"{API}/bot{self.token}/{method}", data=json.dumps(params or {}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read())
            except ValueError:
                raise RuntimeError(f"telegram {method}: HTTP {e.code}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise RuntimeError(redact(f"telegram {method}: {e}", self.token)) from None
        if not out.get("ok"):
            raise RuntimeError(f"telegram {method}: {out.get('description', 'error')}")
        return out["result"]

    def download(self, file_id: str) -> bytes:
        info = self.call("getFile", {"file_id": file_id})
        if int(info.get("file_size", 0)) > MAX_VOICE_BYTES:
            raise RuntimeError("file too large")
        with urllib.request.urlopen(f"{API}/file/bot{self.token}/{info['file_path']}", timeout=30) as r:
            return r.read(MAX_VOICE_BYTES + 1)[:MAX_VOICE_BYTES]


def decode_voice(data: bytes) -> bytes:
    """Telegram voice notes (Ogg/Opus) -> 16 kHz mono PCM16, which is what Parakeet takes."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is missing")
    out = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", "pipe:0", "-t", "300", "-f", "s16le",
                          "-ac", "1", "-ar", "16000", "pipe:1"], input=data, capture_output=True, timeout=40)
    if out.returncode or not out.stdout:
        raise RuntimeError("couldn't decode that audio")
    return out.stdout


def chunks(text: str, n: int = CHUNK):
    text = text.strip() or "(nothing to say)"
    while text:
        if len(text) <= n:
            yield text
            return
        cut = max(text.rfind("\n", 0, n), text.rfind(". ", 0, n) + 1, n // 2)
        yield text[:cut].strip()
        text = text[cut:].strip()


def new_code(data: dict) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if code not in data["pending"]:
            return code


STATUS = {"online": ("\U0001F7E2", "Online"), "working": ("\u2699\ufe0f", "Working"), "call": ("\U0001F4DE", "On a call"),
          "busy": ("\U0001F534", "Busy"), "away": ("\U0001F319", "Away"), "offline": ("\u26AB", "Offline")}
PROFILE_EVERY = 45          # seconds between profile-line updates (Telegram rate limits these)
CARD_REFRESH = 20 * 60      # the pinned card re-stamps itself at least this often, so you can see I'm alive


HELP = ("I'm MARTIN. Talk to me like you would at the laptop: text or voice notes.\n"
        "/status  what I'm doing\n/stop  stop what I'm doing\n/quiet [minutes]  no pings unless urgent\n"
        "/engaged  back to normal\n/help  this")


class Bridge:
    def __init__(self, tg: Telegram):
        self.tg = tg
        self.ws = None
        self.asker = None                      # chat id of the last message that asked something
        self.typing_until = 0.0
        self.buttons: dict[str, str] = {}      # callback token -> request text (alert action buttons)
        self.greeted: set[str] = set()
        self.daemon_ok = False
        self.presence: dict | None = None
        self.shown = ("", "")                  # (status, detail) last applied
        self.last_profile = 0.0
        self.last_card = 0.0
        self.since = time.time()               # when the current status began
        self.down_since = 0.0
        self.offline_shown = False

    # ---- sending ----
    async def send(self, chat, text: str, buttons=None, silent=False):
        parts = list(chunks(text))
        for i, part in enumerate(parts):
            params = {"chat_id": chat, "text": part}
            if silent:
                params["disable_notification"] = True
            if buttons and i == len(parts) - 1:
                params["reply_markup"] = {"inline_keyboard": [buttons]}
            try:
                await asyncio.to_thread(self.tg.call, "sendMessage", params, 20)
            except RuntimeError as e:
                print("telegram:", e, flush=True)

    def owners(self):
        with store() as d:
            return [v["chat"] for v in d["allowed"].values()]

    async def to_daemon(self, payload: dict) -> bool:
        if self.ws is None:
            return False
        try:
            await self.ws.send(json.dumps(payload))
            return True
        except Exception:
            return False

    # ---- presence: how MARTIN looks from the phone ----
    async def apply_presence(self, p: dict, force: bool = False):
        status, detail = p.get("status", "online"), p.get("detail", "")
        emoji, label = STATUS.get(status, STATUS["online"])
        now = time.time()
        changed = (status, detail) != self.shown
        if changed:
            self.since = p.get("ts") or now
        if not (changed or force or now - self.last_card > CARD_REFRESH):
            return
        self.shown = (status, detail)
        stamp = time.strftime("%H:%M", time.localtime(self.since))
        checked = time.strftime("%H:%M")
        card = f"{emoji} MARTIN is {label.lower()}\n{detail}\nSince {stamp} \u00b7 checked {checked}"
        for chat in self.owners():
            await self.ensure_card(chat, card)
        self.last_card = now
        if (changed or force) and now - self.last_profile > PROFILE_EVERY:
            self.last_profile = now
            line = f"{emoji} {label}: {detail}"[:90] + " \u00b7 MARTIN, your AI partner"
            with contextlib.suppress(RuntimeError):
                await asyncio.to_thread(self.tg.call, "setMyShortDescription", {"short_description": line[:120]}, 15)

    async def ensure_card(self, chat, text: str):
        """One pinned message at the top of the chat that shows the current status, edited in place."""
        with store() as d:
            mid = d.setdefault("cards", {}).get(str(chat))
        if mid:
            try:
                await asyncio.to_thread(self.tg.call, "editMessageText", {"chat_id": chat, "message_id": mid, "text": text}, 15)
                return
            except RuntimeError as e:
                if "not modified" in str(e):
                    return
                print("telegram card:", e, flush=True)          # deleted or too old: make a new one
        try:
            sent = await asyncio.to_thread(self.tg.call, "sendMessage", {"chat_id": chat, "text": text, "disable_notification": True}, 15)
            with contextlib.suppress(RuntimeError):
                await asyncio.to_thread(self.tg.call, "pinChatMessage", {"chat_id": chat, "message_id": sent["message_id"],
                                                                         "disable_notification": True}, 15)
            with store() as d:
                d.setdefault("cards", {})[str(chat)] = sent["message_id"]
        except RuntimeError as e:
            print("telegram card:", e, flush=True)

    # ---- what people say to the bot ----
    async def on_update(self, upd: dict):
        if "callback_query" in upd:
            return await self.on_callback(upd["callback_query"])
        msg = upd.get("message")
        if not msg or msg.get("chat", {}).get("type") != "private":
            return                                      # groups, channels: not for me
        uid, chat = str(msg["from"]["id"]), msg["chat"]["id"]
        name = " ".join(x for x in (msg["from"].get("first_name"), msg["from"].get("last_name")) if x)[:60]
        with store() as d:
            known = uid in d["allowed"]
            if not known:
                now = time.time()
                d["pending"] = {c: p for c, p in d["pending"].items() if now - p["ts"] < CODE_TTL}
                mine = next((c for c, p in d["pending"].items() if p["uid"] == uid), None)
                code = None
                if mine is None and len(d["pending"]) < MAX_PENDING:
                    code = new_code(d)
                    d["pending"][code] = {"uid": uid, "name": name, "chat": chat, "ts": now, "told": now}
                elif mine and now - d["pending"][mine].get("told", 0) > 120:     # a repeat: remind, but never spam
                    code = mine
                    d["pending"][mine]["told"] = now
        if not known:
            if code:
                await self.send(chat, "Hello. I only talk to my owner. To pair, run this on the laptop:\n\n"
                                      f"martin channel approve {code}\n\n(The code is good for 10 minutes.)")
            return
        text = (msg.get("text") or "").strip()
        self.asker = chat
        if text.startswith("/"):
            return await self.on_command(chat, text)
        forwarded = bool(msg.get("forward_origin") or msg.get("forward_from") or msg.get("forward_date"))
        untrusted = "a forwarded Telegram message" if forwarded else None
        voice = msg.get("voice") or msg.get("audio") or msg.get("video_note")
        if voice:
            return await self.on_voice(chat, voice, untrusted)
        if text:
            await self.ask(chat, text, untrusted)
        elif msg.get("photo") or msg.get("document") or msg.get("video"):
            await self.send(chat, "I can't look at pictures or files over chat yet. Tell me about it, or send a voice note.")

    async def ask(self, chat, text: str, untrusted=None):
        if not self.daemon_ok:
            return await self.send(chat, "I can't reach my own brain right now. Is the laptop awake? I'll keep trying.")
        self.typing_until = time.time() + 150
        payload = {"cmd": "ask", "text": text[:8000], "speak": False, "notify": False, "remote": True,
                   "chat": "telegram"}
        if untrusted:
            payload["untrusted"] = untrusted
        if not await self.to_daemon(payload):
            await self.send(chat, "I lost the line to the laptop for a second. Say that again?")

    async def on_voice(self, chat, voice: dict, untrusted):
        if not self.daemon_ok:
            return await self.send(chat, "I can't reach my own brain right now.")
        try:
            pcm = decode_voice(await asyncio.to_thread(self.tg.download, voice["file_id"]))
        except Exception as e:
            print("telegram voice:", redact(str(e), self.tg.token), flush=True)
            return await self.send(chat, "I couldn't make out that voice note. Could you send it again, or type it?")
        self.typing_until = time.time() + 150
        await self.to_daemon({"cmd": "ask_audio", "audio": base64.b64encode(pcm).decode(), "chat": "telegram",
                              "untrusted": untrusted})

    async def on_command(self, chat, text: str):
        cmd, _, arg = text.partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd in ("/start", "/help"):
            return await self.send(chat, HELP)
        if cmd in ("/stop", "/cancel"):
            await self.to_daemon({"cmd": "cancel"})
            return await self.send(chat, "Stopped.")
        if cmd == "/status":
            e, l = STATUS.get((self.presence or {}).get("status", "online"), STATUS["online"])
            return await self.send(chat, f"{e} {l}. {(self.presence or {}).get('detail', '')} {self.status_line}".strip())
        if cmd in ("/quiet", "/engaged"):
            phrase = f"quiet for {arg.strip() or 60} minutes" if cmd == "/quiet" else "engaged"
            return await self.ask(chat, f"Set your listening mode: {phrase}.")
        await self.send(chat, "I don't know that one. /help lists what I understand; anything else, just say it.")

    async def on_callback(self, cb: dict):
        uid = str(cb.get("from", {}).get("id", ""))
        with store() as d:
            allowed = uid in d["allowed"]
        data = cb.get("data", "")
        with contextlib.suppress(RuntimeError):
            await asyncio.to_thread(self.tg.call, "answerCallbackQuery", {"callback_query_id": cb["id"]}, 10)
        if not allowed:
            return
        chat = cb.get("message", {}).get("chat", {}).get("id") or self.asker
        if data.startswith("c:"):                       # c:<confirm id>:y|n
            _, cid, ans = data.split(":", 2)
            await self.to_daemon({"cmd": "confirm_answer", "id": cid, "ok": ans == "y"})
            await self.send(chat, "Going ahead." if ans == "y" else "Okay, I won't.")
        elif data.startswith("a:") and data in self.buttons:
            await self.ask(chat, self.buttons.pop(data))

    status_line = ""

    # ---- what MARTIN says to the bot ----
    async def on_event(self, ev: dict):
        kind = ev.get("type")
        if kind == "presence":
            self.presence, self.offline_shown = ev, False
            await self.apply_presence(ev)
        elif kind == "state":
            self.status_line = (ev.get("reply") or "")[:200] if ev.get("state") != "idle" else ""
        elif kind == "chat_reply" and ev.get("chat") == "telegram":
            self.typing_until = 0
            await self.send(self.asker or (self.owners() or [None])[0], ev.get("text", ""))
        elif kind == "chat_heard" and ev.get("chat") == "telegram":
            heard = ev.get("text", "").strip()
            await self.send(self.asker, f"I heard: {heard}" if heard else "I couldn't make that out. Again?")
            if not heard:
                self.typing_until = 0
        elif kind == "confirm_request" and ev.get("chat") == "telegram":
            btn = [{"text": "Allow", "callback_data": f"c:{ev['id']}:y"},
                   {"text": "Deny", "callback_data": f"c:{ev['id']}:n"}]
            await self.send(self.asker or (self.owners() or [None])[0], f"Before I go on: I'd like to {ev.get('desc', '')}. Allow?", btn)
        elif kind == "chat_push":
            text = (ev.get("body") or "").replace(" \u2022 ", "\n\u2022 ")           # digests: one item per line
            if text.startswith("\u2022 ") is False and "\n\u2022 " in text:
                text = "\u2022 " + text
            body = (ev.get("title", "") + ("\n" + text if text else "")).strip()
            hour = time.localtime().tm_hour
            quiet = ev.get("urgency") != "urgent" and (hour >= 23 or hour < 7)       # night: deliver, but silently
            btn = []
            for a in (ev.get("actions") or [])[:2]:
                token = f"a:{secrets.token_hex(4)}"
                self.buttons[token] = a.get("request", "")
                btn.append({"text": a.get("label", "Do it")[:24], "callback_data": token})
            if len(self.buttons) > 50:
                self.buttons = dict(list(self.buttons.items())[-20:])
            for chat in self.owners():
                await self.send(chat, ("Heads up: " if ev.get("urgency") == "urgent" else "") + body, btn or None, silent=quiet)

    # ---- loops ----
    async def ws_loop(self):
        import websockets
        delay = 2
        while True:
            try:
                async with websockets.connect(DAEMON, open_timeout=5, max_size=2 ** 22) as ws:
                    first = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    self.daemon_ok = bool(first.get("remoteSafe", False))
                    await ws.send(json.dumps({"cmd": "hello", "role": "chat"}))
                    self.ws = ws
                    self.down_since = 0.0
                    delay = 2
                    print("telegram: connected to MARTIN", flush=True)
                    async for raw in ws:
                        try:
                            await self.on_event(json.loads(raw))
                        except Exception as e:
                            print("telegram event:", repr(e), flush=True)
            except Exception as e:
                print("telegram: daemon link:", repr(e)[:120], flush=True)
            self.ws, self.daemon_ok = None, False
            self.down_since = self.down_since or time.time()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)

    async def typing_loop(self):
        while True:
            if self.ws is None and self.down_since and not self.offline_shown and time.time() - self.down_since > 25:
                self.offline_shown = True               # not a restart blip: say so
                await self.apply_presence({"status": "offline", "detail": "Can't reach MARTIN on the laptop right now"}, force=True)
            if time.time() < self.typing_until and self.asker:
                with contextlib.suppress(RuntimeError):
                    await asyncio.to_thread(self.tg.call, "sendChatAction", {"chat_id": self.asker, "action": "typing"}, 8)
            await asyncio.sleep(4)

    async def poll_loop(self):
        delay = 2
        while True:
            try:
                with store() as d:
                    offset = d["offset"]
                    fresh = [v["chat"] for u, v in d["allowed"].items() if not v.get("greeted")]
                    for v in d["allowed"].values():
                        v["greeted"] = True
                for chat in fresh:
                    await self.send(chat, "Paired. I'm here, day and night. Talk to me like you would at the laptop. /help if you need it.")
                updates = await asyncio.to_thread(self.tg.call, "getUpdates", {
                    "offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]}, 40)
                for upd in updates:
                    try:
                        await self.on_update(upd)
                    except Exception as e:
                        print("telegram update:", redact(repr(e), self.tg.token)[:200], flush=True)
                    with store() as d:
                        d["offset"] = max(d["offset"], upd["update_id"] + 1)
                delay = 2
            except Exception as e:
                print("telegram poll:", redact(repr(e), self.tg.token)[:160], flush=True)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 60)


COMMANDS = [("status", "What I'm doing right now"), ("stop", "Stop what I'm doing"),
            ("quiet", "No pings except urgent (optionally: minutes)"), ("engaged", "Back to normal"),
            ("help", "What I can do")]
DESCRIPTION = ("I'm MARTIN: the AI that runs Guda's laptop, now on your phone. Text or voice-note me anything. "
               "I'll ping you when something matters: news digests, finished jobs, things that need a decision.")
SHORT = "MARTIN: your AI partner, on the laptop and in your pocket."


def configure_profile(tg: "Telegram"):
    """The bot's menu and description, set from here so it never drifts from what the bridge understands."""
    for method, params in (("setMyName", {"name": "MARTIN"}),
                           ("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in COMMANDS]}),
                           ("setMyDescription", {"description": DESCRIPTION}),
                           ("setMyShortDescription", {"short_description": SHORT})):
        try:
            tg.call(method, params, 15)
        except RuntimeError as e:
            print("telegram profile:", e, flush=True)


async def serve():
    token = read_token()
    if not token:
        print("telegram: no token. echo \"$TOKEN\" | martin channel token", flush=True)
        return 2
    tg = Telegram(token)
    me = await asyncio.to_thread(tg.call, "getMe")
    print(f"telegram: bot @{me.get('username')} ready", flush=True)
    await asyncio.to_thread(configure_profile, tg)
    b = Bridge(tg)
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    asyncio.get_running_loop().add_signal_handler(signal.SIGINT, stop.set)
    tasks = [asyncio.create_task(c) for c in (b.poll_loop(), b.ws_loop(), b.typing_loop())]
    await stop.wait()
    with contextlib.suppress(Exception):                   # leaving: say so before going quiet
        await asyncio.wait_for(b.apply_presence({"status": "offline", "detail": "MARTIN's Telegram link is restarting or the laptop is shutting down"}, force=True), 8)
    for t in tasks:
        t.cancel()
    return 0


# ---- the CLI (`martin channel ...`) ----
def cli(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    rest = argv[1:]
    if cmd == "token":
        token = sys.stdin.read().strip()
        if not re.fullmatch(r"\d+:[\w-]{20,}", token):
            print("That doesn't look like a BotFather token (digits, a colon, then letters). Not saved."); return 1
        try:
            me = Telegram(token).call("getMe", timeout=15)
        except RuntimeError as e:
            print("Telegram rejected it:", redact(str(e), token)); return 1
        HOME.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(token + "\n")
        os.chmod(TOKEN_FILE, 0o600)
        print(f"Saved. Your bot is @{me.get('username')}. Message it on Telegram, then `martin channel approve CODE` "
              "with the code it sends you. (Start it with: martin channel start)")
        return 0
    if cmd in ("start", "stop", "restart"):
        return subprocess.run(["systemctl", "--user", cmd, "martin-telegram"]).returncode
    if cmd == "pending":
        with store() as d:
            now = time.time()
            rows = [(c, p) for c, p in d["pending"].items() if now - p["ts"] < CODE_TTL]
        for c, p in rows:
            print(f"{c}  {p['name'] or '?'}  (Telegram id {p['uid']}, {int((now - p['ts']) // 60)} min ago)")
        if not rows:
            print("Nobody is waiting to pair.")
        return 0
    if cmd == "approve":
        code = (rest[0] if rest else "").upper().strip()
        with store() as d:
            p = d["pending"].pop(code, None)
            if not p or time.time() - p["ts"] > CODE_TTL:
                print("No such code, or it expired. Ask them to message the bot again."); return 1
            d["allowed"][p["uid"]] = {"name": p["name"], "chat": p["chat"], "since": time.time()}
        print(f"Paired with {p['name'] or p['uid']}.")
        return 0
    if cmd == "remove":
        with store() as d:
            gone = d["allowed"].pop(rest[0] if rest else "", None)
        print("Removed." if gone else "No such Telegram id.")
        return 0 if gone else 1
    if cmd == "profile":
        token = read_token()
        if not token:
            print("No token yet."); return 1
        tg = Telegram(token)
        configure_profile(tg)
        art = Path(__file__).resolve().parent.parent / "identity/telegram/martin-avatar.png"
        if art.exists():
            boundary = secrets.token_hex(12)
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"\r\n\r\n"
                    '{"type":"static","photo":"attach://file"}\r\n'
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"avatar.png\"\r\n"
                    "Content-Type: image/png\r\n\r\n").encode() + art.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
            req = urllib.request.Request(f"{API}/bot{token}/setMyProfilePhoto", data=body,
                                         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
            try:
                urllib.request.urlopen(req, timeout=30).read()
                print("Avatar set.")
            except Exception as e:
                print("Avatar not set:", redact(str(e), token))
        print("Name, commands and description set.")
        return 0
    if cmd == "test":
        text = " ".join(rest) or "Testing, one two."
        token = read_token()
        with store() as d:
            chats = [v["chat"] for v in d["allowed"].values()]
        if not token or not chats:
            print("Not set up: need a token and a paired chat."); return 1
        for chat in chats:
            Telegram(token).call("sendMessage", {"chat_id": chat, "text": text}, 15)
        print("Sent.")
        return 0
    if cmd == "status":
        with store() as d:
            allowed = dict(d["allowed"])
        active = subprocess.run(["systemctl", "--user", "is-active", "martin-telegram"], capture_output=True, text=True).stdout.strip()
        print(f"token: {'saved' if read_token() else 'missing'} | service: {active or 'unknown'} | paired: "
              + (", ".join(f"{v['name'] or k} ({k})" for k, v in allowed.items()) or "nobody"))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve" or len(sys.argv) == 1:
        sys.exit(asyncio.run(serve()) or 0)
    sys.exit(cli(sys.argv[1:]))
