"""A desktop of his own: MARTIN works in programs without touching your pointer, your keyboard or what you see.

  martin hidden open "<app, file or address>"        starts it on the hidden desktop
  martin hidden ui see|tree|find|read|click|set|type|shot …     like martin-ui, over there
  martin hidden list | end                            end closes everything that was started there

Pressing, choosing and filling in work through the controls themselves, as there is no pointer or keyboard over there; a
program that has no readable controls can be looked at (shot) but not used. The same questions before anything risky, and
the same limits. Programs that allow only one copy of themselves open on your own desktop if they are running there already.
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

NAME = "MARTIN"
FILE = Path.home() / ".cache/martin/hidden.json"
user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
if user32:
    user32.CreateDesktopW.restype = user32.OpenDesktopW.restype = user32.GetThreadDesktop.restype = wintypes.HANDLE
    user32.SetThreadDesktop.argtypes = user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    user32.EnumDesktopWindows.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.LPARAM]
_held = None                                         # MARTIN holds the desktop open; without a holder Windows removes it


def hold():
    global _held
    if not _held:
        _held = user32.CreateDesktopW(NAME, None, None, 0, 0x10000000, None)
        if not _held:
            raise ValueError("Windows didn't give me a desktop of my own.")


def enter():
    """This thread works over there from now on. Only for a process that does nothing else."""
    h = user32.OpenDesktopW(NAME, 0, False, 0x10000000)
    if not h or not user32.SetThreadDesktop(h):
        raise ValueError("Nothing is open on the hidden desktop.")


def started() -> list[dict]:
    """What was started there and still runs."""
    import psutil
    try:
        rows = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for r in rows:
        try:
            if abs(psutil.Process(r["pid"]).create_time() - r["born"]) < 0.01:
                out.append(r)
        except psutil.Error:
            pass
    return out


def _command(target: str) -> list[str]:
    """argv for an app name, a file or an address."""
    from martin import host
    p = Path(target.strip('"')).expanduser()
    chrome = host._short_name("chrome") or host._short_name("msedge")
    if target.startswith(("http://", "https://")):
        # A profile of its own: with the user's, their open Chrome would show the page on their desktop.
        return [chrome, "--no-first-run", "--no-default-browser-check", "--force-renderer-accessibility", f"--user-data-dir={Path.home() / '.cache/martin/hidden-chrome'}", "--new-window", target]
    if p.is_file() and p.suffix.lower() == ".exe":
        return [str(p)]
    if p.is_file():
        import win32api
        try:
            return [win32api.FindExecutable(str(p))[1], str(p)]
        except Exception:
            raise ValueError("No program here opens that file.")
    exe = shutil.which(target) or host._short_name(target)
    if exe:
        return [exe]
    from martin.command_catalog import applications, normalize
    hit = next((a for a in applications() if normalize(a["title"]) == normalize(target)), None)
    if hit and hit["action"].lower().endswith(".lnk"):
        import win32com.client
        host.com()
        s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(hit["action"])
        if s.TargetPath.lower().endswith(".exe"):
            import shlex
            return [s.TargetPath, *shlex.split(s.Arguments, posix=False)]
    raise ValueError(f"I can't start \"{target}\" over there.")


def open_(target: str) -> str:
    import psutil
    import win32con
    import win32process

    from martin import guardrails
    argv = _command(target)
    lvl, what = guardrails.level("app", Path(argv[0]).stem, target)
    if lvl in ("never", "ask"):
        raise ValueError(f"Your limits for {what} don't allow this.")
    hold()
    si = win32process.STARTUPINFO()
    si.lpDesktop = NAME
    si.dwFlags = win32con.STARTF_USESHOWWINDOW
    si.wShowWindow = win32con.SW_SHOWNORMAL
    h, t, pid, _ = win32process.CreateProcess(None, subprocess.list2cmdline(argv), None, None, False, 0, None, str(Path.home()), si)
    born = psutil.Process(pid).create_time()
    h.Close()
    t.Close()
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(started() + [{"pid": pid, "born": born, "what": target}]), encoding="utf-8")
    return f"{target} is open on my own desktop. Look with `martin hidden ui see`."


def end() -> str:
    global _held
    import psutil
    rows, n = started(), 0
    for r in rows:
        try:
            p = psutil.Process(r["pid"])
            for c in [*p.children(recursive=True), p]:
                c.terminate()
            n += 1
        except psutil.Error:
            pass
    FILE.unlink(missing_ok=True)
    if _held:
        user32.CloseDesktop(_held)
        _held = None
    return f"Closed {n} program{'s' if n != 1 else ''} there." if n else "Nothing was open there."


def ui(argv: list[str]) -> int:
    """martin-ui for the hidden desktop: the same code, with what needs a real pointer or keyboard replaced."""
    enter()
    from martin import uia
    uia.CACHE = Path.home() / ".cache/martin/ui-ids-hidden.json"
    uia.ids = uia.Ids()

    def front():
        ws = [w for w in uia.windows() if not w["min"]]
        return ws[0] if ws else None

    def no_pointer(*_a, **_k):
        raise uia.Stop("this control only answers to a real pointer or keyboard, and there is none on the hidden desktop. Try another way: `set`, a menu item, or the keyboard-free command of the app.")

    def text(s):
        w = front()
        if not w:
            raise uia.Stop("no window is open there")
        info = uia.wintypes
        class GUI(ctypes.Structure):
            _fields_ = [("size", info.DWORD), ("flags", info.DWORD), ("active", info.HWND), ("focus", info.HWND), ("a", info.HWND), ("b", info.HWND), ("c", info.HWND), ("caret", info.HWND), ("r", info.RECT)]
        g = GUI(size=ctypes.sizeof(GUI))
        user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(info.HWND(w["id"]), None), ctypes.byref(g))
        for ch in s:
            user32.PostMessageW(info.HWND(g.focus or w["id"]), 0x102, 13 if ch == "\n" else ord(ch), 0)
            time.sleep(0.004)

    def key(combo):
        if combo.lower() not in ("enter", "return"):
            no_pointer()
        text("\n")

    def shot(w, out):
        from PIL import Image
        import win32gui
        import win32ui
        w = w or front()
        if not w:
            raise uia.Stop("no window is open there")
        if uia.SECRET_APPS.search(f"{w['exe']} {w['app']}"):
            raise uia.Stop(f"{w['app']} keeps passwords, so I don't take pictures of it.")
        uia.limited(w)
        l, t, r, b = uia.bounds(w)
        dc = win32ui.CreateDCFromHandle(win32gui.GetWindowDC(w["id"]))
        mem, bmp = dc.CreateCompatibleDC(), win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(dc, r - l, b - t)
        mem.SelectObject(bmp)
        user32.PrintWindow(uia.wintypes.HWND(w["id"]), uia.wintypes.HDC(mem.GetSafeHdc()), 2)
        im = Image.frombuffer("RGB", (r - l, b - t), bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1)
        im.thumbnail((1400, 1400))
        uia.ids.shot = {"at": [l, t], "scale": im.width / (r - l), "size": im.size, "w": w["id"], "bounds": [l, t, r, b], "ts": time.time()}
        f = Path(out or uia.CACHE.with_name(f"shot-hidden-{int(time.time())}.png"))
        im.save(f)
        return f.as_posix()
    uia.front, uia.focus, uia.shot = front, lambda w: None, shot
    uia.send_text, uia.press_keys = text, key
    uia.mouse = uia.pointer = uia.drag = uia.scroll = uia.from_picture = no_pointer      # from_picture: say so before asking anybody
    f = front()
    uia.ids.front = f["id"] if f else None
    uia.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        return uia.main(argv)
    except SystemExit as e:
        print(e.code, file=sys.stderr)
        return 1
    finally:
        uia.ids.save()


def call(m, cmd):
    return end() if cmd.get("action") == "end" else open_(str(cmd.get("text", "")).strip())


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else ""), list(rest[1:])
    if act == "open" and rest:
        return abilities.ask_cli("hidden", action="open", text=" ".join(rest))
    if act == "end":
        return abilities.ask_cli("hidden", action="end")
    if act == "list":
        print("\n".join(r["what"] for r in started()) or "Nothing is open there.")
        return 0
    if act == "ui":                                  # a process of its own: a thread can only change desktops before it does anything else
        return subprocess.run([sys.executable, "-m", "martin.hidden", *rest]).returncode
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    try:
        sys.exit(ui(sys.argv[1:]))
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
