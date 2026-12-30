"""martin-ui for Windows: see and drive the desktop through structure, not pixels.

The same commands as ui.py (KDE, through AT-SPI), over Windows' UI Automation:

  martin-ui see                      open windows, and the controls of the one in front
  martin-ui tree w3|#12 [--max N]    one window or one control's inside
  martin-ui find "Save"              search every window (or: find "Save" w3)
  martin-ui read #2|w3               full text
  martin-ui click|double|right #12   press it (a name works too: click "Save")
  martin-ui click "1" "2" "Multiply"  press several, one after the other
  martin-ui open #7                  open a file or list item
  martin-ui set #9 "text"            fill a field, move a slider
  martin-ui type "hello" | key ctrl+s
  martin-ui focus|close|min|max w3
  martin-ui wait "Settings" [--timeout 8]
  martin-ui do "focus w2" "key ctrl+l" "type example.com" "key enter"
  martin-ui scroll down|up|left|right [clicks] [#12|w3|x,y]

For an app whose controls can't be read (games, canvases, drawings), work from a picture:
  martin-ui shot [w3] [--out file.png]    then look at the file
  martin-ui click|double|right 420,310 ["what it is"]    pixels of the last picture
  martin-ui drag 420,310 700,310

Every action prints what changed. Ids (#12, w3) stay the same between calls while the control exists.
"""

import sys

sys.coinit_flags = 0                                # one COM apartment for all threads (see press)

import contextlib  # noqa: E402
import ctypes  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shlex  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
from ctypes import wintypes  # noqa: E402
from pathlib import Path  # noqa: E402

import comtypes  # noqa: E402
import comtypes.client  # noqa: E402

from martin.gate import RISKY_KEYS, RISKY_PRESS  # noqa: E402
from martin.host import desktop, supervise  # noqa: E402
from martin.screen import SECRET_APPS  # noqa: E402

UIA = comtypes.client.GetModule("UIAutomationCore.dll")
user32 = desktop.user32
CACHE = Path.home() / ".cache/martin/ui-ids.json"
MAX_LINES, MAX_DIFF, MAX_CHILDREN = 160, 40, 40
TERMINALS = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "mintty", "org.wezfurlong.wezterm"}

# UI Automation's control types, by what a person would call them.
ROLES = {50000: "button", 50001: "calendar", 50002: "checkbox", 50003: "combo", 50004: "field", 50005: "link", 50006: "image",
         50007: "item", 50008: "list", 50009: "menu", 50010: "menubar", 50011: "menuitem", 50012: "progress", 50013: "radio",
         50014: "scrollbar", 50015: "slider", 50016: "spin", 50017: "statusbar", 50018: "tabs", 50019: "tab", 50020: "text",
         50021: "toolbar", 50022: "tooltip", 50023: "tree", 50024: "treeitem", 50025: "custom", 50026: "group", 50027: "thumb",
         50028: "grid", 50029: "row", 50030: "document", 50031: "splitbutton", 50032: "window", 50033: "pane", 50034: "header",
         50035: "colheader", 50036: "table", 50037: "titlebar", 50038: "separator"}
LAYOUT = {"custom", "group", "pane", "titlebar", "toolbar", "tabs", "menubar", "header", "list", "tree", "grid", "table", "window"}
SKIP = {"scrollbar", "separator", "thumb", "tooltip"}
P = dict(name=30005, type=30003, help=30013, enabled=30010, offscreen=30022, focused=30008, rect=30001, password=30019,
         value=30045, toggle=30086, selected=30079, expanded=30070, range=30047, hwnd=30020, cls=30012)
INVOKE, VALUE, RANGE, EXPAND, SELECT, TEXT, TOGGLE, LEGACY = 10000, 10002, 10003, 10005, 10010, 10014, 10015, 10018


class Stop(SystemExit):
    """Something didn't work, in words for whoever asked."""


def q(s, n=60):
    s = " ".join((s or "").split())
    return json.dumps(s if len(s) <= n else s[:n - 1] + "…", ensure_ascii=False)


