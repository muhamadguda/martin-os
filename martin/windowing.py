"""Windows on the screen: groups you can save and bring back, a clear desk, a map, and apps that slide out from the edge.

  martin windows save "<name>"          remember what is open and where
  martin windows restore "<name>"       bring it back: opens what is missing, puts everything in its place
  martin windows clear | back           an empty desk, and everything as it was
  martin windows map                    every window on every screen
  martin windows slide "<app>" left|right|off     it hides behind the edge and comes out when the pointer touches it
  martin windows list | rm "<name>"

Every set of screens you use is remembered on its own: plug in a monitor, and the windows go back to where they were with it.
Nothing is ever closed by restoring. A window of a program running as administrator can't be moved (Windows forbids it).
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import sys
import threading
import time
from ctypes import wintypes
from difflib import SequenceMatcher
from pathlib import Path

FILE = Path.home() / ".local/share/martin/windows.json"
_lock = threading.RLock()
user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
SKIP = {"smooth", "textinputhost", "shellexperiencehost", "searchhost", "startmenuexperiencehost", "lockapp"}


class PLACEMENT(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("show", wintypes.UINT), ("min", wintypes.POINT), ("max", wintypes.POINT), ("normal", wintypes.RECT)]


class MONITOR(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("all", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD), ("name", wintypes.WCHAR * 32)]


if user32:
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.GetWindowPlacement.argtypes = user32.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(PLACEMENT)]
    user32.MonitorFromWindow.argtypes, user32.MonitorFromWindow.restype = [wintypes.HWND, wintypes.DWORD], wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITOR)]
    user32.SetThreadDpiAwarenessContext.argtypes, user32.SetThreadDpiAwarenessContext.restype = [ctypes.c_void_p], ctypes.c_void_p
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    for _f in ("IsWindow", "IsIconic", "IsWindowVisible"):
        getattr(user32, _f).argtypes = [wintypes.HWND]
    user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]


class pixels:
    """Real pixels in this thread, whatever the rest of the program sees."""
    def __enter__(self):
        self.old = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))

    def __exit__(self, *_):
        if self.old:
            user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(self.old))


def _read() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(f):
    with _lock:
        d = _read()
        f(d)
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(FILE)


# ---- looking ----------------------------------------------------------------------------------------------------
def screens() -> list[dict]:
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    def each(h, *_):
        i = MONITOR(size=ctypes.sizeof(MONITOR))
        user32.GetMonitorInfoW(h, ctypes.byref(i))
        r = lambda x: [x.left, x.top, x.right, x.bottom]
        out.append({"h": h, "name": i.name, "all": r(i.all), "work": r(i.work), "main": bool(i.flags & 1)})
        return True
    with pixels():
        user32.EnumDisplayMonitors(None, None, each, 0)
    return sorted(out, key=lambda s: (not s["main"], s["all"]))


def setup_key(sc=None) -> str:
    return "|".join(f"{s['all'][2] - s['all'][0]}x{s['all'][3] - s['all'][1]}@{s['all'][0]},{s['all'][1]}" for s in (sc or screens()))


def look() -> list[dict]:
    """The windows a person sees, front one first, with where they are."""
    from martin.host import desktop, supervise
    own, out = supervise.daemon_process(), []
    cloaked = wintypes.DWORD()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        if user32.IsWindowVisible(h) and not user32.GetWindowLongW(h, -20) & 0x80 and not user32.GetWindow(h, 4):     # no tool windows or dialogs
            ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 14, ctypes.byref(cloaked), 4)
            w = None if cloaked.value else desktop.window_info(h)
            if w and w["title"] and w["title"] != "Program Manager" and w["exe"].lower() not in SKIP and not (own and w["pid"] == own.pid):
                p = PLACEMENT(length=ctypes.sizeof(PLACEMENT))
                user32.GetWindowPlacement(h, ctypes.byref(p))
                n = p.normal
                out.append(dict(w, show={2: "min", 3: "max"}.get(p.show, "normal"), at=[n.left, n.top, n.right, n.bottom], screen=user32.MonitorFromWindow(h, 2)))
        return True
    with pixels():
        user32.EnumWindows(each, 0)
    return out


def _path(pid: int) -> str:
    import psutil
    try:
        return psutil.Process(pid).exe()
    except (psutil.Error, OSError):
        return ""


def _folders() -> dict[int, str]:
    """window -> the folder an Explorer window shows"""
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        from urllib.request import url2pathname
        return {int(w.HWND): url2pathname(w.LocationURL.removeprefix("file:///")) for w in win32com.client.Dispatch("Shell.Application").Windows() if str(w.LocationURL).startswith("file:///")}
    except Exception:
        return {}


def picture() -> list[dict]:
    """What to remember of every window. Titles of private windows are not kept."""
    folders = _folders()
    return [{"exe": w["exe"], "app": w["app"], "path": _path(w["pid"]), "title": "" if w["hidden"] else w["title"][:160], "show": w["show"], "at": w["at"],
             **({"folder": folders[w["id"]]} if w["id"] in folders else {})} for w in look()]


# ---- putting things back ----------------------------------------------------------------------------------------
def place(h: int, at, show: str):
    p = PLACEMENT(length=ctypes.sizeof(PLACEMENT), flags=4, show={"min": 7, "max": 3}.get(show, 4), normal=wintypes.RECT(*_visible(at)))      # never takes the focus, except to maximise
    with pixels():
        user32.SetWindowPlacement(h, ctypes.byref(p))


def _visible(at):
    """The same place, moved onto a screen that exists when its own is gone."""
    l, t, r, b = at
    sc = screens()
    if not sc or any(l < s["work"][2] - 60 and r > s["work"][0] + 60 and t < s["work"][3] - 40 and t >= s["work"][1] - 40 for s in sc):
        return at
    a, y, c, d = sc[0]["work"]
    w, h = min(r - l, c - a), min(b - t, d - y)
    return [a + (c - a - w) // 2, y + (d - y - h) // 2, a + (c - a + w) // 2, y + (d - y + h) // 2]


def pair(saved: list[dict], now: list[dict]) -> list[tuple[dict, dict | None]]:
    """Each remembered window with the open one that fits it best; an open window is used once."""
    left, out = list(now), {}
    scored = sorted(((SequenceMatcher(None, s["title"], w["title"]).ratio(), i, w["id"]) for i, s in enumerate(saved) for w in now if w["exe"].lower() == s["exe"].lower()), key=lambda x: -x[0])
    for _, i, h in scored:
        w = next((w for w in left if w["id"] == h), None)
        if w and i not in out:
            out[i] = w
            left.remove(w)
    return [(s, out.get(i)) for i, s in enumerate(saved)]


def put(saved: list[dict], open_missing: bool = True, wait: float = 12) -> str:
    from martin import guardrails, host
    missing = []
    for s, w in reversed(pair(saved, look())):       # the front one last
        if w:
            place(w["id"], s["at"], s["show"])
        else:
            missing.append(s)
    if not (open_missing and missing):
        return f"{len(saved) - len(missing)} windows in place"
    started, cant = set(), []
    for s in missing:
        lvl, _ = guardrails.level("app", s["app"], s["exe"])
        try:
            if lvl in ("never", "ask"):
                raise OSError("your limits say no")
            if s.get("folder"):
                if not Path(s["folder"]).is_dir():
                    raise OSError("folder gone")
                host.open_target(s["folder"])
            elif s["path"].lower() not in started:   # one start brings all windows of most programs
                if "windowsapps" in s["path"].lower():
                    host.launch(s["app"].split())
                else:
                    os.startfile(s["path"])
                started.add(s["path"].lower())
        except (OSError, ValueError):
            cant.append(s["app"])
    end = time.monotonic() + wait
    todo = [s for s in missing if s["app"] not in cant]
    while todo and time.monotonic() < end:
        time.sleep(0.6)
        taken = {w["id"] for s, w in pair([x for x in saved if x not in todo], look()) if w}
        for s, w in pair(todo, [w for w in look() if w["id"] not in taken]):
            if w:
                place(w["id"], s["at"], s["show"])
                todo.remove(s)
    lost = cant + [s["app"] for s in todo]
    return f"{len(saved) - len(lost)} windows in place" + (f"; couldn't bring back {', '.join(dict.fromkeys(lost))}" if lost else "")


def save(name: str) -> str:
    name = " ".join(name.split())[:50]
    if not name:
        raise ValueError("What should I call this group?")
    pic = picture()
    if not pic:
        raise ValueError("There are no windows open.")
    _write(lambda d: d.setdefault("groups", {}).__setitem__(name, {"windows": pic, "at": time.time()}))
    return f"Saved {len(pic)} windows as {name}."


def find(name: str) -> str:
    groups, n = _read().get("groups", {}), name.strip().lower()
    hits = [k for k in groups if k.lower() == n] or [k for k in groups if n and n in k.lower()]
    if len(hits) != 1:
        raise ValueError("I have no group of windows like that." if not hits else "More than one group matches: " + ", ".join(hits) + ".")
    return hits[0]


def restore(name: str) -> str:
    k = find(name)
    return f"{k}: {put(_read()['groups'][k]['windows'])}."


def clear() -> str:
    ws = [w for w in look() if w["show"] != "min"]
    if not ws:
        raise ValueError("The desk is clear already.")
    _write(lambda d: d.update(desk=[{"id": w["id"], "exe": w["exe"], "title": w["title"], "show": w["show"], "at": w["at"]} for w in ws]))
    for w in ws:
        user32.ShowWindowAsync(w["id"], 7)
    return f"Cleared {len(ws)} windows. Say \"bring it back\" for all of them."


def back() -> str:
    desk = _read().get("desk") or []
    if not desk:
        raise ValueError("There is nothing to bring back.")
    now, n = {w["id"]: w for w in look()}, 0
    for w in reversed(desk):
        if w["id"] in now and now[w["id"]]["exe"] == w["exe"]:
            place(w["id"], w["at"], w["show"])
            n += 1
    _write(lambda d: d.pop("desk", None))
    return f"{n} windows are back."


def close_app(name: str) -> bool:
    """Ask its windows to close, as the X does. The app may still ask about unsaved work."""
    n = name.lower()
    hits = [w for w in look() if n in (w["exe"].lower(), w["app"].lower())] or [w for w in look() if n in w["app"].lower()]
    for w in hits:
        user32.PostMessageW(w["id"], 0x10, 0, 0)
    return bool(hits)


# ---- remembered screens -------------------------------------------------------------------------------------------
_last = {"key": "", "since": 0.0}


def follow_screens():
    """Once a minute: learn where things are with these screens; when the screens change, put them back."""
    key = setup_key()
    if not key:
        return
    if _last["key"] and key != _last["key"]:
        known = _read().get("setups", {}).get(key)
        _last.update(key=key, since=time.time())
        if known:
            time.sleep(2)                            # Windows moves things around itself first
            put(known["windows"], open_missing=False)
            return
    _last["key"] = key
    if time.time() - _last["since"] > 90 and not _read().get("desk"):
        pic = picture()
        if pic:
            def keep(d):
                s = d.setdefault("setups", {})
                s[key] = {"windows": pic, "at": time.time()}
                for k in sorted(s, key=lambda k: -s[k]["at"])[8:]:
                    del s[k]
            _write(keep)


# ---- out of the edge ------------------------------------------------------------------------------------------------
_edge: threading.Thread | None = None


def _spots(app: dict):
    """(hidden, shown) rectangles of a sliding app, on the main screen."""
    l, t, r, b = screens()[0]["work"]
    w = min(app.get("width", 480), (r - l) * 2 // 3)
    return ([l - w + 2, t, l + 2, b], [l, t, l + w, b]) if app["side"] == "left" else ([r - 2, t, r + w - 2, b], [r - w, t, r, b])


def _move(h, a, b, ms=190):
    start = time.perf_counter()
    while True:
        k = min(1.0, (time.perf_counter() - start) * 1000 / ms)
        e = 1 - (1 - k) ** 3
        x = [round(p + (q - p) * e) for p, q in zip(a, b)]
        user32.SetWindowPos(h, wintypes.HWND(-1), x[0], x[1], x[2] - x[0], x[3] - x[1], 0x10 | 0x4000)
        if k >= 1:
            return
        time.sleep(0.008)


def _watch_edge():
    out: dict[int, bool] = {}
    pt = wintypes.POINT()
    with pixels():
        while True:
            apps = _read().get("slide", {})
            if not apps:
                return
            user32.GetCursorPos(ctypes.byref(pt))
            for h_, app in apps.items():
                h = int(h_)
                if not user32.IsWindow(h):
                    _write(lambda d, h_=h_: d.get("slide", {}).pop(h_, None))
                    continue
                if user32.IsIconic(h):
                    continue
                hidden, shown = _spots(app)
                at_edge = shown[1] <= pt.y < shown[3] and (pt.x <= shown[0] + 1 if app["side"] == "left" else pt.x >= shown[2] - 2)
                inside = shown[0] - 24 <= pt.x < shown[2] + 24 and shown[1] <= pt.y < shown[3]
                if not out.get(h) and at_edge:
                    _move(h, hidden, shown)
                    out[h] = True
                elif out.get(h, True) and not inside:
                    _move(h, shown, hidden)
                    out[h] = False
            time.sleep(0.05 if any(out.values()) else 0.09)


def slide(name: str, side: str) -> str:
    n = name.lower()
    hit = next((w for w in look() if n in (w["exe"].lower(), w["app"].lower()) or n in w["app"].lower() or n in w["title"].lower()), None)
    parked = _read().get("slide", {})
    if side == "off":
        k = next((k for k, a in parked.items() if n in a["app"].lower()), None)
        if not k:
            raise ValueError("That app isn't at the edge.")
        _write(lambda d: d["slide"].pop(k))
        _release(int(k), parked[k])
        return f"{parked[k]['app']} is a normal window again."
    if side not in ("left", "right"):
        raise ValueError("It can slide out from the left or the right.")
    if not hit:
        raise ValueError("That app has no window open.")
    others = [a["app"] for k, a in parked.items() if a["side"] == side and k != str(hit["id"])]
    if others:
        raise ValueError(f"{others[0]} is at the {side} edge already.")
    _write(lambda d: d.setdefault("slide", {}).__setitem__(str(hit["id"]), {"app": hit["app"], "side": side, "at": hit["at"], "show": hit["show"], "width": max(360, min(720, hit["at"][2] - hit["at"][0]))}))
    if hit["show"] != "normal":
        user32.ShowWindowAsync(hit["id"], 9)
    watch_edges()
    return f"{hit['app']} waits behind the {side} edge. Touch it with the pointer."


def _release(h: int, app: dict):
    if user32.IsWindow(h):
        user32.SetWindowPos(h, wintypes.HWND(-2), 0, 0, 0, 0, 0x13)
        place(h, app["at"], app["show"] if app["show"] != "min" else "normal")


def release_all():
    """At the end of MARTIN: nothing may stay out of reach behind an edge."""
    for k, a in _read().get("slide", {}).items():
        _release(int(k), a)
    if _read().get("slide"):
        _write(lambda d: d.pop("slide", None))


def watch_edges():
    global _edge
    if _read().get("slide") and not (_edge and _edge.is_alive()):
        _edge = threading.Thread(target=_watch_edge, daemon=True, name="edge")
        _edge.start()


def start(m):
    """With the daemon. Anything left behind an edge by a crash comes out first."""
    import atexit
    release_all()
    atexit.register(release_all)


# ---- MARTIN ------------------------------------------------------------------------------------------------------------
def tick(m):
    if os.name == "nt":
        from martin.host import desktop
        if not desktop.session_locked():
            follow_screens()
            watch_edges()


INTENTS = [(re.compile(r"^(clear|clean) (my |the )?(desk|desktop|screen)$|^(hide|minimi[sz]e) (all|every) ?(windows|thing)$"), clear),
           (re.compile(r"^(bring|put) (it|them|everything|all|my windows|the windows) (all )?back$|^restore (my|the|all) windows$"), back)]


def intent(m, text):
    t = " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split()).removeprefix("martin ").removesuffix(" please")
    for pattern, f in INTENTS:
        if pattern.match(t):
            try:
                return f()
            except ValueError as e:
                return str(e)
    return None


def page(m):
    d, rows = _read(), []
    rows.append({"id": "desk", "group": "Desk", "glyph": "screen", "title": "Clear desk", "text": "Everything out of the way, and back as it was", "on": bool(d.get("desk"))})
    for k, g in sorted(d.get("groups", {}).items(), key=lambda kv: -kv[1]["at"]):
        rows.append({"id": "g:" + k, "group": "Saved groups", "glyph": "window", "title": k, "text": ", ".join(dict.fromkeys(w["app"] for w in g["windows"])), "at": g["at"],
                     "actions": [{"id": "restore", "label": "Bring back"}, {"id": "rm", "label": "Remove", "sure": True}]})
    for k, a in d.get("slide", {}).items():
        rows.append({"id": "s:" + k, "group": "Behind the edge", "glyph": "window", "title": a["app"], "text": f"Slides out from the {a['side']}", "actions": [{"id": "off", "label": "Normal again"}]})
    sc = screens()
    for w in look():
        if str(w["id"]) in d.get("slide", {}):
            continue
        i = next((i for i, s in enumerate(sc) if s["h"] == w["screen"]), 0)
        rows.append({"id": f"w:{w['id']}", "group": f"Screen {i + 1}" if len(sc) > 1 else "Open now", "glyph": "app", "title": w["app"], "text": "Private window" if w["hidden"] else w["title"],
                     "actions": [{"id": "front", "label": "Show"}, {"id": "left", "label": "To the edge"}]})
    order = {g: i for i, g in enumerate(dict.fromkeys(r["group"] for r in rows))}
    rows.sort(key=lambda r: order[r["group"]])
    return {"title": "Windows", "glyph": "window", "text": f"{len(look())} open, {len(d.get('groups', {}))} saved groups", "rows": rows, "ask": "Name for what is open now"}


def press(m, row, action):
    kind, _, key = row.partition(":")
    if kind == "desk":
        return back() if _read().get("desk") else clear()
    if kind == "g":
        if action == "restore":
            return restore(key)
        _write(lambda d: d.get("groups", {}).pop(key, None))
        return f"Removed the group {key}. The windows stay."
    if kind == "s":
        a = _read().get("slide", {}).get(key)
        if not a:
            raise ValueError("It isn't at the edge any more.")
        return slide(a["app"], "off")
    h = int(key)
    w = next((w for w in look() if w["id"] == h), None)
    if not w:
        raise ValueError("That window is closed.")
    if action == "left":
        return slide(w["app"], "left")
    from martin import uia
    try:
        uia.focus({"id": h, "w": 0})
    except SystemExit:
        raise ValueError("Windows didn't let it come to the front.")
    return ""


def say(m, text):
    return save(text)


def show_map() -> str:
    sc = screens()
    out = []
    for i, s in enumerate(sc, 1):
        out.append(f"Screen {i} ({s['all'][2] - s['all'][0]}x{s['all'][3] - s['all'][1]}{', main' if s['main'] else ''})")
        out += [f"  {w['app']}: {'private window' if w['hidden'] else w['title']}" + ("" if w["show"] == "normal" else f" [{w['show']}]") for w in look() if w["screen"] == s["h"]]
    return "\n".join(out)


def call(m, cmd):
    act, name = cmd.get("action"), str(cmd.get("text", ""))
    return {"clear": clear, "back": back}[act]() if act in ("clear", "back") else slide(name, str(cmd.get("side"))) if act == "slide" else restore(name) if act == "restore" else save(name)


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if act == "map":
            print(show_map())
        elif act == "list":
            print("\n".join(f"{k}: {', '.join(dict.fromkeys(w['app'] for w in g['windows']))}" for k, g in _read().get("groups", {}).items()) or "No saved groups yet.")
        elif act == "rm" and rest:
            print(press(None, "g:" + find(" ".join(rest)), "rm"))
        elif act == "slide" and len(rest) > 1:
            return abilities.ask_cli("windows", action="slide", text=" ".join(rest[:-1]), side=rest[-1])
        elif act in ("clear", "back") or act in ("save", "restore") and rest:
            return abilities.ask_cli("windows", 45, action=act, text=" ".join(rest))
        else:
            print(__doc__.strip())
            return 2
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0
