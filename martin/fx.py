"""Visible and audible feedback for martin-ui: tell the Fx overlay what's about to happen,
and play a soft UI sound. Standard library only (martin-ui runs on the system python).

Config (~/.config/martin/config.toml): ui_fx = true, ui_sound = true, ui_fx_lead_ms = 200.
"""

import base64
import json
import math
import os
import socket
import struct
import subprocess
import time
import tomllib
import wave
from pathlib import Path

PORT = 47801
SOUNDS = Path.home() / ".local/share/martin/sounds"


def _cfg() -> dict:
    try:
        return tomllib.loads((Path.home() / ".config/martin/config.toml").read_text())
    except (OSError, ValueError):
        return {}


CFG = _cfg()
ON = os.environ.get("MARTIN_UI_FX", "1") != "0" and CFG.get("ui_fx", True)
SOUND = ON and CFG.get("ui_sound", True)
LEAD = float(CFG.get("ui_fx_lead_ms", 200)) / 1000


def send(msg: dict) -> bool:
    """One WebSocket text frame to the overlay (no client library needed)."""
    if not ON:
        return False
    try:
        s = socket.create_connection(("127.0.0.1", PORT), timeout=0.25)
    except OSError:
        subprocess.Popen(["systemctl", "--user", "start", "martin-fx.service"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return False
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nUpgrade: websocket\r\n"
                   f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        if b" 101 " not in s.recv(1024):
            return False
        data = json.dumps(msg).encode()
        n = len(data)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big"))
        mask = os.urandom(4)
        s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
        s.sendall(bytes([0x88, 0x80]) + os.urandom(4))          # close
        return True
    except OSError:
        return False
    finally:
        s.close()


# ---------------------------------------------------------------- sounds

def _tone(parts, dur, rate=48000):
    """parts: [(freq, amp, decay_per_s, start_s)] summed, soft attack."""
    out = []
    for i in range(int(dur * rate)):
        t = i / rate
        v = 0.0
        for f, a, d, st in parts:
            if t >= st:
                u = t - st
                env = min(1.0, u / 0.002) * math.exp(-d * u)
                v += a * env * math.sin(2 * math.pi * f * u)
        out.append(max(-1.0, min(1.0, v)))
    return out


SPEC = {
    # a soft glassy tick, the "press"
    "tick": ([(2350, 0.20, 90, 0), (3520, 0.09, 140, 0), (190, 0.16, 45, 0)], 0.09),
    # two quick ticks, the "open"
    "open": ([(2350, 0.18, 90, 0), (190, 0.14, 45, 0), (2790, 0.18, 90, 0.075), (230, 0.12, 45, 0.075)], 0.17),
    # a gentle rising two-note, window focus / arrival
    "focus": ([(660, 0.13, 9, 0), (990, 0.12, 9, 0.07), (1980, 0.03, 14, 0.07)], 0.34),
    # a whisper of keys
    "type": ([(3100, 0.07, 160, 0), (3400, 0.06, 160, 0.045), (2900, 0.06, 160, 0.09)], 0.13),
    # lower, asks for attention
    "risky": ([(523, 0.14, 7, 0), (392, 0.14, 7, 0.16)], 0.5),
}


def _ensure(name: str) -> Path:
    p = SOUNDS / f"ui-{name}.wav"
    if not p.exists():
        SOUNDS.mkdir(parents=True, exist_ok=True)
        parts, dur = SPEC[name]
        samples = _tone(parts, dur)
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
            w.writeframes(b"".join(struct.pack("<h", int(s * 32000)) for s in samples))
    return p


_sink = None


def _target():
    """Play into MARTIN's echo-cancel sink when it exists, so the mic ignores these sounds."""
    global _sink
    if _sink is None:
        try:
            out = subprocess.run(["pw-cli", "ls", "Node"], capture_output=True, text=True, timeout=1).stdout
            _sink = "martin_ec_sink" if "martin_ec_sink" in out else ""
        except Exception:
            _sink = ""
    return _sink


def sound(name: str):
    if not SOUND or name not in SPEC:
        return
    try:
        p = _ensure(name)
        t = _target()
        subprocess.Popen(["pw-play", *(["--target", t] if t else []), "--volume", "0.55", str(p)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


def show(kind: str, *, rect=None, win=None, verb="", label="", keys=None, snd=None, lead=True):
    """Announce an action on screen (+ sound), then give the eye a moment before it happens."""
    ok = send({"kind": kind, "rect": list(rect) if rect else None, "win": list(win) if win else None,
               "verb": verb, "label": label, "keys": keys or []})
    if snd:
        sound(snd)
    if ok and lead:
        time.sleep(LEAD)
    return ok


# ---------------------------------------------------------------- talking to the MARTIN daemon

def _read_frame(s, buf: bytearray):
    """One server->client WebSocket frame (unmasked). Returns (opcode, payload) or None."""
    def need(n):
        while len(buf) < n:
            chunk = s.recv(65536)
            if not chunk:
                raise OSError("closed")
            buf.extend(chunk)
    need(2)
    op, ln = buf[0] & 0x0F, buf[1] & 0x7F
    off = 2
    if ln == 126:
        need(4); ln = int.from_bytes(buf[2:4], "big"); off = 4
    elif ln == 127:
        need(10); ln = int.from_bytes(buf[2:10], "big"); off = 10
    need(off + ln)
    payload = bytes(buf[off:off + ln])
    del buf[:off + ln]
    return op, payload


def daemon_call(msg: dict, want: str | None = None, timeout=3.0, port=47800):
    """Send a command to MARTIN; optionally wait for a reply of type `want`."""
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    except OSError:
        return None
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        s.sendall((f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                   f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = bytearray()
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(4096)
            if not chunk:
                return None
            buf.extend(chunk)
        head, _, rest = bytes(buf).partition(b"\r\n\r\n")
        if b" 101 " not in head:
            return None
        buf = bytearray(rest)
        data = json.dumps(msg).encode()
        n = len(data)
        hdr = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big"))
        mask = os.urandom(4)
        s.sendall(hdr + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
        if not want:
            time.sleep(0.05)
            return True
        end = time.time() + timeout
        while time.time() < end:
            op, payload = _read_frame(s, buf)
            if op == 1:
                try:
                    m = json.loads(payload)
                except ValueError:
                    continue
                if m.get("type") == want:
                    return m
            elif op == 8:
                return None
        return None
    except OSError:
        return None
    finally:
        s.close()