# ---- ids that outlive one call ----------------------------------------------------------------
class Ids:
    def __init__(self):
        try:
            self.map = json.loads(CACHE.read_text())
        except (OSError, ValueError):
            self.map = {}
        self.front = self.map.pop("front", None)    # the window the last answer showed
        self.shot = self.map.pop("shot", None)      # the last picture: where it was taken and how much it was shrunk
        self.map = dict(list(self.map.items())[-6000:])
        self.next = {k: max((v for q_, v in self.map.items() if q_[0] == k), default=0) + 1 for k in "#w"}

    def of(self, kind, key):
        key = kind + key
        if key not in self.map:
            self.map[key] = self.next[kind]
            self.next[kind] += 1
        return self.map[key]

    def key(self, kind, number):
        return next((k[1:] for k, v in self.map.items() if k[0] == kind and v == number), None)

    def save(self):
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({**self.map, "front": self.front, "shot": self.shot}))


ids = Ids()


# ---- windows ----------------------------------------------------------------------------------
def windows():
    """The windows a person sees, front one first. MARTIN's own question boxes aren't among them: only the
    user answers those."""
    found, own = [], supervise.daemon_process()
    cloaked = wintypes.DWORD()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        if user32.IsWindowVisible(h) and not user32.GetWindowLongW(h, -20) & 0x80:          # not a tool window
            ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 14, ctypes.byref(cloaked), 4)
            w = None if cloaked.value else desktop.window_info(h)
            if w and w["title"] and w["title"] != "Program Manager" and not (own and w["pid"] == own.pid):
                found.append(dict(w, w=ids.of("w", str(h)), min=bool(user32.IsIconic(h))))
        return True

    user32.EnumWindows(each, 0)
    return found


def front():
    h = user32.GetForegroundWindow()
    return next((w for w in windows() if w["id"] == h), None)


def expected():
    """The front window, if it's the one the last answer showed. The user may have switched since, and a click by
    name or a keystroke would land in whatever they're doing now."""
    w = front()
    if not w or w["id"] != ids.front:
        raise Stop(f"the window in front is {win_line(w) if w else 'none'}, not the one you last looked at. "
                   "`see`, or focus the one you mean, then try again.")
    return w


def win_line(w, active=None):
    marks = [m for m, on in (("active", active and w["id"] == active["id"]), ("minimized", w["min"])) if on]
    return f"w{w['w']} {w['app']} {q(w['title'], 80)}" + (f" [{', '.join(marks)}]" if marks else "")


def find_window(arg):
    ws = windows()
    if re.fullmatch(r"w\d+", arg):
        hit = [w for w in ws if w["w"] == int(arg[1:])]
    else:
        a = arg.lower()
        hit = [w for w in ws if a in (w["exe"].lower(), w["app"].lower())] or \
              [w for w in ws if a in w["app"].lower() or a in w["title"].lower()]
    if not hit:
        raise Stop(f"no window {arg}. Open: " + "; ".join(win_line(w) for w in ws))
    return hit[0]


def focus(w):
    if user32.IsIconic(w["id"]):
        user32.ShowWindow(w["id"], 9)
    for _ in range(3):
        if user32.GetForegroundWindow() == w["id"]:
            return
        user32.keybd_event(0x12, 0, 0, 0)            # Windows lets a program change the front window
        user32.keybd_event(0x12, 0, 2, 0)            # only right after some input
        user32.SetForegroundWindow(w["id"])
        time.sleep(0.15)
    raise Stop(f"Windows didn't let w{w['w']} come to the front")


# ---- controls ---------------------------------------------------------------------------------
_auto = _cache = None


def automation():
    global _auto, _cache
    if not _auto:
        _auto = comtypes.client.CreateObject(UIA.CUIAutomation8, interface=UIA.IUIAutomation2)
        _auto.ConnectionTimeout = _auto.TransactionTimeout = 4000       # a frozen app must not freeze MARTIN
        _cache = _auto.CreateCacheRequest()
        for p in P.values():
            _cache.AddProperty(p)
        _cache.TreeScope = 7                        # the whole tree in one trip between processes
    return _auto


