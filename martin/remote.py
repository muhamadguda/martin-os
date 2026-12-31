"""Opt-in HTTPS companion for MARTIN; importing this module starts nothing.

Run `martin remote start` after installing units/martin-remote.service, or
`python -m martin.remote serve` in the foreground. No daemon config changes.
MARTIN_REMOTE_HOME overrides ~/.config/martin (useful for isolated tests).
MARTIN_REMOTE_HOST (default 0.0.0.0), MARTIN_REMOTE_PORT (47801), and
MARTIN_REMOTE_URL (advertised HTTPS origin) configure the listener/pairing URL.
All IPv4 interfaces include LAN and Tailscale; no port forwarding is needed.

Public surface: make_server(host, port, home=None, asr=None), command(payload),
public_event(payload), cli(argv). An optional existing ASR instance must expose
transcribe(16 kHz mono PCM16 bytes); decoding uses ffmpeg off the daemon loop.
Standalone mode never loads a second ASR model. HTTPS NDJSON events bridge the
local daemon WebSocket, with a fresh authenticated connection every 25 seconds.
Only the app shell and pairing exchange are public; all data needs a device token.
Tokens/pairing codes are hashed at rest, cookies are Secure/HttpOnly/SameSite=Strict.
No request bodies, credentials, or daemon payloads are logged.
"""

import argparse
import asyncio
import contextlib
from martin.host import WINDOWS, fcntl, file_path, private
import hashlib
import http.cookies
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlsplit

import websockets

from martin import codec

DAEMON = "ws://127.0.0.1:47800"
WEB = Path(__file__).resolve().parent.parent / "web/remote"
ARTIFACTS = Path.home() / "Martin/artifacts"
SHELL = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css"), "/manifest.json": ("manifest.json", "application/manifest+json"),
         "/sw.js": ("sw.js", "text/javascript"), "/icon.svg": ("icon.svg", "image/svg+xml"),
         "/icon-192.png": ("icon-192.png", "image/png"), "/icon-512.png": ("icon-512.png", "image/png")}


# The app for Android, put there by android/build.sh. There is nothing secret in it: it knows no PC before it is paired.
APK = Path.home() / ".local/share/martin/martin.apk"


