"""The few things that differ between the systems MARTIN runs on.

Linux keeps calling what it always called; Windows gets an equivalent with the same shape, so the
modules above don't have to know. Audio is in `host.audio`, the desktop (volume, media, clipboard,
windows, notifications, lock state) in `host.desktop`.

Named `host`, not `platform`: the scripts in this package can be started by path, and a `platform`
folder next to them would hide Python's own module of that name.
"""

from __future__ import annotations

import mimetypes
import os
import shutil
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path

WINDOWS = sys.platform == "win32"

if WINDOWS:
    from martin.host import _winlock as fcntl
else:
    import fcntl                                    # noqa: F401  (re-exported)

NO_WINDOW = 0x08000000 if WINDOWS else 0            # CREATE_NO_WINDOW


def private(fd: int):
    """Only this user may read the file. On Windows the profile folder's own rights already say so."""
    if not WINDOWS:
        os.fchmod(fd, 0o600)


def be_nice():
    """Give way to everything else the user is running."""
    if WINDOWS:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    else:
        os.nice(10)


def nice_thread():
    """The same for the calling thread only (the recall indexer)."""
    if WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentThread.restype = ctypes.c_void_p
        k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), -2)      # THREAD_PRIORITY_LOWEST
    elif os.getpriority(os.PRIO_PROCESS, 0) < 10:
        os.nice(10 - os.getpriority(os.PRIO_PROCESS, 0))


def kill_tree(proc: subprocess.Popen, force: bool = True):
    """End a process and everything it started (a worker's shells and servers)."""
    if not WINDOWS:
        os.killpg(proc.pid, signal.SIGKILL if force else signal.SIGTERM)
        return
    import psutil
    try:
        root = psutil.Process(proc.pid)
        family = [*root.children(recursive=True), root]
    except psutil.NoSuchProcess:
        raise ProcessLookupError(proc.pid) from None
    for p in family:
        try:
            p.kill()
        except psutil.Error:
            pass


def clock(fmt: str, when: datetime | None = None) -> str:
    """strftime with `%-I`, `%-d`: no leading zero, on every system."""
    return (when or datetime.now()).strftime(fmt.replace("%-", "%#") if WINDOWS else fmt)


def readable(stream) -> bool:
    """Is there output waiting in this pipe right now?"""
    if WINDOWS:
        import ctypes
        import msvcrt
        n = ctypes.c_ulong(0)
        ok = ctypes.windll.kernel32.PeekNamedPipe(ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno())),
                                                  None, 0, None, ctypes.byref(n), None)
        return bool(ok and n.value)
    import select
    return bool(select.select([stream], [], [], 0)[0])


def claude_bin() -> str:
    """Claude Code's program, also when this process has a bare PATH."""
    found = shutil.which("claude")
    if found:
        return found
    if WINDOWS:
        return str(Path.home() / ".local/bin/claude.exe")
    return str(Path.home() / ".local/share/mise/shims/claude")


def martin_hook(args: str) -> str:
    """The hook command line Claude Code runs, e.g. for `gate-hook --readonly`.

    Claude Code lets a tool through when its hook crashes or can't start; only exit code 2 blocks it.
    So on Windows, where a moved Python would do just that, every failure becomes a block. Hooks run in
    Git Bash there, which wants forward slashes."""
    import shlex
    tool = Path.home() / (".local/bin/martin.exe" if WINDOWS else ".local/bin/martin")
    if WINDOWS:
        return f"{shlex.quote(tool.as_posix())} {args} || exit 2"
    return f"{shlex.quote(str(tool))} {args}"


def account_name() -> str:
    """The first name on the user's account, else the login name."""
    if WINDOWS:
        import ctypes
        size = ctypes.c_ulong(256)
        buf = ctypes.create_unicode_buffer(size.value)
        if ctypes.windll.secur32.GetUserNameExW(3, buf, ctypes.byref(size)) and buf.value.strip():  # NameDisplay
            return buf.value.split()[0]
        return os.environ.get("USERNAME", "")
    import pwd
    try:
        p = pwd.getpwuid(os.getuid())
        return (p.pw_gecos or "").split(",")[0].split(" ")[0].strip() or p.pw_name
    except (KeyError, OSError):
        return os.environ.get("USER", "")