class Node:
    def __init__(self, el, hwnd, depth):
        get = el.GetCachedPropertyValue
        self.el, self.hwnd, self.depth = el, hwnd, depth
        self.role = ROLES.get(get(P["type"]), "control")
        self.name, self.help = (get(P["name"]) or "").strip(), (get(P["help"]) or "").strip()
        self.password, self.off = bool(get(P["password"])), bool(get(P["offscreen"]))
        self.rect = get(P["rect"]) or (0, 0, 0, 0)  # x, y, width, height
        self.id = ids.of("#", f"{hwnd}:" + ".".join(map(str, el.GetRuntimeId())))
        value = "" if self.password else (get(P["value"]) or "")
        if self.role in ("slider", "progress", "spin") and not value:
            value = f"{get(P['range']):g}"
        self.value = value if value != self.name else ""
        self.flags = [f for f, on in (("focused", get(P["focused"])), ("on", get(P["toggle"]) == 1), ("selected", get(P["selected"])),
                                      ("expanded", get(P["expanded"]) == 1), ("disabled", not get(P["enabled"])),
                                      ("password", self.password)) if on]

    def line(self):
        return (f"#{self.id} {self.role}" + (f" {q(self.name)}" if self.name else f" ({q(self.help, 40)})" if self.help else "") +
                (f" = {q(self.value, 80)}" if self.value else "") + (f" [{', '.join(self.flags)}]" if self.flags else ""))


def tree(w):
    """Every control of a window that's worth a line, in order. Layout boxes without a name are left out."""
    if SECRET_APPS.search(w["exe"]) or SECRET_APPS.search(w["app"]):
        raise Stop(f"{w['app']} keeps passwords, so I don't look inside it.")
    auto, nodes = automation(), []
    try:
        root = auto.ElementFromHandleBuildCache(w["id"], _cache)
    except comtypes.COMError:
        raise Stop(f"w{w['w']} doesn't answer. It may run as administrator or be busy.")

    def walk(el, depth):
        kids = el.GetCachedChildren()
        for i in range(min(kids.Length if kids else 0, 400)):
            k = kids.GetElement(i)
            n = Node(k, w["id"], depth)
            if n.role in SKIP or (n.off and not n.rect[2]):
                continue
            show = not (n.role in LAYOUT and not n.name and not n.value) and not (n.role in ("image", "text") and not n.name)
            if show:
                nodes.append(n)
            walk(k, depth + show)

    walk(root, 0)
    _seen[w["id"]] = time.monotonic(), nodes
    return nodes


_seen = {}


def recent(w):
    """The controls as read less than a second ago. Some programs need half a second to list theirs, and a chain
    of presses has just looked."""
    at, nodes = _seen.get(w["id"], (0, None))
    return nodes if time.monotonic() - at < 1 else tree(w)


def render(nodes, most=MAX_LINES):
    lines, run, last = [], 0, None
    for n in nodes:
        run = run + 1 if last == (n.depth, n.role) else 0
        last = (n.depth, n.role)
        if n.off and n.role != "tab" or run >= MAX_CHILDREN:
            continue
        lines.append("  " * min(n.depth, 8) + n.line())
    if len(lines) > most:
        lines = lines[:most] + [f"… {len(lines) - most} more lines: narrow down with find, or tree #id"]
    return lines or ["(no readable controls; try `shot` if you must see it)"]


def inside(nodes, i):
    """The node with this id and everything below it."""
    at = next((k for k, n in enumerate(nodes) if n.id == i), None)
    if at is None:
        raise Stop(f"#{i} is gone. Run `see` again.")
    end = next((k for k in range(at + 1, len(nodes)) if nodes[k].depth <= nodes[at].depth), len(nodes))
    return nodes[at:end]


def target(arg):
    """(window, node or None) for w3, #12, or a control's name in the front window."""
    try:
        return locate(arg)
    except Stop:
        if not _seen:
            raise
        _seen.clear()                               # it may have appeared since
        return locate(arg)