def home_path():
    return Path(os.environ.get("MARTIN_REMOTE_HOME", Path.home() / ".config/martin"))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Store:
    """Cross-process atomic pairing/device store shared with the local CLI."""
    def __init__(self, home):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.path = self.home / "remote.json"
        self.lock = self.home / "remote.lock"

    @contextlib.contextmanager
    def transaction(self):
        fd = os.open(self.lock, os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(fd, "r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = json.loads(self.path.read_text()) if self.path.exists() else {"devices": {}, "pairs": {}}
            before = json.dumps(data)
            yield data
            if json.dumps(data) != before:
                tmp = self.home / (".remote-" + secrets.token_hex(8))
                try:
                    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
                        private(out.fileno())
                        json.dump(data, out)
                        out.flush()
                        os.fsync(out.fileno())
                    os.replace(tmp, self.path)
                finally:
                    tmp.unlink(missing_ok=True)

    def pair_code(self):
        code = secrets.token_urlsafe(32)
        with self.transaction() as data:
            data["pairs"] = {k: v for k, v in data["pairs"].items() if v > time.time()}
            data["pairs"][digest(code)] = time.time() + 300
        return code

    def redeem(self, code, name):
        if not re.fullmatch(r"[\w .-]{1,48}", name):
            raise ValueError("Use a device name of 1–48 letters, numbers, spaces, dots or dashes.")
        with self.transaction() as data:
            expiry = data["pairs"].get(digest(code), 0)
            if expiry < time.time():
                raise PermissionError("Pairing link expired or already used.")
            if name in data["devices"]:
                raise ValueError("That device name already exists.")
            del data["pairs"][digest(code)]
            token = secrets.token_urlsafe(48)
            data["devices"][name] = {"hash": digest(token), "paired": int(time.time())}
        return token

    def who(self, token):
        """The name of the device this key belongs to, or None."""
        if not token or len(token) > 200:
            return None
        with self.transaction() as data:
            return next((n for n, d in data["devices"].items() if secrets.compare_digest(d["hash"], digest(token))), None)

    def valid(self, token):
        return self.who(token) is not None


class Failures:
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = {}

    def check(self, address, failed=False):
        with self.lock:
            now = time.monotonic()
            self.entries = {k: v for k, v in self.entries.items() if v[1] > now}
            count, until = self.entries.get(address, (0, now + 60))
            if failed:
                self.entries[address] = (count + 1, until)
            return count < 10 and len(self.entries) < 4096


def command(payload):
    """Reconstruct allowed requests; never pass arbitrary daemon fields through."""
    if not isinstance(payload, dict):
        raise ValueError("Expected a command object.")
    cmd = payload.get("cmd")
    if cmd in ("status", "listen", "cancel"):
        return {"cmd": cmd}
    if cmd == "ask":
        text = payload.get("text")
        if isinstance(text, str) and 0 < len(text.strip()) <= 8000:
            return {"cmd": "ask", "text": text.strip(), "speak": False, "notify": False, "remote": True}
    if cmd == "handoff" and payload.get("action") in ("list", "give", "taken"):
        text = payload.get("text", "")
        if isinstance(text, str) and len(text) <= 4000:
            return {"cmd": "ability", "name": "phone", "action": payload["action"], "text": text}
    if cmd == "hands" and payload.get("do") in ("next", "note", "done", "stop"):      # the app asks for its steps and says how they went
        forms = {"id": r"[0-9a-f]{0,24}", "busy": r"[0-9a-f ]{0,80}", "able": r"[\w. ]{0,80}"}
        said = {k: payload.get(k, "") for k in (*forms, "text")}
        if all(isinstance(v, str) for v in said.values()) and len(said["text"]) <= 14000 and all(re.fullmatch(f, said[k]) for k, f in forms.items()):
            return {"cmd": "ability", "name": "phone", "action": "hands", "do": payload["do"], **said}
    raise ValueError("Command not allowed or invalid text.")


def image_path(src):
    raw = file_path(src[7:]) if src.startswith("file://") else src
    path = Path(raw).expanduser().resolve()
    root = ARTIFACTS.resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"):
        raise ValueError("Image unavailable")
    return path


def public_artifact(art):
    if not isinstance(art, dict) or art.get("here"):     # meant for this PC's own screen, like a pairing code
        return None
    out = {k: art.get(k, "") for k in ("id", "title", "subtitle")}
    out["blocks"] = []
    for block in art.get("blocks", [])[:100]:
        kind = block.get("type")
        if kind == "text":
            out["blocks"].append({"type": kind, "text": block.get("text", "")})
        elif kind == "table":
            out["blocks"].append({"type": kind, "columns": block.get("columns", []), "rows": block.get("rows", [])})
        elif kind == "chart":                          # the phone page draws no charts: the same as a table, latest last
            series, labels = block.get("series") or [], (block.get("labels") or [])[-12:]
            from martin.feeds import with_unit
            cells = [[with_unit(v, block.get("unit")) for v in (s.get("values") or [])[-12:]] for s in series]
            out["blocks"].append({"type": "table", "columns": [block.get("title") or ""] + [s.get("name") or "" for s in series],
                                  "rows": [[label] + [c[i] if i < len(c) else "" for c in cells] for i, label in enumerate(labels)]})
        elif kind in ("stats", "keyvalue", "progress"):
            rows = [x if isinstance(x, dict) else {"label": x[0], "value": x[1]} for x in block.get("items") or []]
            out["blocks"].append({"type": "table", "columns": [block.get("title") or "", ""],
                                  "rows": [[x.get("label", ""), str(x.get("text") or x.get("value", ""))] for x in rows]})
        elif kind == "sources":
            out["blocks"].append({"type": kind, "items": [{"title": x.get("title", ""), "url": x.get("url", "")}
                                                          for x in block.get("items", [])]})
        elif kind == "image":
            try:
                path = image_path(str(block.get("src", "")))
                src = "/api/image?path=" + quote(str(path.relative_to(ARTIFACTS.resolve())), safe="")
                out["blocks"].append({"type": kind, "src": src, "caption": block.get("caption", "")})
            except ValueError:
                out["blocks"].append({"type": "text", "text": block.get("caption") or "Image not cached on this laptop."})
    return out


def public_event(payload):
    kind = payload.get("type")
    fields = {"state": ("state", "level", "heard", "partial", "reply", "activity", "name"),
              "push": ("title", "body", "urgency"), "reply": ("reply",), "notice": ("kind", "title", "body", "sub"), "artifact": (), "handoff": (), "hands": ()}
    if kind == "state" and (not payload.get("remoteSafe") or payload.get("remoteLocked")):
        return {"type": "state", "state": payload.get("state", "idle"),
                "name": payload.get("name", "MARTIN"), "heard": "", "reply": "", "artifact": None,
                "locked": bool(payload.get("remoteLocked"))}
    if kind not in fields:
        return None
    out = {"type": kind, **{k: payload[k] for k in fields[kind] if k in payload}}
    if "artifact" in payload:
        out["artifact"] = public_artifact(payload["artifact"])
    return out


class Locked(ValueError):
    """The PC is locked, and then nothing goes to or comes from a phone but the steps of what was begun there before (phonework._may)."""


async def daemon_command(payload):
    if payload["cmd"] == "listen":
        return {"ok": True, "capture": "phone"}
    async with websockets.connect(DAEMON, open_timeout=3, close_timeout=1, max_size=2**22) as ws:
        initial = json.loads(await asyncio.wait_for(ws.recv(), 3))
        locked = initial.get("remoteLocked") and payload.get("action") != "hands"
        if payload["cmd"] in ("ask", "ability") and locked:
            raise Locked
        if payload["cmd"] in ("ask", "ability") and not initial.get("remoteSafe"):
            raise ValueError("Daemon safety guard missing or laptop locked")
        if payload["cmd"] == "ability":            # built by command(), never as the phone sent it
            await ws.send(json.dumps(payload))
            until = time.monotonic() + 5
            while (left := until - time.monotonic()) > 0:
                got = json.loads(await asyncio.wait_for(ws.recv(), left))
                if got.get("type") == "ability_result":
                    return {k: got[k] for k in ("items", "tasks", "steps", "stop") if k in got}
            raise TimeoutError
        await ws.send(json.dumps(command(payload)))
        if payload["cmd"] == "status":
            return public_event(json.loads(await asyncio.wait_for(ws.recv(), 3)))
        return {"ok": True}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 16

    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(24)
        self.audio_slot = threading.BoundedSemaphore(1)
        super().__init__(address, handler)

    def get_request(self):
        sock, addr = self.socket.accept()
        sock.settimeout(10)
        # TLS handshakes happen in bounded worker threads, not the accept loop.
        return self.tls.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), addr

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        pass  # Disconnects must not log credentials or request payloads.


class Outside(Server):
    """The door to the internet (`martin phone outside on`). Tailscale Funnel brings the encrypted line here as it is, with a first
    line saying who calls. Only phones that are paired already get anything; pairing, the page and the app are not to be had here.
    It has its own room for callers, so a crowd at this door doesn't keep a phone at home waiting."""
    ONLY = {"/api/status", "/api/events", "/api/image", "/api/command"}

    def get_request(self):
        sock, addr = self.socket.accept()
        sock.settimeout(5)
        return sock, addr

    def process_request_thread(self, request, client_address):
        try:
            line = b""
            while not line.endswith(b"\r\n"):
                if len(line) > 107 or not (c := request.recv(1)):
                    raise ValueError("no caller named")
                line += c
            said = line.decode("ascii").split()
            if said[0] != "PROXY":
                raise ValueError("no caller named")
            caller = str(ipaddress.ip_address(said[2]))
            request = self.tls.wrap_socket(request, server_side=True, do_handshake_on_connect=False)
        except (OSError, ValueError, IndexError):
            request.close()
            self.slots.release()
            return
        super().process_request_thread(request, (caller, 0))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def parse_request(self):
        if not super().parse_request():
            return False
        only = getattr(self.server, "ONLY", None)
        if only and urlsplit(self.path).path not in only:
            self.close_connection = True
            self.respond(404, {"error": "Not found"})
            return False
        return True

    def log_message(self, *args):
        pass

    def respond(self, status, data, content_type="application/json", cookie=None):
        body = json.dumps(data).encode() if content_type == "application/json" else data
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.headers_secure()
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def headers_secure(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")

    def token(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:]
        try:
            cookie = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
            return cookie["martin_device"].value if "martin_device" in cookie else ""
        except http.cookies.CookieError:
            return ""

    def authorized(self):
        ip = self.client_address[0]
        if not self.server.failures.check(ip):
            self.respond(429, {"error": "Too many authentication failures; wait one minute."})
            return False
        if not self.server.store.valid(self.token()):
            self.server.failures.check(ip, failed=True)
            self.respond(401, {"error": "Pair this device from the laptop."})
            return False
        return True

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            if path in SHELL:
                file, mime = SHELL[path]
                self.respond(200, (WEB / file).read_bytes(), mime)
            elif path == "/martin.apk":
                self.respond(200, APK.read_bytes(), "application/vnd.android.package-archive")
            elif not self.authorized():
                return
            elif path == "/api/status":
                self.respond(200, asyncio.run(daemon_command({"cmd": "status"})))
            elif path == "/api/capabilities":
                self.respond(200, {"audio": self.server.asr is not None and codec.ready()})
            elif path == "/api/events":
                self.events()
            elif path == "/api/image":
                from urllib.parse import parse_qs
                rel = parse_qs(urlsplit(self.path).query).get("path", [""])[0]
                file = image_path(str(ARTIFACTS / rel))
                if file.stat().st_size > 15_000_000:
                    raise ValueError("Image too large")
                import mimetypes
                self.respond(200, file.read_bytes(), mimetypes.guess_type(file)[0] or "application/octet-stream")
            else:
                self.respond(404, {"error": "Not found"})
        except (ValueError, FileNotFoundError):
            self.respond(404, {"error": "Not found"})
        except (OSError, TimeoutError, websockets.exceptions.WebSocketException):
            self.respond(503, {"error": "Laptop daemon is unavailable."})

    def do_POST(self):
        # Closing also prevents unread rejected request bodies becoming requests.
        self.close_connection = True
        try:
            origin = self.headers.get("Origin")
            if origin and origin != "https://" + self.headers.get("Host", ""):
                self.respond(403, {"error": "Cross-origin request refused."}); return
            path = urlsplit(self.path).path
            if path != "/api/pair" and not self.authorized():
                return
            if not self.server.failures.check(self.client_address[0]):
                self.respond(429, {"error": "Wait one minute before trying again."}); return
            limit = 4_000_000 if path == "/api/audio" else 65536 if path == "/api/command" else 16384
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get("Transfer-Encoding") or not 0 < length <= limit:
                self.respond(413, {"error": "Missing or oversized body."}); return
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete body")
            if path == "/api/audio":
                self.audio(body); return
            if self.headers.get_content_type() != "application/json":
                self.respond(415, {"error": "Expected application/json."}); return
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError("Expected an object")
            if path == "/api/pair":
                code, name = payload.get("code", ""), payload.get("name", "")
                if not isinstance(code, str) or not isinstance(name, str):
                    raise ValueError("Invalid pairing request")
                token = self.server.store.redeem(code, name)
                self.respond(200, {"ok": True, "name": name}, cookie=f"martin_device={token}; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")
            elif path == "/api/command":
                asked = command(payload)
                if asked.get("action") == "hands":
                    asked["phone"] = self.server.store.who(self.token()) or ""
                self.respond(200, asyncio.run(daemon_command(asked)))
            else:
                self.respond(404, {"error": "Not found"})
        except Locked:
            self.respond(423, {"error": "Your PC is locked. Unlock it, then ask again."})
        except PermissionError:
            self.server.failures.check(self.client_address[0], failed=True)
            self.respond(401, {"error": "Pairing link expired or already used."})
        except (ValueError, UnicodeError):
            self.respond(400, {"error": "Invalid request, forbidden command, duplicate name, locked laptop, or daemon safety guard missing."})
        except (OSError, TimeoutError, websockets.exceptions.WebSocketException):
            self.respond(503, {"error": "Laptop daemon is unavailable."})

    def audio(self, body):
        if self.server.asr is None or not codec.ready():
            self.respond(501, {"error": "Use browser speech recognition or type your message."}); return
        if not self.server.audio_slot.acquire(blocking=False):
            self.respond(429, {"error": "Transcription busy; try again."}); return
        try:
            try:
                sound = codec.decode(body, 30, "matroska", 15)
            except ValueError:
                self.respond(400, {"error": "Expected WebM/Opus audio."}); return
            text = self.server.asr.transcribe(sound)
            if not text:
                self.respond(422, {"error": "No speech recognized; try again or type."}); return
            self.respond(200, {"text": text, **asyncio.run(daemon_command(command({"cmd": "ask", "text": text})))})
        except subprocess.TimeoutExpired:
            self.respond(408, {"error": "Audio decoding timed out."})
        finally:
            self.server.audio_slot.release()

    def events(self):
        token = self.token()
        # The app asks for a long line without the 20 levels a second: each new connection and each byte costs the phone battery.
        app = urlsplit(self.path).query == "app=1"
        stay = 900 if app else 25
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Connection", "close")
        self.headers_secure()
        self.end_headers()
        self.close_connection = True

        async def stream():
            async with websockets.connect(DAEMON, open_timeout=3, close_timeout=1, max_size=2**22) as ws:
                deadline = time.monotonic() + stay
                sharing, last, spoke = False, None, time.monotonic()
                if app:
                    self.wfile.write(json.dumps({"type": "at", "at": ways(self.server.server_port)}).encode() + b"\n")
                while time.monotonic() < deadline:
                    if not self.server.store.valid(token):
                        return
                    if app and time.monotonic() - spoke > 30:
                        self.wfile.write(b"\n")          # still there
                        self.wfile.flush()
                        spoke = time.monotonic()
                    try:
                        message = await asyncio.wait_for(ws.recv(), 1)
                    except asyncio.TimeoutError:
                        continue
                    payload = json.loads(message)
                    if payload.get("type") == "state":
                        sharing = bool(payload.get("remoteSafe")) and not payload.get("remoteLocked")
                    elif not sharing and payload.get("type") != "hands":      # that one only says: look
                        continue
                    event = public_event(payload)
                    if event and app and event["type"] == "state":
                        event.pop("level", None)
                        if event == last:
                            continue
                        last = event
                    if event and self.server.store.valid(token):
                        self.wfile.write(json.dumps(event).encode() + b"\n")
                        self.wfile.flush()
                        spoke = time.monotonic()
        try:
            asyncio.run(stream())
        except (OSError, ValueError, TimeoutError, websockets.exceptions.WebSocketException):
            pass


def addresses():
    found = {"127.0.0.1"}
    if WINDOWS:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for a in addrs:
                if a.family == socket.AF_INET:
                    try:
                        found.add(str(ipaddress.IPv4Address(a.address)))
                    except ValueError:
                        pass
    else:
        try:
            result = subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True, timeout=3)
            for interface in json.loads(result.stdout):
                for address in interface.get("addr_info", []):
                    found.add(str(ipaddress.IPv4Address(address["local"])))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if shutil.which("tailscale"):
        try:
            result = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=3)
            found.add(str(ipaddress.IPv4Address(result.stdout.strip())))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    # The one that leads into the network first; addresses of adapters without a network (169.254…) last.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))              # sends nothing, only picks the way out
            way = s.getsockname()[0]
        except OSError:
            way = ""
    return sorted(found, key=lambda a: (a != way, a.startswith("169.254."), a == "127.0.0.1", a))