def link(dest: Path, source: Path):
    """Make `dest` the same thing as `source`. Windows needs special rights for symlinks: folders become
    junctions there, files hard links."""
    if not WINDOWS:
        dest.symlink_to(source)
    elif source.is_dir():
        import _winapi
        _winapi.CreateJunction(str(source), str(dest))
    else:
        os.link(source, dest)


def open_target(target: str, env: dict | None = None):
    """Open a file, folder or link with the user's own program for it."""
    if WINDOWS:
        try:
            os.startfile(target)                    # noqa: S606
        except OSError as e:
            if getattr(e, "winerror", 0) != 1155:   # no program for it, or the one Windows remembers is gone
                raise
            player = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Windows Media Player/wmplayer.exe"
            if (mimetypes.guess_type(target)[0] or "").startswith(("audio/", "video/")) and player.is_file():
                subprocess.Popen([str(player), target])
            else:
                os.startfile(target, "openas")      # noqa: S606  Windows asks which one, and remembers it
    else:
        subprocess.Popen(["xdg-open", target], env=env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _short_name(name: str) -> str | None:
    """The program Windows itself starts for a short name like "chrome" (its App Paths list)."""
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            exe = winreg.QueryValueEx(winreg.OpenKey(
                root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{name.lower().removesuffix('.exe')}.exe"), "")[0]
        except OSError:
            continue
        exe = os.path.expandvars(exe).strip('"')
        if os.path.isfile(exe):
            return exe
    return None


def launch(argv: list[str], env: dict | None = None):
    """Start a program by name or path and let it be. On Windows also anything the Start menu knows."""
    if not WINDOWS:
        subprocess.Popen(argv, env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    exe = shutil.which(argv[0])
    if not (exe and exe.lower().endswith((".exe", ".com"))):
        from martin.command_catalog import applications, normalize
        want = normalize(" ".join(argv))
        apps = {normalize(a["title"]): a for a in reversed(applications())}
        exe = None if want in apps else _short_name(argv[0])
        if not exe:
            near = [want] if want in apps else [t for t in apps if want and t.startswith(want)]
            if not near:
                raise FileNotFoundError(f"no program called {argv[0]!r}")
            if len(near) > 1:       # "windows firewall" must not pick "Windows Firewall Off" by itself
                raise FileNotFoundError(f"{' '.join(argv)!r} could be: " + ", ".join(apps[t]["title"] for t in sorted(near)[:8]))
            os.startfile(apps[near[0]]["action"])   # noqa: S606
            return
    subprocess.Popen([exe, *argv[1:]], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=0x8 | 0x200)          # detached, own group


def file_path(quoted: str) -> str:
    """The path part of a file:// link as a path of this system (Windows writes C:\\x as /C:/x)."""
    if WINDOWS:
        from urllib.request import url2pathname
        return url2pathname(quoted)
    from urllib.parse import unquote
    return unquote(quoted, errors="strict")


def com():
    """COM for this thread, whichever way it was set up before."""
    import pythoncom
    try:
        pythoncom.CoInitialize()
    except pythoncom.com_error:                     # already there, in the other mode; that works too
        pass


def idle() -> float:
    """Seconds since anybody touched the mouse or the keyboard."""
    if not WINDOWS:
        return 0.0
    import ctypes
    b = (ctypes.c_uint * 2)(8, 0)
    ctypes.windll.user32.GetLastInputInfo(b)
    return ((ctypes.windll.kernel32.GetTickCount() - b[1]) & 0xFFFFFFFF) / 1000


def copy_text(text: str):
    if WINDOWS:
        from martin.host import desktop
        desktop.write_clipboard(text)
    else:
        subprocess.run(["wl-copy", "--", text], timeout=3)


def shell(command: str, login: bool = False) -> list[str]:
    """argv for a bash command line. On Windows that is Git's bash, never WSL's of the same name."""
    flag = "-lc" if login else "-c"
    if not WINDOWS:
        return ["bash", flag, command]
    git = shutil.which("git")
    for up in Path(git).resolve().parents if git else ():
        if (up / "bin/bash.exe").exists() and (up / "usr").is_dir():
            return [str(up / "bin/bash.exe"), flag, command]
    raise FileNotFoundError("Git Bash isn't installed")


# What MARTIN calls the machine it runs on, in the quick lane's prompt.
MACHINE = "this PC (Windows 11, with the Smooth desktop bar)" if WINDOWS else "this laptop (Omarchy Linux, KDE Plasma)"

# Background jobs run below normal so the voice loop always wins the processor (`nice` does it on Linux).
LOW_PRIORITY = 0x4000 if WINDOWS else 0

# Any web page can open a socket to this machine, and `launch` runs programs. Browsers always say where a page
# came from, MARTIN's own clients never do: so whoever names an origin is turned away.
WS_GUARD = {"origins": [None]} if WINDOWS else {}

CLAUDE_SETTINGS = Path.home() / ".config/martin/claude-settings.json"


MCP_CONFIG = Path.home() / ".config/martin/mcp.json"
MCP_LOCAL = {"argus"}           # these answer from this PC; everything else is outside text (taint.py)
SKILLS = Path(__file__).resolve().parents[2] / "skills/windows"


def claude_tools() -> list[str]:
    """Arguments that give a Claude session MARTIN's MCP servers and skills, on Windows.

    All free and without an account. The file is written once and is the user's from then on: whatever they
    add or remove stays that way."""
    if not WINDOWS:
        return []
    import json
    if not MCP_CONFIG.exists():
        servers = {"learn": {"type": "http", "url": "https://learn.microsoft.com/api/mcp"},
                   "deepwiki": {"type": "http", "url": "https://mcp.deepwiki.com/mcp"},
                   "context7": {"type": "http", "url": "https://mcp.context7.com/mcp"}}
        argus = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Argus/argus.exe"
        if argus.exists():
            servers["argus"] = {"command": argus.as_posix(), "args": ["--mcp"]}
        MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        MCP_CONFIG.write_text(json.dumps({"mcpServers": servers}, indent=1))
    try:                                            # Claude won't start at all with a file it can't read
        good = isinstance(json.loads(MCP_CONFIG.read_text())["mcpServers"], dict)
    except (OSError, ValueError, KeyError, TypeError):
        good = False
        print(f"{MCP_CONFIG} isn't valid, so MARTIN starts without its servers", flush=True)
    return (["--mcp-config", str(MCP_CONFIG)] if good else []) + ["--plugin-dir", str(SKILLS)]


def claude_settings() -> list[str]:
    """Arguments that give a Claude session MARTIN's gate, on Windows.

    On Linux ~/Martin/.claude/settings.json does it. That file travels with the user's data and names paths of
    the laptop it came from, so here the daemon writes its own and hands it to every session it starts."""
    if not WINDOWS:
        return []
    import json
    from martin import guardrails
    shells = "Bash|PowerShell|Monitor"
    try:
        closed = guardrails.deny_rules()
        folders = any(r["scope"] in ("folder", "tool") for r in guardrails.rules())
    except (OSError, ValueError):                   # unreadable limits: the gate refuses everything until that is put right
        closed, folders = [], True
    settings = {
        "hooks": {"PreToolUse": [
            {"matcher": "*" if folders else f"{shells}|mcp__.*",
             "hooks": [{"type": "command", "command": martin_hook("gate-hook"), "timeout": 75}]},
            {"matcher": f"{shells}|Write|Edit|MultiEdit|NotebookEdit",
             "hooks": [{"type": "command", "command": martin_hook("checkpoint-hook"), "timeout": 20}]}]},
        "permissions": {"allow": [f"{tool}({name}:*)" for tool in ("Bash", "PowerShell")
                                  for name in ("martin", "martin-web", "martin-ui")], **({"deny": closed} if closed else {})}}
    text = json.dumps(settings, indent=1)
    try:
        same = CLAUDE_SETTINGS.read_text() == text
    except OSError:
        same = False
    if not same:
        CLAUDE_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        CLAUDE_SETTINGS.write_text(text)
    return ["--settings", str(CLAUDE_SETTINGS)]