def locate(arg):
    if re.fullmatch(r"w\d+", arg):
        return find_window(arg), None
    w = expected() if arg.isdigit() else None        # a calculator's "7" is a name before it is an id
    named = [n for n in recent(w) if not n.off and n.role != "text" and n.name == arg] if w else []
    if re.fullmatch(r"#?\d+", arg) and not named:
        key = ids.key("#", int(arg.lstrip("#")))
        w = next((w for w in windows() if key and str(w["id"]) == key.split(":")[0]), None)
        if not w:
            raise Stop(f"{arg} is gone with its window. Run `see` again.")
        return w, inside(recent(w), int(arg.lstrip("#")))[0]
    w = expected()
    nodes = [n for n in recent(w) if not n.off]
    hits = [n for n in nodes if n.name.lower() == arg.lower()] or \
           [n for n in nodes if re.search(rf"(?<!\w){re.escape(arg)}(?!\w)", n.name, re.I)]
    hits = [n for n in hits if n.role != "text"] or hits            # a label next to its field
    if not hits:
        raise Stop(f"nothing called {q(arg)} in {win_line(w)}")
    if len(hits) > 1:
        raise Stop(f"{len(hits)} things are called {q(arg)}; use the id:\n" + "\n".join(n.line() for n in hits[:8]))
    return w, hits[0]


# ---- asking first -----------------------------------------------------------------------------
def gate(what):
    from martin import fx
    r = fx.daemon_call({"cmd": "confirm", "id": time.time_ns(), "desc": what}, want="confirm_result", timeout=75)
    if not r or not r.get("ok"):
        raise Stop(f"blocked: the user didn't approve “{what}”. Don't retry; ask them what they want.")


def limited(w):
    """The user's own limit on this app (guardrails.py)."""
    from martin import guardrails
    if w:
        try:
            ask = guardrails.app(w["exe"], f"{w['app']} {w['title']}")
        except PermissionError as e:
            raise Stop(str(e))
        if ask:
            gate(f"use {w['app']}, which you asked to be asked about")


def careful(n, w, verb="press"):
    if RISKY_PRESS.search(n.name) or (not n.name and RISKY_PRESS.search(n.help)):
        gate(f"{verb} “{n.name or n.help[:40]}” in {w['app']}")


def no_terminal(w):
    """Typing into a terminal would run commands the gate never sees."""
    if not w:
        return
    cls = ctypes.create_unicode_buffer(80)
    user32.GetClassNameW(w["id"], cls, 80)
    inner = any("focused" in n.flags and re.match(r"terminal\b", n.name, re.I) for n in tree(w))    # an editor's own
    if inner or cls.value in TERMINALS or w["exe"].lower() == "alacritty":
        raise Stop("that's a terminal: run the command with your own shell tool instead, where it can be checked.")


# ---- acting -----------------------------------------------------------------------------------
class _Key(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", ctypes.c_void_p), ("pad", ctypes.c_ubyte * 8)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("key", _Key)]


VK = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "meta": 0x5B, "super": 0x5B, "enter": 0x0D, "return": 0x0D,
      "esc": 0x1B, "escape": 0x1B, "tab": 9, "space": 0x20, "backspace": 8, "delete": 0x2E, "del": 0x2E, "insert": 0x2D, "home": 0x24,
      "end": 0x23, "pageup": 0x21, "pgup": 0x21, "pagedown": 0x22, "pgdn": 0x22, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
      "menu": 0x5D, "print": 0x2C, "volumeup": 0xAF, "volumedown": 0xAE, "mute": 0xAD, "play": 0xB3,
      **{f"f{i}": 0x6F + i for i in range(1, 25)}}


def send_text(text):
    for u in memoryview(text.encode("utf-16-le")).cast("H"):
        if u == 10:
            press_keys("enter")
            continue
        pair = (_Input * 2)(_Input(1, _Key(0, u, 4, 0, None)), _Input(1, _Key(0, u, 6, 0, None)))
        user32.SendInput(2, pair, ctypes.sizeof(_Input))
        time.sleep(0.004)


def press_keys(combo):
    codes = []
    for part in combo.lower().replace(" ", "").split("+"):
        code = VK.get(part) or (user32.VkKeyScanW(ord(part)) & 0xFF if len(part) == 1 else None)
        if not code:
            raise Stop(f"no key called {part!r}")
        codes.append(code)
    for c in codes:
        user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, 2, 0)


def pointer(n, w, right=False, times=1):
    focus(w)
    mouse(*middle(n), right, times)


