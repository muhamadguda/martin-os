"""What systemd does for MARTIN on Linux, for Windows: keep the daemon running, without a window.

  pythonw -m martin.host.supervise     started at sign-in (tools/install_windows.py puts it there)

It starts the daemon with a hidden console, which every program the daemon runs then shares, so nothing flashes
up; writes what it prints to ~/.cache/martin/daemon.log; and starts it again when it ends. `martin restart` just
ends the daemon, and starts this when it isn't there.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

RUN = Path.home() / ".cache/martin"
PID = RUN / "daemon.pid"
LOG = RUN / "daemon.log"
SRC = Path(__file__).resolve().parents[2]
PYTHON = Path(sys.executable).with_name("python.exe")
CONF = Path.home() / ".config/martin"


def env() -> dict:
    """UTF-8 everywhere, and the programs MARTIN calls by name on the PATH. Restarted from inside a Claude session,
    MARTIN's own Claude must not take over that session's settings, tokens and identity."""
    base = {k: v for k, v in os.environ.items()
            if "CLAUDECODE" not in os.environ or not k.upper().startswith(("CLAUDE", "ANTHROPIC_"))}
    path = os.environ.get("PATH", "")
    tools = str(Path.home() / ".local/bin")
    if tools.lower() not in path.lower().replace("/", "\\").split(os.pathsep):
        path = tools + os.pathsep + path
    return dict(base, PATH=path, PYTHONUTF8="1", PYTHONUNBUFFERED="1", PYTHONPATH=str(SRC))


def daemon_process():
    """The running daemon (psutil), if the pid on file still is one."""
    import psutil
    try:
        p = psutil.Process(int(PID.read_text()))
        return p if "martin.daemon" in p.cmdline() else None
    except (OSError, ValueError, psutil.Error):
        return None


def restart() -> bool:
    """End the daemon so the supervisor starts a fresh one; start the supervisor when nobody would."""
    p = daemon_process()
    if p:
        p.kill()
    if not _single(probe=True):
        subprocess.Popen([str(PYTHON.with_name("pythonw.exe")), "-X", "utf8", "-m", "martin.host.supervise"],
                         env=env(), cwd=SRC, creationflags=0x8 | 0x200 | 0x01000000, close_fds=True)
    return True


def service_process(module: str):
    """The running background service `module` (psutil), if its pid file still is one."""
    import psutil
    pid = RUN / (module.rsplit(".", 1)[-1] + ".pid")
    try:
        p = psutil.Process(int(pid.read_text()))
        return p if module in p.cmdline() else None
    except (OSError, ValueError, psutil.Error):
        return None


def service_start(module: str) -> bool:
    """Start one optional service (`martin.telegram_bridge`, `martin.remote`) with a hidden console."""
    if service_process(module):
        return True
    name = module.rsplit(".", 1)[-1]
    RUN.mkdir(parents=True, exist_ok=True)
    with open(RUN / f"{name}.log", "ab") as out:
        out.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} starting {name}\n".encode())
        out.flush()
        p = subprocess.Popen([str(PYTHON.with_name("pythonw.exe")), "-X", "utf8", "-m", module, "serve"],
                             cwd=SRC, env=env(), stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                             creationflags=0x08000000)
        (RUN / f"{name}.pid").write_text(str(p.pid))
    return True


def service(action: str, module: str) -> int:
    """start|stop|restart|status one optional service, the Windows equivalent of systemctl --user."""
    name = module.rsplit(".", 1)[-1]
    if action in ("stop", "restart"):
        p = service_process(module)
        if p:
            p.kill()
        if action == "stop":
            return 0
    if action in ("start", "restart"):
        service_start(module)
        return 0
    if action == "status":
        print("running" if service_process(module) else "stopped")
        return 0
    return 1


def optional_services():
    """Start the opt-in companions whose secrets/markers are present at sign-in."""
    if (CONF / "telegram.token").exists() and not (CONF / "telegram.disabled").exists():
        service_start("martin.telegram_bridge")
    if (CONF / "remote.enabled").exists():
        service_start("martin.remote")


_mutex = None


def _single(probe: bool = False) -> bool:
    """probe: is a supervisor running? Otherwise: become the only one, False if there is one already."""
    global _mutex
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    h = k.CreateMutexW(None, False, "Local\\martin-supervisor")
    exists = ctypes.get_last_error() == 183         # ERROR_ALREADY_EXISTS
    if probe or exists:
        k.CloseHandle(ctypes.c_void_p(h))
        return exists if probe else False
    _mutex = h                                      # held until this process ends
    return True


def main():
    if not _single():
        return
    RUN.mkdir(parents=True, exist_ok=True)
    wait = 3
    while True:
        if LOG.exists() and LOG.stat().st_size > 5_000_000:
            os.replace(LOG, LOG.with_suffix(".old.log"))
        optional_services()
        began = time.monotonic()
        with open(LOG, "ab") as out:
            out.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} starting\n".encode())
            out.flush()
            p = subprocess.Popen([str(PYTHON), "-X", "utf8", "-m", "martin.daemon"], cwd=SRC, env=env(),
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=0x08000000)
            PID.write_text(str(p.pid))
            p.wait()
        # A daemon that can't start must not spin: 3 s after a good run, up to 2 minutes after quick deaths.
        wait = 3 if time.monotonic() - began > 60 else min(120, wait * 2)
        time.sleep(wait)


if __name__ == "__main__":
    main()
