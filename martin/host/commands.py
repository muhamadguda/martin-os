"""The local commands of telegram_commands.py that read or drive the machine, on Windows.

Same names, same answers in the same words; that module takes these over its own when it runs on Windows."""

from __future__ import annotations

import subprocess
import time
from collections import Counter
from datetime import datetime

import psutil

from martin import host
from martin.host import desktop


def h_top(_a):
    rows = desktop.busiest(400)
    line = lambda r, a, b: f"{r[a]:5.1f} {r[b]:5.1f}  {r['name']}"
    by_mem = sorted(rows, key=lambda r: -r["mem"])
    return ("By CPU (cpu%, mem%, name)\n" + "\n".join(line(r, "cpu", "mem") for r in rows[:5]) +
            "\n\nBy memory (mem%, cpu%, name)\n" + "\n".join(line(r, "mem", "cpu") for r in by_mem[:5]))


def h_uptime(_a):
    m = int(time.time() - psutil.boot_time()) // 60
    parts = [f"{n} {unit}{'s' if n != 1 else ''}" for n, unit in ((m // 1440, "day"), (m // 60 % 24, "hour"), (m % 60, "minute")) if n]
    return "up " + ", ".join(parts or ["less than a minute"])


def _addresses() -> str:
    up = psutil.net_if_stats()
    return "\n".join(f"{name} {a.address}" for name, addrs in psutil.net_if_addrs().items() if up.get(name) and up[name].isup
                     for a in addrs if a.family == 2 and not a.address.startswith(("127.", "169.254.")))


def h_net(_a):
    import socket
    name, t = desktop.network(), time.perf_counter()
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=2).close()
        ping = f"answers in {(time.perf_counter() - t) * 1000:.0f} ms"
    except OSError:
        ping = "no reply from 1.1.1.1"
    return f"Network: {name or 'not connected'}\nAddresses:\n{_addresses()}\nInternet: {ping}"


def h_ip(_a):
    from urllib.request import urlopen
    try:
        pub = urlopen("https://api.ipify.org", timeout=6).read().decode()
    except OSError:
        pub = "unknown"
    return f"Public IP: {pub}\nLocal:\n{_addresses()}"


def h_updates(_a):
    from martin.telegram_commands import run
    out = run(["winget", "upgrade", "--include-unknown", "--disable-interactivity"], 90)
    lines = [l for l in out.splitlines() if l.strip()]
    start = next((i for i, l in enumerate(lines) if set(l.strip()) == {"-"}), None)
    if start is None:
        return "Everything is up to date."
    rows = [l for l in lines[start + 1:] if len(l.split()) >= 4 and "  " in l]
    return f"{len(rows)} updates waiting:\n" + "\n".join(l.split("  ")[0] for l in rows[:15]) + ("\n..." if len(rows) > 15 else "")


def h_services(_a):
    """Services that start by themselves, aren't running, and stopped with an error."""
    down = []
    for s in psutil.win_service_iter():
        try:
            if s.start_type() == "automatic" and s.status() == "stopped" and _exit_code(s.name()):
                down.append(s.display_name())
        except (psutil.Error, OSError):
            pass
    return "Failed services:\n" + ("\n".join(down) or "none. All services are healthy.")


def _exit_code(name: str) -> int:
    import win32service as w
    m = w.OpenSCManager(None, None, w.SC_MANAGER_CONNECT)
    try:
        s = w.OpenService(m, name, w.SERVICE_QUERY_STATUS)
        try:
            code = w.QueryServiceStatus(s)[3]
            return 0 if code == 1077 else code      # 1077: nobody has started it since boot
        finally:
            w.CloseServiceHandle(s)
    finally:
        w.CloseServiceHandle(m)


def h_errors(_a):
    top = Counter(desktop.log_errors() or []).most_common(8)
    return "System errors in the last hour:\n" + ("\n".join(f"{n:4} {who}" for who, n in top) or "none")


def h_ps(a):
    want = a.strip().lower()
    hits = [f"{p.pid} {p.info['name']}" for p in psutil.process_iter(["name"]) if want in (p.info["name"] or "").lower()]
    return "\n".join(hits[:60]) or f"No process matching '{a.strip()}'."


def h_shot(_a):
    from PIL import ImageGrab
    from martin.telegram_commands import SHOTS, Reply
    SHOTS.mkdir(parents=True, exist_ok=True)
    path = SHOTS / f"screen-{datetime.now():%Y%m%d-%H%M%S}.png"
    try:
        ImageGrab.grab(all_screens=True).save(path)
    except OSError:
        return "I couldn't capture the screen."
    return Reply(text="", photo=str(path))


def h_lock(_a):
    desktop.lock()
    return "Locked."


def do_reboot(_a):
    subprocess.Popen(["shutdown", "/r", "/t", "5"], creationflags=host.NO_WINDOW)
    return "Rebooting. I'll be back in a minute or two."


def do_restartmartin(_a):
    import threading
    from martin.host.supervise import restart
    threading.Timer(1.0, restart).start()
    return "Restarting. Back in about 20 seconds."


def h_vol(a):
    a = a.strip().rstrip("%")
    if a[:1] in "+-" and a[1:].isdigit():
        desktop.step_volume(int(a))
    elif a.isdigit():
        desktop.set_volume(int(a))
    elif a:
        return "Usage: /vol 40, /vol +10, /vol -10"
    now = desktop.volume()
    return f"Volume {now}%" if now is not None else "I can't reach the speakers."


def h_mute(_a):
    return "Muted." if desktop.set_mute(True) else "I can't reach the speakers."


def h_unmute(_a):
    return "Unmuted." if desktop.set_mute(False) else "I can't reach the speakers."


def h_brightness(a):
    a = a.strip().rstrip("%")
    if not a.isdigit():
        return "Usage: /brightness 60"
    return f"Brightness {a}%" if desktop.set_brightness(int(a)) else "This screen doesn't let me set its brightness."


def h_notify(a):
    desktop.notify("Message from your phone", a[:300])
    return "Shown on the PC."


def h_clip(_a):
    text, secret = desktop.read_clipboard()
    if secret:
        return "That came from your password manager, so I'm leaving it alone."
    from martin.telegram_commands import _clip
    return _clip("Clipboard:\n" + text) if text else "The clipboard is empty."


def h_copy(a):
    desktop.write_clipboard(a)
    return "Copied to the PC's clipboard."


def h_nowplaying(_a):
    p = desktop.now_playing()
    if p == {}:
        return "Windows won't tell me what's playing right now. Signing out and back in usually fixes that."
    if not p or not p["title"]:
        return "Nothing is playing."
    return f"{'Playing' if p['playing'] else 'Paused'}: {p['title']}" + (f" by {p['artist']}" if p["artist"] else "")