def middle(n):
    x, y, width, height = n.rect
    if not width or not height:
        raise Stop(f"#{n.id} isn't visible. Scroll to it first.")
    return int(x + width / 2), int(y + height / 2)


def mouse(x, y, right=False, times=1):
    user32.SetCursorPos(x, y)
    down, up = (8, 16) if right else (2, 4)
    for _ in range(times):
        user32.mouse_event(down, 0, 0, 0, 0)
        user32.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.05)


def bounds(w):
    r = wintypes.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(w["id"]), 9, ctypes.byref(r), ctypes.sizeof(r))
    return [r.left, r.top, r.right, r.bottom]


def is_point(arg):
    return bool(re.fullmatch(r"\d+,\d+", arg))


def from_picture(arg):
    """(window, x, y) on the screen for a pixel of the last picture, if that spot still shows what it showed."""
    pic = ids.shot
    if not pic or time.time() - pic["ts"] > 180:
        raise Stop("positions come from a picture, and the last one is missing or too old: `shot` first.")
    px, py = (int(v) for v in arg.split(","))
    if px >= pic["size"][0] or py >= pic["size"][1]:
        raise Stop(f"{arg} is outside the picture ({pic['size'][0]}x{pic['size'][1]}).")
    x, y = round(pic["at"][0] + px / pic["scale"]), round(pic["at"][1] + py / pic["scale"])
    if pic["w"]:
        w = next((w for w in windows() if w["id"] == pic["w"]), None)
        if not w or w["min"] or bounds(w) != pic["bounds"]:
            raise Stop("that window has moved or closed since the picture: `shot` again.")
        focus(w)
    user32.WindowFromPoint.argtypes, user32.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
    root = user32.GetAncestor(wintypes.HWND(user32.WindowFromPoint(wintypes.POINT(x, y))), 2)
    w = next((w for w in windows() if w["id"] == root), None)
    if not w or pic["w"] and w["pid"] != desktop.window_info(pic["w"])["pid"]:
        raise Stop("something else is on top of that spot, and it isn't mine to press: `see` what's open.")
    if SECRET_APPS.search(w["exe"]) or SECRET_APPS.search(w["app"]):
        raise Stop(f"{w['app']} keeps passwords, so I don't touch it.")
    return w, x, y


ACTIVE = {"button", "checkbox", "combo", "link", "item", "menuitem", "radio", "slider", "spin", "tab", "treeitem", "splitbutton", "field"}


def under(x, y):
    """What Windows says is at this spot: the name of the control that would get the press, or ""."""
    auto = automation()
    with contextlib.suppress(comtypes.COMError, ValueError):
        el, walker = auto.ElementFromPoint(UIA.tagPOINT(x, y)), auto.ControlViewWalker
        for _ in range(5):
            if not el:
                break
            if ROLES.get(el.CurrentControlType) in ACTIVE:
                return (el.CurrentName or el.CurrentHelpText or "").strip()
            el = walker.GetParentElement(el)
    return ""


def careful_at(w, x, y, said, verb):
    """The same question as for a named control. Where nothing readable is there, the caller has to say what it is,
    and after outside text was read in this turn that word isn't enough: the user decides."""
    from martin import taint
    name = under(x, y)
    if not name and not said:
        raise Stop('that spot has no readable name. Say what it is: click 420,310 "Play button"')
    if RISKY_PRESS.search(f"{name} {said}") or re.search(r"recycle bin", name, re.I) or not name and taint.sources():
        gate(f"{verb} “{name or said}” in {w['app']}")
    return name or said


def drag(x1, y1, x2, y2):
    user32.SetCursorPos(x1, y1)
    time.sleep(0.08)
    user32.mouse_event(2, 0, 0, 0, 0)
    try:
        for i in range(1, 25):                      # apps only see a drag when the pointer travels
            user32.SetCursorPos(round(x1 + (x2 - x1) * i / 24), round(y1 + (y2 - y1) * i / 24))
            time.sleep(0.012)
        time.sleep(0.1)
    finally:
        user32.mouse_event(4, 0, 0, 0, 0)