def ways(port) -> list[str]:
    """Where a paired app finds this PC: in the network it is in, and from anywhere through Tailscale (100.64.0.0/10)."""
    all_, far = addresses(), ipaddress.IPv4Network("100.64.0.0/10")
    try:
        outside = [(home_path() / "remote.outside").read_text(encoding="utf-8").strip()]
    except OSError:
        outside = []
    return [f"https://{a}:{port}" for i, a in enumerate(all_) if (i == 0 or ipaddress.IPv4Address(a) in far) and not a.startswith(("127.", "169.254."))] + outside


def certificate(home):
    folder = Path(home) / "remote"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    cert, key = folder / "cert.pem", folder / "key.pem"
    if not cert.exists() or not key.exists():
        sans = "DNS:localhost," + ",".join("IP:" + addr for addr in addresses())
        openssl = shutil.which("openssl") or r"C:\Program Files\Git\ucrt64\bin\openssl.exe"
        subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365",
                        "-subj", "/CN=MARTIN Remote", "-addext", "subjectAltName=" + sans,
                        "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        private(key)
    return cert, key


def fingerprint(home) -> str:
    """SHA-256 of this PC's certificate. The pairing code carries it, so the app talks to this PC and to nobody who pretends to be it."""
    cert, _ = certificate(home)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(cert).read_text())).hexdigest()


