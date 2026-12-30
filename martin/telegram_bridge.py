"""Telegram: MARTIN as a 24/7 chat partner. Opt-in, off until you give it a bot token and pair.

  martin telegram setup         everything in one go: the token goes into a window of its own, then you write to the bot and say yes here
  (martin telegram and martin channel are the same)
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
from martin.host import WINDOWS, fcntl, private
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

def _private(path: Path):
    """On Windows chmod 0o600 would set the read-only attribute; the profile folder already restricts access."""
    if not WINDOWS:
        os.chmod(path, 0o600)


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
        _private(tmp)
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
        self.blocked: dict[str, float] = {}     # method -> time before which Telegram asked us not to call it again

    def call(self, method: str, params: dict | None = None, timeout: float = 35):
        if time.time() < self.blocked.get(method, 0):
            raise RuntimeError(f"telegram {method}: rate limited, holding off")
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
            wait = (out.get("parameters") or {}).get("retry_after")
            if wait:                                    # honour Telegram's 429: never hammer a limited method
                self.blocked[method] = time.time() + float(wait) + 5
            raise RuntimeError(f"telegram {method}: {out.get('description', 'error')}")
        return out["result"]

    def upload(self, method: str, params: dict, field: str, path: str, timeout: float = 60):
        """sendPhoto / sendDocument: multipart with the file."""
        boundary = secrets.token_hex(12)
        parts = []
        for k, v in params.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        name = Path(path).name.replace('"', "")
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\n'
                     "Content-Type: application/octet-stream\r\n\r\n".encode() + Path(path).read_bytes() + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(f"{API}/bot{self.token}/{method}", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read())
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
    from martin import codec
    try:
        return codec.decode(data, 300)
    except (ValueError, subprocess.TimeoutExpired):
        raise RuntimeError("couldn't decode that audio")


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


STATUS = {"online": ("\U0001F7E2", "Online"), "work": ("\U0001F4BC", "On shift"), "working": ("\u2699\ufe0f", "Working"), "call": ("\U0001F4DE", "On a call"),
          "busy": ("\U0001F534", "Busy"), "away": ("\U0001F319", "Away"), "offline": ("\u26AB", "Offline")}
PROFILE_EVERY = 300         # seconds between profile-line updates (Telegram rate limits these)
CARD_REFRESH = 20 * 60      # the pinned card re-stamps itself at least this often, so you can see I'm alive


# The "call": an urgent alert repeats, with a voice note, until you tap Got it. Gaps in seconds between repeats.
ALARM_GAPS = [90, 120, 180, 300]
STREAM_EVERY = 1.1            # seconds between edits of a streaming reply (Telegram allows about one a second)
NTFY_TOPIC = HOME / "ntfy.topic"
NTFY_URL = os.environ.get("MARTIN_NTFY_URL", "https://ntfy.sh")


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
        self.pending: dict[str, tuple] = {}      # confirmation taps: token -> (handler name, args)
        self.alarms: dict[str, dict] = {}        # urgent alerts waiting for a Got it
        self.stream: dict = {}                   # chat -> {"id": message id, "text": shown so far, "t": last edit}
        self.username = ""
        self.last_msg = (None, None)
        self._voices: dict = {}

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

    # ---- streaming replies: the first sentence appears at once, the same message grows as the rest arrives ----
    async def stream_update(self, chat, text: str):
        if not chat or len(text) > CHUNK:
            return                                         # long answers are sent whole at the end
        s, now = self.stream.get(chat), time.time()
        try:
            if not s:
                sent = await asyncio.to_thread(self.tg.call, "sendMessage", {"chat_id": chat, "text": text}, 15)
                self.stream[chat] = {"id": sent["message_id"], "text": text, "t": now}
            elif text != s["text"] and now - s["t"] >= STREAM_EVERY:
                await asyncio.to_thread(self.tg.call, "editMessageText", {"chat_id": chat, "message_id": s["id"], "text": text}, 15)
                s["text"], s["t"] = text, now
        except RuntimeError as e:
            if "not modified" not in str(e):
                print("telegram stream:", e, flush=True)
                self.stream.pop(chat, None)

    async def stream_finish(self, chat, final: str) -> bool:
        """The answer is complete: settle the streamed message on it. False if nothing was streamed (send it normally)."""
        s = self.stream.pop(chat, None)
        if not s:
            return False
        if final.strip() == s["text"].strip():
            return True
        head = next(iter(chunks(final, CHUNK)), final)
        try:
            await asyncio.to_thread(self.tg.call, "editMessageText", {"chat_id": chat, "message_id": s["id"], "text": head}, 15)
        except RuntimeError as e:
            if "not modified" not in str(e):
                return False                               # couldn't edit: let the caller send it fresh
        rest = final[len(head):].strip() if final.startswith(head) else ""
        if rest:
            await self.send(chat, rest)
        return True

    # ---- the call: urgent alerts that don't let go until you answer ----
    def ntfy_topic(self) -> str:
        try:
            return NTFY_TOPIC.read_text().strip()
        except OSError:
            return ""

    async def ntfy(self, title: str, body: str, priority: int = 5):
        """Optional second channel: the free ntfy app, where priority 5 rings like an alarm (set it to override Do Not Disturb)."""
        topic = self.ntfy_topic()
        if not topic:
            return
        req = urllib.request.Request(f"{NTFY_URL}/{topic}", data=(body or title).encode(), method="POST",
                                     headers={"Title": title[:200].encode("ascii", "ignore").decode() or "MARTIN", "Priority": str(priority),
                                              "Tags": "rotating_light"})
        with contextlib.suppress(Exception):
            await asyncio.to_thread(urllib.request.urlopen, req, None, 10)

    async def escalate(self, title: str, body: str = "", actions=None, chats=None):
        aid = secrets.token_hex(3)
        self.alarms[aid] = {"title": title, "body": body, "n": 0, "acked": False, "chats": chats or self.owners(),
                            "next": time.time() + ALARM_GAPS[0], "actions": actions or []}
        await self.alarm_send(aid, first=True)

    async def alarm_send(self, aid: str, first: bool = False):
        a = self.alarms.get(aid)
        if not a:
            return
        head = "\U0001F6A8 " if first else f"\U0001F514 Still waiting ({a['n']}/{len(ALARM_GAPS)}): "
        text = head + a["title"] + (("\n" + a["body"]) if first and a["body"] else "")
        kb = [{"text": "\u2705 Got it", "callback_data": f"al:{aid}:ack"}, {"text": "\U0001F634 10 min", "callback_data": f"al:{aid}:snz"}]
        for act in a["actions"][:2]:
            token = f"a:{secrets.token_hex(4)}"
            self.buttons[token] = act.get("request", "")
            kb.append({"text": act.get("label", "Do it")[:24], "callback_data": token})
        for chat in a["chats"]:
            await self.send(chat, text, kb)
            if first or a["n"] % 2 == 0:                                   # said aloud: the first time and every other repeat
                asyncio.create_task(self.send_voice(chat, f"Heads up. {a['title']}. {a['body']}"[:600], force=True))   # never block the line
        await self.ntfy("MARTIN: " + a["title"], a["body"] or a["title"], 5)

    async def alarm_loop(self):
        while True:
            now = time.time()
            for aid, a in list(self.alarms.items()):
                if a["acked"] or now < a["next"]:
                    continue
                a["n"] += 1
                if a["n"] > len(ALARM_GAPS):
                    self.alarms.pop(aid, None)
                    for chat in a["chats"]:
                        await self.send(chat, f"I'll stop calling. Still unresolved: {a['title']}")
                    continue
                a["next"] = now + ALARM_GAPS[min(a["n"], len(ALARM_GAPS) - 1)]
                await self.alarm_send(aid)
            await asyncio.sleep(2)

    # ---- voice replies (/voice on): my answers as voice notes, in my own Piper voice ----
    async def send_voice(self, chat, text: str, force: bool = False):
        text = re.sub(r"https?://\S+|[*_`#>]+", "", text).strip()
        if not text or (len(text) > 900 and not force):
            return                                   # long answers stay text
        try:
            ogg = await asyncio.to_thread(self.synth_ogg, text)
            if ogg:
                await asyncio.to_thread(self.tg.upload, "sendVoice", {"chat_id": chat}, "voice", ogg)
        except Exception as e:
            print("telegram voice reply:", redact(repr(e), self.tg.token)[:160], flush=True)

    def synth_ogg(self, text: str) -> str | None:
        import tempfile
        import wave
        try:
            from piper_tts import PiperVoice
        except ImportError:             # its name before 1.9
            from piper import PiperVoice
        arabic = bool(re.search(r"[\u0600-\u06FF]", text))
        name = "ar_JO-kareem-medium" if arabic else os.environ.get("MARTIN_TELEGRAM_VOICE", "en_US-ryan-high")
        if name not in self._voices:
            path = Path.home() / ".local/share/martin/voices" / f"{name}.onnx"
            if not path.exists():
                return None
            self._voices[name] = PiperVoice.load(str(path))
        tmp = Path(tempfile.mkdtemp(prefix="martin-voice-"))
        wav, ogg = tmp / "r.wav", tmp / "r.ogg"
        with wave.open(str(wav), "wb") as w:
            self._voices[name].synthesize_wav(text, w)
        from martin import codec
        codec.opus(str(wav), str(ogg))
        return str(ogg)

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
        if not msg:
            return
        if msg.get("chat", {}).get("type") in ("group", "supergroup"):
            return await self.on_group(msg)
        if msg.get("chat", {}).get("type") != "private":
            return                                      # channels: not for me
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
        from martin import wakeup
        forwarded_wake = bool(msg.get("forward_origin") or msg.get("forward_from") or msg.get("forward_date"))
        if not forwarded_wake and wakeup.is_awake(text) and wakeup.acknowledge(store, chat):
            return await self.send(chat, "Wake-up cancelled. You're awake.")
        self.asker = chat
        self.last_msg = (chat, msg.get("message_id"))
        if not text.startswith("/"):
            asyncio.create_task(self.react(chat, msg.get("message_id"), "\U0001F440"))
        if text.startswith("/"):
            return await self.on_command(chat, text)
        forwarded = bool(msg.get("forward_origin") or msg.get("forward_from") or msg.get("forward_date"))
        untrusted = "a forwarded Telegram message" if forwarded else None
        voice = msg.get("voice") or msg.get("audio") or msg.get("video_note")
        if voice:
            return await self.on_voice(chat, voice, untrusted)
        if text:
            await self.ask(chat, text, untrusted)
        elif msg.get("photo") or msg.get("document"):
            await self.on_file(chat, msg, untrusted)
        elif msg.get("video") or msg.get("sticker"):
            await self.send(chat, "I can't watch videos or stickers yet. Photos, files and voice notes work.")

    async def react(self, chat, message_id, emoji: str):
        """A small reaction on your message: seen it, working on it (and a thumbs-up once answered)."""
        if not message_id:
            return
        with contextlib.suppress(RuntimeError):
            await asyncio.to_thread(self.tg.call, "setMessageReaction", {
                "chat_id": chat, "message_id": message_id, "reaction": [{"type": "emoji", "emoji": emoji}]}, 10)

    # ---- group chats: allow-listed by you, answers only you, only when addressed ----
    GROUP_OK_CATS = {"Know", "Write", "Think", "Learn", "Fun", "Build", "Meta"}

    async def on_group(self, msg: dict):
        chat, uid = msg["chat"]["id"], str(msg.get("from", {}).get("id", ""))
        text = (msg.get("text") or msg.get("caption") or "").strip()
        title = msg["chat"].get("title", "a group")
        with store() as d:
            owner = uid in d["allowed"]
            groups = d.setdefault("groups", {})
            known = str(chat) in groups
            first = re.split(r"[\s@]", text, 1)[0].lower() if text.startswith("/") else ""
            if owner and first == "/here":
                if "off" in text.lower().split()[1:2]:
                    groups.pop(str(chat), None)
                else:
                    groups[str(chat)] = {"title": title, "by": uid, "since": time.time()}
        if first == "/here" and owner:
            return await self.send(chat, f"Off for '{title}'." if "off" in text.lower().split()[1:2] else
                                   "I'm here. Mention me or reply to me and I'll answer, but only to you. Others can't give me commands, "
                                   "and I won't share anything private here. (/here off to remove me.)")
        if not (known and owner):
            return                                      # unknown group or a stranger: silence
        me = f"@{self.username}".lower() if self.username else ""
        replied_to_me = bool((msg.get("reply_to_message") or {}).get("from", {}).get("is_bot")
                             and (msg["reply_to_message"]["from"].get("username", "").lower() == self.username.lower()))
        mentioned = bool(me and me in text.lower())
        is_cmd = text.startswith("/")
        if not (mentioned or replied_to_me or is_cmd):
            return
        clean = re.sub(rf"(?i){re.escape(me)}", "", text).strip() if me else text
        self.asker = chat
        if is_cmd:
            from martin import telegram_commands as TC
            cmd = TC.lookup(clean.split()[0].split("@")[0])
            if cmd is None:
                return
            if cmd.cat not in self.GROUP_OK_CATS or (cmd.kind == "local" and cmd.cat != "Fun"):
                return await self.send(chat, "I only do that in our private chat.")
            return await self.on_command(chat, clean)
        quoted = ""
        r = msg.get("reply_to_message") or {}
        if r and not r.get("from", {}).get("is_bot"):
            quoted = f' They are replying to this message from {r.get("from", {}).get("first_name", "someone")}: "{(r.get("text") or "")[:400]}"'
        note = (f"[This is the group chat '{title}': other people read your reply. Answer only the owner's request, share nothing private "
                f"(mail, files, tasks, memory, the machine).{quoted}] ")
        await self.ask(chat, note + clean, "a group chat message")

    async def ask(self, chat, text: str, untrusted=None):
        from martin import wakeup
        if not untrusted and wakeup.is_awake(text) and wakeup.acknowledge(store, chat):
            return await self.send(chat, "Wake-up cancelled. You're awake.")
        if not self.daemon_ok:
            return await self.send(chat, "I can't reach my own brain right now. Is the laptop awake? I'll keep trying.")
        self.typing_until = time.time() + 150
        payload = {"cmd": "ask", "text": text[:8000], "speak": False, "notify": False, "remote": True,
                   "chat": "telegram"}
        if untrusted:
            payload["untrusted"] = untrusted
        if not await self.to_daemon(payload):
            await self.send(chat, "I lost the line to the laptop for a second. Say that again?")

    async def on_file(self, chat, msg: dict, untrusted):
        """A photo or file from the phone: save it on the laptop, then let the brain look at it."""
        from martin import telegram_commands as TC
        item = (msg["photo"][-1] if msg.get("photo") else msg["document"])
        name = item.get("file_name") or f"photo-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
        name = re.sub(r"[^\w.\- ]", "_", name)[:80]
        try:
            data = await asyncio.to_thread(self.tg.download, item["file_id"])
            TC.SHOTS.mkdir(parents=True, exist_ok=True)
            path = TC.SHOTS / f"{time.strftime('%H%M%S')}-{name}"
            path.write_bytes(data)
        except Exception as e:
            print("telegram file:", redact(str(e), self.tg.token), flush=True)
            return await self.send(chat, "I couldn't get that file. (Telegram only lets me take up to 20 MB.)")
        caption = (msg.get("caption") or "").strip()
        await self.ask(chat, f"I sent you a file from my phone, saved at {path}. "
                             + (caption if caption else "Look at it, tell me what it is, and anything I should do about it."),
                       untrusted or "a file sent from the phone")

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
        from martin import telegram_commands as TC
        name, _, arg = text.partition(" ")
        base = name.split("@")[0].lower().lstrip("/")
        if base == "status":
            e, l = STATUS.get((self.presence or {}).get("status", "online"), STATUS["online"])
            return await self.send(chat, f"{e} {l}. {(self.presence or {}).get('detail', '')} {self.status_line}".strip())
        cmd = TC.lookup(base)
        if cmd is None:
            return await self.send(chat, "I don't know that one. /commands lists them all; anything else, just say it.")
        if cmd.args == "req" and not arg.strip():
            return await self.send(chat, f"Usage: {cmd.usage or '/' + cmd.name + ' <...>'}\n{cmd.help}")
        if cmd.kind == "daemon":
            await self.to_daemon({"cmd": cmd.spec})
            return await self.send(chat, "Stopped.")
        if cmd.kind == "ask":
            return await self.ask(chat, TC.render_ask(cmd, arg))
        fn = TC.handler(cmd.spec)
        self.typing_until = time.time() + 60
        try:
            res = await asyncio.to_thread(fn, arg)
        except Exception as e:
            print("telegram command:", cmd.name, redact(repr(e), self.tg.token)[:160], flush=True)
            res = "That command failed. Check the laptop with /sys."
        self.typing_until = 0
        await self.deliver(chat, res)

    async def deliver(self, chat, res):
        """A command's result: text, a photo or file, a Yes / No question, a reminder, or a hand-off to the brain."""
        from martin import telegram_commands as TC
        if res is None:
            return
        if isinstance(res, str):
            return await self.send(chat, res)
        if res.ask:
            return await self.ask(chat, res.ask)
        if res.remind:
            self.add_reminders(res.remind)
        if res.daemon:
            await self.to_daemon(res.daemon)
        if res.setting:
            with store() as d:
                d.setdefault("settings", {}).update(res.setting)
        if res.text:
            await self.send(chat, res.text)
        for field, method, path in (("photo", "sendPhoto", res.photo), ("document", "sendDocument", res.document)):
            if path:
                try:
                    await asyncio.to_thread(self.tg.upload, method, {"chat_id": chat}, field, path)
                except RuntimeError as e:
                    print("telegram upload:", e, flush=True)
                    await self.send(chat, "I couldn't send that file.")
        if res.confirm:
            question, fn, args = res.confirm
            tok = secrets.token_hex(4)
            self.pending[tok] = (fn, args)
            if len(self.pending) > 40:
                self.pending = dict(list(self.pending.items())[-20:])
            await self.send(chat, question, [{"text": "Yes", "callback_data": f"x:{tok}:y"},
                                             {"text": "No", "callback_data": f"x:{tok}:n"}])

    def add_reminders(self, spec: dict):
        steps = spec.get("seq") or [spec]
        with store() as d:
            for st in steps:
                d.setdefault("reminders", []).append({"at": st["at"], "text": st["text"], "id": secrets.token_hex(3),
                                                      "alarm": bool(st.get("alarm") or spec.get("alarm"))})

    async def remind_loop(self):
        while True:
            now = time.time()
            with store() as d:
                rs = d.get("reminders", [])
                due = [r for r in rs if r["at"] <= now]
                d["reminders"] = [r for r in rs if r["at"] > now]
            for r in due:
                late = now - r["at"] > 300
                if r.get("alarm"):
                    await self.escalate(r["text"], "It's the time you asked me to call you." + (" (late: I was offline)" if late else ""))
                    continue
                for chat in self.owners():
                    await self.send(chat, "\u23f0 " + r["text"] + (" (late: I was offline)" if late else ""))
            await asyncio.sleep(10)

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
        if data == "wake:20261006:awake":
            from martin import wakeup
            wakeup.acknowledge(store, chat)
            return await self.send(chat, "Wake-up cancelled. You're awake.")
        if data.startswith("c:"):                       # c:<confirm id>:y|n
            _, cid, ans = data.split(":", 2)
            await self.to_daemon({"cmd": "confirm_answer", "id": cid, "ok": ans == "y"})
            await self.send(chat, "Going ahead." if ans == "y" else "Okay, I won't.")
        elif data.startswith("al:"):                      # al:<id>:ack|snz
            _, aid, what = data.split(":", 2)
            a = self.alarms.get(aid)
            if a and what == "ack":
                a["acked"] = True
                self.alarms.pop(aid, None)
                await self.send(chat, "Okay, got it. I'll leave it with you.")
            elif a and what == "snz":
                a["next"], a["n"] = time.time() + 600, max(0, a["n"] - 1)
                await self.send(chat, "Okay, I'll ask again in 10 minutes.")
            else:
                await self.send(chat, "That one is already handled.")
        elif data[:3] in ("mo:", "ef:"):                  # a model / effort button
            _, brain, value = data.split(":", 2)
            self.asker = chat
            await self.to_daemon({"cmd": "brain_set", "key": "model" if data[:2] == "mo" else "effort", "value": value, "brain": brain})
        elif data.startswith("x:"):                       # x:<token>:y|n  (a command's confirmation)
            _, tok, ans = data.split(":", 2)
            fn, args = self.pending.pop(tok, (None, ""))
            if not fn:
                return await self.send(chat, "That question expired. Ask again.")
            if ans != "y":
                return await self.send(chat, "Okay, cancelled.")
            from martin import telegram_commands as TC
            res = await asyncio.to_thread(TC.handler(fn), args)
            await self.deliver(chat, res)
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
        elif kind == "reply" and ev.get("chat") == "telegram" and ev.get("reply"):
            await self.stream_update(self.asker or (self.owners() or [None])[0], ev["reply"])
        elif kind == "chat_reply" and ev.get("chat") == "telegram":
            self.typing_until = 0
            target = self.asker or (self.owners() or [None])[0]
            if not await self.stream_finish(target, ev.get("text", "")):
                await self.send(target, ev.get("text", ""))
            if self.last_msg[0] == target:
                asyncio.create_task(self.react(target, self.last_msg[1], "\U0001F44D"))
            with store() as d:
                voice_on = d.get("settings", {}).get("voice")
            if voice_on and target:
                asyncio.create_task(self.send_voice(target, ev.get("text", "")))
        elif kind == "brain_options":
            target = self.asker or (self.owners() or [None])[0]
            if ev.get("message"):                                  # the result of a change
                await self.send(target, ev["message"])
            elif ev.get("picker") in ("model", "effort"):
                key = ev["picker"]
                items = ([(m["id"], m["name"]) for m in ev.get("models", [])] if key == "model" else [(e, e) for e in ev.get("efforts", [])])
                cur = ev.get("model") if key == "model" else ev.get("effort")
                tag = "mo" if key == "model" else "ef"
                rows = [{"text": ("\u2713 " if i == cur else "") + name, "callback_data": f"{tag}:{ev.get('brain')}:{i}"[:64]} for i, name in items]
                kb = [rows[i:i + 2] for i in range(0, len(rows), 2)]
                head = f"{ev.get('label')} {'model' if key == 'model' else 'effort'} (now: {cur}). Tap to switch:"
                if target:
                    with contextlib.suppress(RuntimeError):
                        await asyncio.to_thread(self.tg.call, "sendMessage", {"chat_id": target, "text": head,
                                                                              "reply_markup": {"inline_keyboard": kb}}, 20)
        elif kind == "chat_heard" and ev.get("chat") == "telegram":
            heard = ev.get("text", "").strip()
            await self.send(self.asker, f"I heard: {heard}" if heard else "I couldn't make that out. Again?")
            if not heard:
                self.typing_until = 0
        elif kind == "confirm_request" and ev.get("chat") == "telegram":
            btn = [{"text": "Allow", "callback_data": f"c:{ev['id']}:y"},
                   {"text": "Deny", "callback_data": f"c:{ev['id']}:n"}]
            await self.send(self.asker or (self.owners() or [None])[0], f"Before I go on: I'd like to {ev.get('desc', '')}. Allow?", btn)
        elif kind == "chat_push" and ev.get("urgency") == "urgent":
            await self.escalate(ev.get("title", "Urgent"), ev.get("body", ""), ev.get("actions") or [])
        elif kind == "chat_push":
            text = (ev.get("body") or "").replace(" \u2022 ", "\n\u2022 ")           # digests: one item per line
            if text.startswith("\u2022 ") is False and "\n\u2022 " in text:
                text = "\u2022 " + text
            body = (ev.get("title", "") + ("\n" + text if text else "")).strip()
            quiet = bool(ev.get("quiet"))             # asleep, on shift or winding down: deliver, but silently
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