def scroll(way, clicks):
    event, sign = {"up": (0x800, 1), "down": (0x800, -1), "right": (0x1000, 1), "left": (0x1000, -1)}[way]
    for _ in range(clicks):
        user32.mouse_event(event, 0, 0, ctypes.c_uint(sign * 120).value, 0)
        time.sleep(0.03)


def pattern(n, number, interface):
    p = n.el.GetCurrentPattern(number)
    return p.QueryInterface(interface) if p else None


def press(n, w):
    """The control's own action; the pointer only when it has none."""
    hwnd = n.el.GetCachedPropertyValue(P["hwnd"])
    if n.role == "button" and hwnd and "BUTTON" in n.el.GetCachedPropertyValue(P["cls"]).upper():
        user32.PostMessageW(hwnd, 0xF5, 0, 0)       # doesn't wait for the dialog the button may open
        return
    for number, interface, act in ((INVOKE, UIA.IUIAutomationInvokePattern, lambda p: p.Invoke()),
                                   (TOGGLE, UIA.IUIAutomationTogglePattern, lambda p: p.Toggle()),
                                   (SELECT, UIA.IUIAutomationSelectionItemPattern, lambda p: p.Select()),
                                   (EXPAND, UIA.IUIAutomationExpandCollapsePattern,
                                    lambda p: p.Collapse() if p.CurrentExpandCollapseState == 1 else p.Expand())):
        p = pattern(n, number, interface)
        if not p:
            continue
        failed = []

        def go():
            comtypes.CoInitializeEx(0)
            try:
                act(p)
            except comtypes.COMError as e:
                failed.append(e)

        # A button that opens a dialog doesn't return until the dialog closes, so don't wait for it.
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(1.5)
        if not failed:
            return
    pointer(n, w)


def set_value(n, text):
    if n.password:
        raise Stop("that's a password field: the user fills it in.")
    p = pattern(n, RANGE, UIA.IUIAutomationRangeValuePattern)
    if p and re.fullmatch(r"-?[\d.]+", text):
        p.SetValue(float(text))
        return
    p = pattern(n, VALUE, UIA.IUIAutomationValuePattern)
    if p and not p.CurrentIsReadOnly:
        p.SetValue(text)
        return
    n.el.SetFocus()
    press_keys("ctrl+a")
    send_text(text)


# ---- what changed -----------------------------------------------------------------------------
def snapshot(w, look_in):
    ws = windows()
    active = front()
    look = active or w
    state = {f"w{x['w']}": win_line(x, active) for x in ws}
    with contextlib.suppress(SystemExit):
        if look:
            state.update({f"#{n.id}": n.line() for n in look_in(look) if not n.off})
    return (look or {}).get("id"), state


PATIENCE = 2.0          # seconds a press gets to show something; less between the presses of a chain


def act(w, do, patience=None, inside=True):
    """Do it, then say what changed: at once if something did, else after a little patience."""
    limited(w)
    seen, before = snapshot(w, recent)
    do()
    end = time.monotonic() + (patience or PATIENCE)
    while True:
        time.sleep(0.3)
        now, after = snapshot(w, tree)
        if after != before or time.monotonic() > end:
            break
    if now != seen:                                 # another window came to the front: show that one
        ws, active = windows(), front()
        out = [win_line(x, active) for x in ws if x["id"] == now or f"w{x['w']}" not in before]
        out += [f"- {line}" for k, line in before.items() if k[0] == "w" and k not in after]
        if active and inside:
            with contextlib.suppress(SystemExit):
                out += render(recent(active), 60)
        return out
    out = [f"+ {l}" for k, l in after.items() if k not in before] + [f"~ {l}" for k, l in after.items() if k in before and before[k] != l] + \
          [f"- {l}" for k, l in before.items() if k not in after]
    return out[:MAX_DIFF] + ([f"… {len(out) - MAX_DIFF} more changes"] if len(out) > MAX_DIFF else []) or ["ok (nothing visible changed)"]


def read(w, n):
    nodes = tree(w)
    part = inside(nodes, n.id) if n else nodes
    for x in part[:40]:
        p = None if x.password else pattern(x, TEXT, UIA.IUIAutomationTextPattern)
        if p:
            return p.DocumentRange.GetText(20000).strip() or "(empty)"
    return "\n".join(t for x in part for t in (x.name, x.value) if t)[:20000] or "(no text)"


