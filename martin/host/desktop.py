"""The Windows desktop, for the modules that ask KDE or Hyprland on Linux: sound volume, media, brightness,
the clipboard, the window in front, the lock, notifications, and the machine's own readings.

Only imported on Windows. Everything answers None, "" or False when Windows can't say, and never raises for a
missing device: a request to MARTIN must not fail because a speaker is unplugged.
"""

from __future__ import annotations

import asyncio
import ctypes
import os
import re
import subprocess
import threading
import time
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)

user32.GetForegroundWindow.restype = wintypes.HWND
user32.FindWindowW.argtypes, user32.FindWindowW.restype = [wintypes.LPCWSTR, wintypes.LPCWSTR], wintypes.HWND
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
wtsapi32.WTSQuerySessionInformationW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_int,
                                                 ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
wtsapi32.WTSFreeMemory.argtypes = [ctypes.c_void_p]


def _quiet(default=None):
    """Turn "that device isn't there" into `default`, with a line in the log when the reason is new."""
    def wrap(f):
        said = []

        def run(*a, **k):
            try:
                return f(*a, **k)
            except Exception as e:
                if said != [repr(e)]:
                    said[:] = [repr(e)]
                    print(f"desktop: {f.__name__}: {e!r}", flush=True)
                return default
        run.__name__, run.__doc__ = f.__name__, f.__doc__
        return run
    return wrap


# ---- volume -----------------------------------------------------------------------------------
def _speaker():
    import comtypes
    from pycaw.pycaw import AudioUtilities
    comtypes.CoInitialize()                         # each request runs on its own thread
    return AudioUtilities.GetSpeakers().EndpointVolume


@_quiet()
def volume() -> int | None:
    return round(_speaker().GetMasterVolumeLevelScalar() * 100)


@_quiet(False)
def set_volume(percent: int) -> bool:
    _speaker().SetMasterVolumeLevelScalar(max(0, min(100, percent)) / 100, None)
    return True


def step_volume(by: int) -> bool:
    now = volume()
    return now is not None and set_volume(now + by)


@_quiet(False)
def set_mute(on: bool) -> bool:
    _speaker().SetMute(int(on), None)
    return True


# ---- media ------------------------------------------------------------------------------------
async def _session():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    return (await Manager.request_async()).get_current_session()


@_quiet(False)
def media(action: str) -> bool:
    """play, pause, next or previous, on whichever player Windows' own media keys would reach."""
    from martin import hush
    hush.asked(action)
    async def go():
        s = await _session()
        if not s:
            return False
        return await {"play": s.try_play_async, "pause": s.try_pause_async, "next": s.try_skip_next_async,
                      "previous": s.try_skip_previous_async}[action]()
    return bool(asyncio.run(go()))


@_quiet({})
def now_playing() -> dict | None:
    """{"playing", "title", "artist"} of the current player, None when there is none, {} when Windows won't say."""
    async def go():
        s = await _session()
        if not s:
            return None
        p = await s.try_get_media_properties_async()
        return {"playing": s.get_playback_info().playback_status == 4, "title": p.title, "artist": p.artist}
    return asyncio.run(go())