def make_server(host="0.0.0.0", port=47801, home=None, asr=None, kind=Server):
    """Return an unstarted HTTPS server. Run serve_forever in its own thread/process."""
    home = Path(home) if home is not None else home_path()
    store = Store(home)
    cert, key = certificate(home)
    server = kind((host, port), Handler)
    server.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.tls.minimum_version = ssl.TLSVersion.TLSv1_2
    server.tls.load_cert_chain(cert, key)
    server.store, server.asr, server.failures = store, asr, Failures()
    return server


def cli(argv):
    parser = argparse.ArgumentParser(prog="martin remote")
    parser.add_argument("action", choices=("start", "stop", "status", "pair", "devices", "revoke", "serve"))
    parser.add_argument("name", nargs="?")
    parser.add_argument("--host", default=os.environ.get("MARTIN_REMOTE_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MARTIN_REMOTE_PORT", "47801")))
    parser.add_argument("--url", default=os.environ.get("MARTIN_REMOTE_URL"))
    args = parser.parse_args(argv)
    if args.action in ("start", "stop", "status"):
        if WINDOWS:
            from martin.host import supervise
            marker = home_path() / "remote.enabled"
            if args.action == "start":
                marker.write_text("")
            elif args.action == "stop":
                marker.unlink(missing_ok=True)
            return supervise.service(args.action, "martin.remote")
        return subprocess.run(["systemctl", "--user", args.action, "martin-remote.service"]).returncode
    if args.action == "serve":
        with make_server(args.host, args.port) as server, make_server("127.0.0.1", args.port + 1, kind=Outside) as outside:
            threading.Thread(target=outside.serve_forever, kwargs={"poll_interval": 1}, daemon=True).start()
            print(f"MARTIN remote HTTPS listening on {args.host}:{server.server_port}", flush=True)
            server.serve_forever(poll_interval=1)
        return 0
    store = Store(home_path())
    if args.action == "pair":
        addrs = addresses()
        origin = args.url or f"https://{next((a for a in addrs if a != '127.0.0.1'), '127.0.0.1')}:{args.port}"
        parsed = urlsplit(origin)
        if parsed.scheme != "https" or not parsed.hostname or parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.username:
            parser.error("--url must be an HTTPS origin")
        url = origin.rstrip("/") + "/#pair=" + store.pair_code() + "&fp=" + fingerprint(home_path())
        print("One use · expires in 5 minutes. Trust the laptop certificate on your phone first.")
        print(url)
        if shutil.which("qrencode"):
            subprocess.run(["qrencode", "-t", "ANSIUTF8", url], check=True)
        print("Available IPv4 addresses: " + ", ".join(addrs))
    elif args.action == "devices":
        with store.transaction() as data:
            for name, device in data["devices"].items():
                print(f"{name}\tpaired {time.strftime('%Y-%m-%d %H:%M', time.localtime(device['paired']))}")
            if not data["devices"]:
                print("No paired devices.")
    elif args.action == "revoke":
        if not args.name:
            parser.error("revoke requires a device name")
        with store.transaction() as data:
            if data["devices"].pop(args.name, None) is None:
                print("No such device."); return 1
        print(f"Revoked {args.name} (event streams close within one second).")
    return 0


if __name__ == "__main__":
    raise SystemExit(cli(__import__("sys").argv[1:]))