def shot(w, out):
    from PIL import ImageGrab
    from martin import guardrails
    for x in [w] if w else [x for x in windows() if not x["min"]]:
        try:
            guardrails.app(x["exe"], f"{x['app']} {x['title']}", changes=False)
        except PermissionError as e:
            raise Stop(f"{e} So no picture" + ("." if w else ": picture one window instead."))
    secret = next((x for x in ([w] if w else windows()) if not x["min"] and
                   (SECRET_APPS.search(x["exe"]) or SECRET_APPS.search(x["app"]))), None)
    if secret:
        raise Stop(f"{secret['app']} keeps passwords, so I don't take pictures of it" + ("." if w else ": picture one window instead."))
    if w:
        focus(w)
        time.sleep(0.2)                             # its opening animation
        image = ImageGrab.grab(bounds(w), all_screens=True)
    else:
        image = ImageGrab.grab(all_screens=True)
    width = image.width
    image.thumbnail((1400, 1400))
    at = bounds(w)[:2] if w else [user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)]
    ids.shot = {"at": at, "scale": image.width / width, "size": image.size, "w": w["id"] if w else 0,
                "bounds": bounds(w) if w else None, "ts": time.time()}
    out = Path(out or CACHE.with_name(f"shot-{int(time.time())}.png"))
    image.save(out)
    return out.as_posix()


# ---- the command line -------------------------------------------------------------------------
def option(args, name, default):
    if name in args:
        i = args.index(name)
        value = args[i + 1]
        del args[i:i + 2]
        return value
    return default