# ---- brightness (laptop panels only) ------------------------------------------------------------
def _panels():
    """(brightness now, the panels' controls)."""
    import comtypes
    import win32com.client
    comtypes.CoInitialize()
    wmi = win32com.client.GetObject("winmgmts:root\\wmi")
    now = [m.CurrentBrightness for m in wmi.ExecQuery("SELECT * FROM WmiMonitorBrightness")]
    return now[0], list(wmi.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"))


@_quiet(False)
def set_brightness(percent: int) -> bool:
    _now, panels = _panels()
    for p in panels:
        p.WmiSetBrightness(0, max(1, min(100, percent)))
    return bool(panels)


@_quiet(False)
def step_brightness(by: int) -> bool:
    return set_brightness(_panels()[0] + by)


# ---- the window in front -----------------------------------------------------------------------
def front_window() -> dict | None:
    h = user32.GetForegroundWindow()
    return window_info(h) if h else None


def window_info(h: int) -> dict | None:
    """{"id", "pid", "title", "exe", "app", "hidden"}; `hidden` when it keeps itself out of screenshots."""
    title = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(h, title, 512)
    pid, affinity = wintypes.DWORD(0), wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    user32.GetWindowDisplayAffinity(h, ctypes.byref(affinity))
    import psutil
    try:
        path = Path(psutil.Process(pid.value).exe())
    except (psutil.Error, OSError):
        return None
    return {"id": h, "pid": pid.value, "title": title.value, "exe": path.stem, "app": _app_name(path), "hidden": bool(affinity.value)}


_names: dict[Path, str] = {}


def _app_name(exe: Path) -> str:
    """What the program calls itself: "Firefox", not "firefox.exe"."""
    if exe not in _names:
        name = ""
        try:
            import win32api
            lang, page = win32api.GetFileVersionInfo(str(exe), "\\VarFileInfo\\Translation")[0]
            name = win32api.GetFileVersionInfo(str(exe), f"\\StringFileInfo\\{lang:04x}{page:04x}\\FileDescription") or ""
        except Exception:                           # plenty of programs carry no version block
            pass
        _names[exe] = name.strip() or exe.stem.replace("-", " ").title()
    return _names[exe]


# ---- the clipboard ----------------------------------------------------------------------------
# A password manager marks what it copies with one of these.
_SECRET_FORMATS = ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")


def clipboard_stamp() -> int:
    """Changes whenever anything is copied; reading it doesn't touch the clipboard."""
    return user32.GetClipboardSequenceNumber()


def _open_clipboard():
    import win32clipboard as cb
    for _ in range(10):                             # another program may hold it for a moment
        try:
            cb.OpenClipboard()
            return cb
        except Exception:
            time.sleep(0.03)
    raise OSError("the clipboard is busy")


def read_clipboard() -> tuple[str | None, bool]:
    """(its text or None, whether its owner marked it secret). Secret text is never read."""
    cb = _open_clipboard()
    try:
        if any(cb.IsClipboardFormatAvailable(cb.RegisterClipboardFormat(f)) for f in _SECRET_FORMATS):
            return None, True
        history = cb.RegisterClipboardFormat("CanIncludeInClipboardHistory")
        if cb.IsClipboardFormatAvailable(history) and not any(cb.GetClipboardData(history)):
            return None, True
        if not cb.IsClipboardFormatAvailable(cb.CF_UNICODETEXT):
            return None, False
        return cb.GetClipboardData(cb.CF_UNICODETEXT).replace("\r\n", "\n"), False
    finally:
        cb.CloseClipboard()


def write_clipboard(text: str):
    cb = _open_clipboard()
    try:
        cb.EmptyClipboard()
        cb.SetClipboardText(text, cb.CF_UNICODETEXT)
    finally:
        cb.CloseClipboard()


# ---- the lock ---------------------------------------------------------------------------------
SMOOTH = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Smooth/smooth.exe"


def curtain() -> bool:
    """Smooth's lock curtain is down. Every way out of it locks Windows, so it counts as locked."""
    return bool(user32.FindWindowW("SmoothStage", "MARTIN curtain"))


def locked() -> bool:
    return curtain() or session_locked()


def session_locked() -> bool:
    data, size = ctypes.c_void_p(), wintypes.DWORD()
    # The current session's WTSSessionInfoEx. Flags: 0 locked, 1 unlocked, -1 not known.
    if not wtsapi32.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(data), ctypes.byref(size)):
        return False
    try:
        # WTSINFOEXW: Level, padding to 8 bytes, then SessionId, SessionState, SessionFlags.
        return ctypes.c_int32.from_address(data.value + 16).value == 0
    finally:
        wtsapi32.WTSFreeMemory(data)


def lock():
    """With Smooth's curtain. If it isn't down at once, or can't cover every screen, Windows locks."""
    if user32.GetSystemMetrics(80) == 1 and SMOOTH.is_file():       # SM_CMONITORS
        subprocess.Popen([str(SMOOTH), "--martin", "curtain"], creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(20):
            if curtain():
                return
            time.sleep(0.1)
    user32.LockWorkStation()


# ---- telling and asking -----------------------------------------------------------------------
APP_ID = "MARTIN"


@_quiet(False)
def notify(title: str, body: str) -> bool:
    """A normal Windows notification from "MARTIN"."""
    import winreg
    from xml.sax.saxutils import escape
    from winrt.windows.data.xml.dom import XmlDocument
    from winrt.windows.ui.notifications import ToastNotification, ToastNotificationManager
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}") as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_ID)
    doc = XmlDocument()
    doc.load_xml(f"<toast><visual><binding template='ToastGeneric'><text>{escape(title)}</text>"
                 f"<text>{escape(body)}</text></binding></visual></toast>")
    ToastNotificationManager.create_toast_notifier_with_id(APP_ID).show(ToastNotification(doc))
    return True