def _menu():
    from martin import telegram_commands as TC
    return TC.menu()


def configure_profile(tg: "Telegram"):
    """The bot's menu and description, set from here so it never drifts from what the bridge understands."""
    with store() as d:
        done = dict(d.get("profile_sent", {}))
    for method, params in (("setMyName", {"name": "MARTIN"}),
                           ("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in _menu()]}),
                           ("setMyDescription", {"description": DESCRIPTION}),
                           ("setMyShortDescription", {"short_description": SHORT})):
        sig = json.dumps(params, sort_keys=True)
        if done.get(method) == sig:                     # unchanged since last time: a restart must not re-send it
            continue
        try:
            tg.call(method, params, 15)
        except RuntimeError as e:
            print("telegram profile:", e, flush=True)
            continue
        with store() as d:
            d.setdefault("profile_sent", {})[method] = sig


# ---- inbound webhooks: scripts, CI and other services can reach MARTIN (OpenClaw's /hooks) ----
HOOK_PORT = int(os.environ.get("MARTIN_HOOK_PORT", "47802"))
HOOK_TOKEN = HOME / "hooks.token"


def hook_token() -> str:
    try:
        t = HOOK_TOKEN.read_text().strip()
        if t:
            return t
    except OSError:
        pass
    HOME.mkdir(parents=True, exist_ok=True)
    t = secrets.token_urlsafe(32)
    HOOK_TOKEN.write_text(t + "\n")
    _private(HOOK_TOKEN)
    return t


async def hook_server(bridge: "Bridge"):
    """127.0.0.1 only. POST /hooks/notify {title, body, urgency}  ->  a Telegram message.
    POST /hooks/ask {text}  ->  MARTIN answers it on Telegram.   Bearer token in ~/.config/martin/hooks.token.
    To reach it from the internet, put it behind your own tunnel (Tailscale funnel, cloudflared); it never opens a port itself."""
    token = hook_token()
    hits: list[float] = []

    async def handle(reader, writer):
        status, out = 400, {"error": "bad request"}
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
            lines = head.decode("latin1").split("\r\n")
            method, path, _ = lines[0].split(" ", 2)
            hdr = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:] if ":" in l)}
            n = int(hdr.get("content-length", "0") or 0)
            body = await asyncio.wait_for(reader.readexactly(n), 5) if 0 < n <= 20000 else b""
            now = time.time()
            hits[:] = [t for t in hits if now - t < 60]
            auth = hdr.get("authorization", "")
            if len(hits) >= 60:
                status, out = 429, {"error": "slow down"}
            elif not secrets.compare_digest(auth.encode(), f"Bearer {token}".encode()):
                hits.append(now)
                status, out = 401, {"error": "unauthorized"}
            elif method == "GET" and path == "/hooks/ping":
                hits.append(now)
                status, out = 200, {"ok": True, "pong": True}
            elif method == "POST" and path in ("/hooks/notify", "/hooks/ask"):
                hits.append(now)
                data = json.loads(body or b"{}")
                if path == "/hooks/notify":
                    title, text = str(data.get("title") or ""), str(data.get("body") or data.get("text") or "")
                    msg = (title + ("\n" + text if text else "")).strip()
                    urgent = data.get("urgency") == "urgent"
                    if not msg:
                        status, out = 400, {"error": "need title or body"}
                    elif urgent and data.get("call", True):
                        await bridge.escalate(title or "Urgent", text)
                        status, out = 200, {"ok": True, "called": True}
                    else:
                        for chat in bridge.owners():
                            await bridge.send(chat, ("Heads up: " if urgent else "") + msg[:3500], None, silent=not urgent and bool(data.get("quiet")))
                        status, out = 200, {"ok": True}
                else:
                    text = str(data.get("text") or "").strip()
                    owner = (bridge.owners() or [None])[0]
                    if not text or owner is None:
                        status, out = 400, {"error": "need text and a paired owner"}
                    else:
                        bridge.asker = owner
                        await bridge.ask(owner, text[:8000], "a message from a webhook")
                        status, out = 202, {"ok": True, "queued": True}
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, ValueError, UnicodeDecodeError, asyncio.LimitOverrunError):
            status, out = 400, {"error": "bad request"}
        except Exception as e:
            print("telegram hook:", repr(e)[:120], flush=True)
            status, out = 500, {"error": "server error"}
        payload = json.dumps(out).encode()
        writer.write(f"HTTP/1.1 {status} X\r\nContent-Type: application/json\r\nContent-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode() + payload)
        with contextlib.suppress(Exception):
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", HOOK_PORT)
    async with server:
        await server.serve_forever()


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
    b.username = me.get("username", "")
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    asyncio.get_running_loop().add_signal_handler(signal.SIGINT, stop.set)
    from martin import wakeup
    tasks = [asyncio.create_task(c) for c in (wakeup.loop(b, store), b.poll_loop(), b.ws_loop(), b.typing_loop(), b.remind_loop(), b.alarm_loop(), hook_server(b))]
    await stop.wait()
    with contextlib.suppress(Exception):                   # leaving: say so before going quiet
        await asyncio.wait_for(b.apply_presence({"status": "offline", "detail": "MARTIN's Telegram link is restarting or the laptop is shutting down"}, force=True), 8)
    for t in tasks:
        t.cancel()
    return 0


# ---- the CLI (`martin channel ...`) ----
def setup() -> int:
    """Token, start and pairing. Whoever writes to the bot is let in only by a person at this terminal."""
    if not read_token():
        from martin import vault
        print("In Telegram, write /newbot to @BotFather, and paste the token it gives you into the window that opens now.")
        try:
            token = vault.window("Telegram", "The token @BotFather gave you").strip()
        except ValueError:
            print("Nothing was changed."); return 1
        if save_token(token):
            return 1
    cli(["restart"])
    name = Telegram(read_token()).call("getMe", timeout=15).get("username")
    print(f"\nNow write anything to @{name} in Telegram: https://t.me/{name}")
    if not sys.stdin.isatty():
        print("It answers with a code. Then, in a terminal: martin telegram approve <code>"); return 0
    print("I wait here for up to ten minutes. Ctrl+C ends the waiting.")
    asked, end = set(), time.time() + CODE_TTL
    while time.time() < end:
        with store() as d:
            waiting = [(c, dict(p)) for c, p in d["pending"].items() if c not in asked and time.time() - p["ts"] < CODE_TTL]
        for code, p in waiting:
            asked.add(code)
            if input(f"\n{p['name'] or 'Someone'} wrote to your bot; Telegram showed them the code {code}. Is that you? (y/n) ").strip().lower().startswith("y"):
                return cli(["approve", code])
            print("Not let in. I keep waiting.")
        time.sleep(1.5)
    print("Nobody wrote. Run this again when you are ready."); return 1


def save_token(token: str) -> int:
    if not re.fullmatch(r"\d+:[\w-]{20,}", token):
        print("That doesn't look like a BotFather token (digits, a colon, then letters). Not saved."); return 1
    try:
        me = Telegram(token).call("getMe", timeout=15)
    except RuntimeError as e:
        print("Telegram rejected it:", redact(str(e), token)); return 1
    HOME.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(token + "\n")
    _private(TOKEN_FILE)
    print(f"Saved. Your bot is @{me.get('username')}.")
    return 0


def cli(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    rest = argv[1:]
    if cmd == "wakeup":
        from martin import wakeup
        action = rest[0] if rest else 'status'
        if action == 'schedule':
            print(json.dumps(wakeup.schedule(store), indent=2))
        elif action == 'status':
            # A read-only query must not acquire the writable store lock.
            print(json.dumps(json.loads(STORE.read_text()).get(wakeup.KEY), indent=2))
        elif action == 'awake':
            with store() as d:
                chat = (d.get(wakeup.KEY) or {}).get('chat')
            print(json.dumps({'cancelled': wakeup.acknowledge(store, chat)}))
        else:
            raise ValueError('Use wakeup schedule|status|awake')
        return 0
    if cmd == "token":
        if save_token(sys.stdin.read().strip()):
            return 1
        print("Message it on Telegram, then `martin channel approve CODE` with the code it sends you. (Start it with: martin channel start)")
        return 0
    if cmd == "setup":
        try:
            return setup()
        except KeyboardInterrupt:
            print("\nStopped waiting. `martin telegram setup` goes on from here."); return 1
        except RuntimeError as e:
            print("Telegram doesn't answer:", redact(str(e), read_token())); return 1
    if cmd in ("start", "stop", "restart"):
        if WINDOWS:
            from martin.host import supervise
            if cmd == "stop":
                (HOME / "telegram.disabled").write_text("")
            else:
                (HOME / "telegram.disabled").unlink(missing_ok=True)
            return supervise.service(cmd, "martin.telegram_bridge")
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
    if cmd == "ntfy":
        if rest:
            HOME.mkdir(parents=True, exist_ok=True)
            NTFY_TOPIC.write_text(rest[0].strip() + "\n"); _private(NTFY_TOPIC)
            print(f"Saved. Install the ntfy app on your phone and subscribe to: {rest[0].strip()}  (urgent alerts will ring it too)")
        else:
            print("Usage: martin channel ntfy <a long random topic name>. Current: " + (NTFY_TOPIC.read_text().strip() if NTFY_TOPIC.exists() else "none"))
        return 0
    if cmd == "hook":
        return hook_cli(rest)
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
        if WINDOWS:
            from martin.host import supervise
            active = "running" if supervise.service_process("martin.telegram_bridge") else "inactive"
        else:
            active = subprocess.run(["systemctl", "--user", "is-active", "martin-telegram"], capture_output=True, text=True).stdout.strip()
        print(f"token: {'saved' if read_token() else 'missing'} | service: {active or 'unknown'} | paired: "
              + (", ".join(f"{v['name'] or k} ({k})" for k, v in allowed.items()) or "nobody"))
        return 0
    print(__doc__)
    return 1


def hook_cli(argv: list[str]) -> int:
    """martin hook notify "text" [--title T] [--urgent] | ask "text" | token | url"""
    import urllib.request as ur
    sub = argv[0] if argv else "url"
    if sub == "token":
        print(hook_token()); return 0
    if sub == "url":
        print(f"POST http://127.0.0.1:{HOOK_PORT}/hooks/notify  {{\"title\": ..., \"body\": ..., \"urgency\": \"urgent\"}}\n"
              f"POST http://127.0.0.1:{HOOK_PORT}/hooks/ask     {{\"text\": ...}}\n"
              f"Header: Authorization: Bearer $(martin hook token)   (local only; use your own tunnel to expose it)")
        return 0
    if sub not in ("notify", "ask") or len(argv) < 2:
        print(hook_cli.__doc__); return 2
    text, title, urgent = [], "", False
    it = iter(argv[1:])
    for a in it:
        if a == "--title":
            title = next(it, "")
        elif a == "--urgent":
            urgent = True
        else:
            text.append(a)
    body = {"text": " ".join(text)} if sub == "ask" else {"title": title, "body": " ".join(text), "urgency": "urgent" if urgent else "normal"}
    req = ur.Request(f"http://127.0.0.1:{HOOK_PORT}/hooks/{sub}", data=json.dumps(body).encode(),
                     headers={"Authorization": f"Bearer {hook_token()}", "Content-Type": "application/json"})
    try:
        print(ur.urlopen(req, timeout=10).read().decode())
        return 0
    except Exception as e:
        print("hook failed:", e); return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve" or len(sys.argv) == 1:
        sys.exit(asyncio.run(serve()) or 0)
    sys.exit(cli(sys.argv[1:]))