def main(argv) -> int:
    global PATIENCE
    args = list(argv)
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd = args.pop(0)
    most, timeout, out = int(option(args, "--max", MAX_LINES)), float(option(args, "--timeout", 8)), option(args, "--out", None)
    arg = args[0] if args else ""
    if cmd not in ("see", "windows", "shot", "do") and not arg:
        raise Stop(f"{cmd} what? See martin-ui --help")
    if cmd in ("click", "press") and len(args) > 1 and not is_point(arg):
        return main(["do", *(shlex.join([cmd, a]) for a in args)])
    if cmd in ("see", "windows"):
        active = front()
        print("\n".join(win_line(w, active) for w in windows()))
        if cmd == "see" and active:
            print("\n" + "\n".join(render(tree(active), most)))
    elif cmd == "tree":
        w, n = target(arg)
        print("\n".join(render(inside(tree(w), n.id) if n else tree(w), most)))
    elif cmd == "find":
        hits = []
        for w in [find_window(args[1])] if len(args) > 1 else windows():
            with contextlib.suppress(SystemExit):
                hits += [f"w{w['w']} {n.line()}" for n in tree(w) if arg.lower() in f"{n.name} {n.value} {n.help}".lower()]
        print("\n".join(hits[:40]) or f"nothing called {q(arg)}")
        return 0 if hits else 1
    elif cmd == "read":
        print(read(*target(arg)))
    elif cmd == "wait":
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for w in windows():
                if arg.lower() in w["title"].lower() or arg.lower() in w["app"].lower():
                    print(win_line(w))
                    return 0
            w = front()
            with contextlib.suppress(SystemExit):
                hit = next((n for n in tree(w) if arg.lower() in n.name.lower()), None) if w else None
                if hit:
                    print(hit.line())
                    return 0
            time.sleep(0.3)
        raise Stop(f"{q(arg)} didn't appear in {timeout:g} s")
    elif cmd in ("click", "double", "right") and is_point(arg):
        w, x, y = from_picture(arg)
        if cmd == "right":
            no_terminal(w)                          # there a right click pastes
        name = careful_at(w, x, y, " ".join(args[1:]), "press")
        print(f"at {arg}: {q(name)} in w{w['w']}")
        print("\n".join(act(w, lambda: mouse(x, y, cmd == "right", 2 if cmd == "double" else 1))))
    elif cmd == "drag":
        if len(args) != 2 or not all(map(is_point, args)):
            raise Stop("drag from where to where? drag 420,310 700,310")
        w, x1, y1 = from_picture(args[0])
        onto, x2, y2 = from_picture(args[1])
        no_terminal(onto)                           # a dropped file types its path
        careful_at(onto, x2, y2, "that spot", "drop onto")
        print("\n".join(act(w, lambda: drag(x1, y1, x2, y2))))
    elif cmd == "scroll":
        if arg not in ("up", "down", "left", "right"):
            raise Stop("scroll up, down, left or right?")
        clicks = min(int(args.pop(1)), 50) if len(args) > 1 and args[1].isdigit() else 5
        if len(args) > 1 and is_point(args[1]):
            w, x, y = from_picture(args[1])
        else:
            w, n = target(args[1]) if len(args) > 1 else (expected(), None)
            focus(w)
            left, top, right, bottom = bounds(w)
            x, y = middle(n) if n else ((left + right) // 2, (top + bottom) // 2)
        user32.SetCursorPos(x, y)
        print("\n".join(act(w, lambda: scroll(arg, clicks), 0.8)))
    elif cmd in ("click", "press", "open", "double", "right"):
        w, n = target(arg)
        if not n:
            raise Stop("that's a window: use focus")
        careful(n, w)
        double = cmd == "double" or cmd == "open" and n.role in ("item", "treeitem", "row")
        print("\n".join(act(w, lambda: pointer(n, w, cmd == "right", 2 if double else 1) if double or cmd == "right" else press(n, w))))
    elif cmd == "set":
        w, n = target(arg)
        no_terminal(w)
        print("\n".join(act(w, lambda: set_value(n, " ".join(args[1:])))))
    elif cmd in ("type", "key"):
        w, text = expected(), " ".join(args)
        no_terminal(w)
        if cmd == "type" and any("focused" in n.flags and n.password for n in tree(w)):
            raise Stop("that's a password field: the user fills it in.")
        if cmd == "key" and text.lower().replace(" ", "") in RISKY_KEYS:
            gate(f"press {text} in {w['app'] if w else 'Windows'}")
        if cmd == "key" and set(text.lower().split("+")) & {"win", "meta", "super"} and re.search(r"\+[rx]$", text.lower()):
            raise Stop("use `martin launch` or your shell tool instead of the Run box.")
        print("\n".join(act(w, lambda: press_keys(text) if cmd == "key" else send_text(text))))
    elif cmd in ("focus", "close", "min", "max"):
        w = find_window(arg)
        do = {"focus": lambda: focus(w), "close": lambda: user32.PostMessageW(w["id"], 0x10, 0, 0),
              "min": lambda: user32.ShowWindow(w["id"], 6), "max": lambda: user32.ShowWindow(w["id"], 3)}[cmd]
        print("\n".join(act(w, do, inside=cmd == "focus")))
    elif cmd == "shot":
        path = shot(find_window(arg) if arg else None, out)
        print(f"{path}\n{ids.shot['size'][0]}x{ids.shot['size'][1]}: click by its pixels, e.g. click 420,310")
    elif cmd == "do":
        for i, step in enumerate(args, 1):
            buf, code, err = io.StringIO(), 0, ""
            PATIENCE = 0.8 if i < len(args) else 2.0
            try:
                with contextlib.redirect_stdout(buf):
                    code = main(shlex.split(step.replace("\\", "\\\\")))
            except SystemExit as e:
                code, err = 1, str(e.code or "")
            ids.front = user32.GetForegroundWindow() if step.split()[0] in ("focus", "click", "open", "wait", "see") else ids.front
            print(f"[{i}] {step}\n" + "\n".join("    " + l for l in (buf.getvalue() + err).splitlines()))
            if code:
                if i < len(args):
                    print(f"stopped: step {i} didn't work; steps {i + 1}-{len(args)} not run")
                return code
    else:
        raise Stop(f"no command {cmd!r}. See martin-ui --help")
    return 0


def run():
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))       # real pixels on every screen
    try:
        code = main(sys.argv[1:])
    except SystemExit as e:
        print(e.code, file=sys.stderr)
        code = 1
    finally:
        ids.front = user32.GetForegroundWindow()
        ids.save()
    sys.stdout.flush()
    sys.exit(code)


if __name__ == "__main__":
    run()