def ask(title: str, question: str, seconds: int = 60) -> bool:
    """Yes or No in a small window over everything; "No" is the default and what silence means."""
    YESNO, WARNING, SECOND, FRONT, TOPMOST = 0x4, 0x30, 0x100, 0x10000, 0x40000
    return user32.MessageBoxTimeoutW(None, question, title, YESNO | WARNING | SECOND | FRONT | TOPMOST,
                                     0, seconds * 1000) == 6


# ---- facts ------------------------------------------------------------------------------------
@_quiet("")
def network() -> str:
    """The name of the connection the internet goes through ("" when offline)."""
    from winrt.windows.networking.connectivity import NetworkInformation
    p = NetworkInformation.get_internet_connection_profile()
    return p.profile_name if p else ""


def battery() -> dict | None:
    """{"pct", "status"} in Linux's words: charging, discharging, full."""
    import psutil
    b = psutil.sensors_battery()
    if not b:
        return None
    return {"pct": round(b.percent), "status": "Full" if b.power_plugged and b.percent >= 99 else
            "Charging" if b.power_plugged else "Discharging"}


@_quiet()
def log_errors(hours: float = 1.0) -> list[str] | None:
    """Who wrote errors to Windows' System log lately, newest first."""
    import win32evtlog
    ms = int(hours * 3600_000)
    q = win32evtlog.EvtQuery("System", win32evtlog.EvtQueryChannelPath | win32evtlog.EvtQueryReverseDirection,
                             f"*[System[(Level=1 or Level=2) and TimeCreated[timediff(@SystemTime) <= {ms}]]]")
    out = []
    while rows := win32evtlog.EvtNext(q, 64):
        for e in rows:
            xml = win32evtlog.EvtRender(e, win32evtlog.EvtRenderEventXml)
            m = re.search(r"<Provider Name=['\"]([^'\"]+)", xml)
            out.append(m.group(1) if m else "Windows")
    return out


_cpu_lock = threading.Lock()


def busiest(n: int = 6, wait: float = 0.6) -> list[dict]:
    """[{pid, cpu, mem, name}] by processor use over `wait` seconds; 100 is one whole core."""
    import psutil
    with _cpu_lock:
        procs = [p for p in psutil.process_iter(["name", "memory_percent"]) if p.pid]
        for p in procs:
            try:
                p.cpu_percent(None)
            except psutil.Error:
                pass
        time.sleep(wait)
        rows = []
        for p in procs:
            try:
                rows.append({"pid": p.pid, "cpu": p.cpu_percent(None), "mem": p.info["memory_percent"] or 0.0,
                             "name": (p.info["name"] or "?").removesuffix(".exe")})
            except psutil.Error:
                pass
    return sorted(rows, key=lambda r: -r["cpu"])[:n]


# ---- KDE's global shortcuts by name, as daemon.LOCAL_RULES uses them ------------------------------
def shortcut(name: str) -> bool:
    return {"increase_volume": lambda: step_volume(+5), "decrease_volume": lambda: step_volume(-5),
            "pausemedia": lambda: media("pause"), "playmedia": lambda: media("play"),
            "nextmedia": lambda: media("next"), "previousmedia": lambda: media("previous"),
            "Increase Screen Brightness": lambda: step_brightness(+10),
            "Decrease Screen Brightness": lambda: step_brightness(-10)}[name]()


def start_menu() -> list[tuple[str, str]]:
    """[(name, what to open)] of every program in the Start menu, desktop and Store ones alike."""
    import comtypes
    import win32com.client
    comtypes.CoInitialize()
    folder = win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
    return [(i.Name, "shell:AppsFolder\\" + i.Path) for i in folder.Items()]
