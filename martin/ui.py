"""martin-ui: see and drive the Plasma desktop through structure, not pixels.

Order of preference (cheapest and most reliable first):
  1. the accessibility tree (AT-SPI): every Qt/KDE/GTK widget with its role, name, state
     and actions, printed as compact text with short ids (#12) that stay stable between calls;
  2. KDE application actions over D-Bus (the same actions as menus and shortcuts, no UI);
  3. KWin for windows, kglobalaccel for global shortcuts;
  4. ydotool keyboard/pointer only when a widget exposes no action;
  5. a screenshot only as a last resort (`shot`), downscaled.

Every action answers with what changed (a diff of the affected app and the window list),
so the caller rarely needs to look again.

Runs with the system python3 (it has gi + Atspi); the MARTIN venv doesn't.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, Gio, GLib  # noqa: E402

from martin import fx  # noqa: E402

import warnings  # noqa: E402

warnings.filterwarnings("ignore", category=DeprecationWarning)

RUN = Path(os.environ.get("XDG_RUNTIME_DIR", tempfile.gettempdir())) / "martin-ui"
CACHE = RUN / "ids.json"
S = Atspi.StateType

# ---------------------------------------------------------------- output shaping

ROLE_SHORT = {
    "push button": "button", "push button menu": "menubutton", "toggle button": "toggle",
    "check box": "checkbox", "radio button": "radio", "menu item": "menuitem",
    "check menu item": "checkitem", "radio menu item": "radioitem", "popup menu": "menu",
    "menu bar": "menubar", "tool bar": "toolbar", "status bar": "statusbar", "page tab": "tab",
    "page tab list": "tabs", "table cell": "cell", "list item": "item", "tree item": "treeitem",
    "combo box": "combo", "spin button": "spin", "password text": "password",
    "progress bar": "progress", "scroll bar": "scrollbar", "column header": "colheader",
    "row header": "rowheader", "tree table": "treetable", "document web": "web",
    "document frame": "document", "table row": "row", "list box": "listbox",
}
# containers that only matter if they carry a name
LAYOUT = {"filler", "panel", "layered pane", "split pane", "unknown", "scroll pane", "viewport",
          "section", "grouping", "redundant object", "internal frame", "glass pane", "root pane",
          "tool bar", "page tab list", "form", "table row", "invalid", "block quote", "static"}
SKIP = {"separator", "scroll bar", "tool tip"}
TEXTY = {"text", "entry", "terminal", "document text", "paragraph", "editbar"}
VALUED = {"slider", "spin button", "progress bar", "scroll bar", "level bar", "dial"}
FLAGS = [(S.FOCUSED, "focused"), (S.CHECKED, "on"), (S.SELECTED, "selected"),
         (S.PRESSED, "pressed"), (S.EXPANDED, "expanded"), (S.INDETERMINATE, "mixed"),
         (S.MODAL, "modal"), (S.INVALID_ENTRY, "invalid"), (S.BUSY, "busy")]
CHECKABLE_ROLES = {"check box", "radio button", "toggle button", "check menu item",
                   "radio menu item", "switch"}

MAX_CHILDREN = 25       # per container, then "… +N more"
MAX_LINES = 160         # per tree, then a hint to narrow down
MAX_DIFF = 40


def q(s: str, n: int = 60) -> str:
    s = " ".join((s or "").split())
    return json.dumps(s if len(s) <= n else s[: n - 1] + "…", ensure_ascii=False)


def short_role(r: str) -> str:
    return ROLE_SHORT.get(r, r.replace(" ", ""))


# ---------------------------------------------------------------- id cache

class Ids:
    """Short ids that survive between invocations: element key -> #n, KWin uuid -> wN."""

    def __init__(self):
        self.d = {"n": 0, "el": {}, "rev": {}, "wn": 0, "win": {}}
        try:
            self.d.update(json.loads(CACHE.read_text()))
        except Exception:
            pass
        if len(self.d["el"]) > 6000:                 # keep it small; ids restart at #1
            self.d.update({"n": 0, "el": {}, "rev": {}})
        self.dirty = False

    def el(self, key: str, meta: list) -> int:
        i = self.d["el"].get(key)
        if i is None:
            self.d["n"] += 1
            i = self.d["n"]
            self.d["el"][key] = i
        self.d["rev"][str(i)] = meta
        self.dirty = True
        return i

    def win(self, kid: str) -> str:
        w = self.d["win"].get(kid)
        if not w:
            self.d["wn"] += 1
            w = f"w{self.d['wn']}"
            self.d["win"][kid] = w
            self.dirty = True
        return w

    def lookup(self, i: int):
        return self.d["rev"].get(str(i))

    def kwin_id(self, w: str):
        return next((k for k, v in self.d["win"].items() if v == w), None)

    def save(self):
        if self.dirty:
            RUN.mkdir(parents=True, exist_ok=True)
            tmp = CACHE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d))
            tmp.replace(CACHE)


IDS = None


def ids() -> Ids:
    global IDS
    if IDS is None:
        IDS = Ids()
    return IDS


# ---------------------------------------------------------------- KWin

def kwin_js(body: str, timeout: float = 2.0):
    """Run a one-shot KWin script; it reports back with out(obj) (via the journal)."""
    RUN.mkdir(parents=True, exist_ok=True)
    nonce = uuid.uuid4().hex[:10]
    mark = f"MUI_{nonce}="
    f = RUN / f"k{nonce}.js"
    f.write_text("function out(o){print(%s + JSON.stringify(o));}\n%s\n" % (json.dumps(mark), body))
    plugin = f"martin-ui-{nonce}"
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def call(path, iface, method, args=None, rtype=None):
        return bus.call_sync("org.kde.KWin", path, iface, method, args, rtype,
                             Gio.DBusCallFlags.NONE, 3000, None)

    since = time.time() - 1
    try:
        sid = call("/Scripting", "org.kde.kwin.Scripting", "loadScript",
                   GLib.Variant("(ss)", (str(f), plugin)), GLib.VariantType("(i)")).unpack()[0]
        call(f"/Scripting/Script{sid}", "org.kde.kwin.Script", "run")
        end = time.time() + timeout
        while time.time() < end:
            r = subprocess.run(["journalctl", "--user", "-o", "cat", "--since", f"@{since:.0f}",
                                "--grep", mark], capture_output=True, text=True).stdout
            i = r.find(mark)
            if i >= 0:
                return json.loads(r[i + len(mark):].splitlines()[0])
            time.sleep(0.04)
        return None
    finally:
        try:
            call("/Scripting", "org.kde.kwin.Scripting", "unloadScript", GLib.Variant("(s)", (plugin,)))
        except Exception:
            pass
        f.unlink(missing_ok=True)


WINDOWS_JS = """
out(workspace.windowList().filter(w => (w.normalWindow || w.dialog) && !w.skipTaskbar || w.dialog).map(w => ({
  id: w.internalId.toString(), cap: w.caption, cls: w.resourceClass, pid: w.pid,
  act: w === workspace.activeWindow, min: w.minimized, dlg: w.dialog, max: w.maximizeMode === 3, fs: w.fullScreen,
  here: w.onAllDesktops || w.desktops.indexOf(workspace.currentDesktop) >= 0,
  g: [w.clientGeometry.x, w.clientGeometry.y, w.clientGeometry.width, w.clientGeometry.height]})));
"""

_windows = None


def windows(refresh=False) -> list[dict]:
    global _windows
    if _windows is None or refresh:
        # MARTIN's own overlay (the qml runtime) is not a window to drive
        _windows = [w for w in (kwin_js(WINDOWS_JS) or []) if w["cls"] != "org.qt-project.qml"]
        for w in _windows:
            w["g"] = [round(v) for v in w["g"]]
            w["w"] = ids().win(w["id"])
    return _windows


def active_window():
    return next((w for w in windows() if w["act"]), None)


def win_line(w) -> str:
    flags = [f for f, on in (("active", w["act"]), ("minimized", w["min"]), ("dialog", w["dlg"]),
                             ("maximized", w["max"]), ("fullscreen", w["fs"]),
                             ("other-desktop", not w["here"])) if on]
    return f"{w['w']} {w['cls']} {q(w['cap'], 70)}" + (f" [{','.join(flags)}]" if flags else "")


OP_VERB = {"focus": "Switch to", "close": "Close", "min": "Minimize", "max": "Maximize", "restore": "Restore",
           "fullscreen": "Full screen", "move": "Move", "above": "Keep above"}


def window_op(w: dict, op: str, args=(), feedback=True):
    if feedback and op == "focus":
        drive(w)
    if feedback:
        fx.show("focus", win=w["g"] if not w["min"] else None, verb=OP_VERB.get(op, op),
                label=w["cap"], snd="focus")
    js = {
        "focus": "w.minimized = false; workspace.activeWindow = w;",
        "close": "w.closeWindow();",
        "min": "w.minimized = true;",
        "max": "w.setMaximize(true, true);",
        "restore": "w.setMaximize(false, false); w.minimized = false; w.fullScreen = false;",
        "fullscreen": "w.fullScreen = !w.fullScreen;",
        "move": "w.frameGeometry = {x:%d, y:%d, width:%d, height:%d};" % tuple(
            (list(map(int, args)) + [w["g"][2], w["g"][3]])[:4]) if args else "",
        "above": "w.keepAbove = !w.keepAbove;",
    }[op]
    r = kwin_js("const w = workspace.windowList().find(x => x.internalId.toString() === %s);\n"
                "if (w) { %s out(true); } else out(false);" % (json.dumps(w["id"]), js))
    return bool(r)


# ---------------------------------------------------------------- drive mode
# While MARTIN is on screen (the immersive overlay), the window it works in moves to the
# stage on the right, above the overlay, with the orb docked left; it goes back afterwards.

DRIVE = RUN / "drive.json"


def stage_rect():
    r = kwin_js("const a = workspace.clientArea(KWin.FullScreenArea, workspace.activeScreen, workspace.currentDesktop);"
                "out([a.x, a.y, a.width, a.height]);") or [0, 0, 1920, 1080]
    X, Y, W, H = r
    side_w = min(H * 0.40, W * 0.27)
    x = max(W * 0.40, W * 0.2 + side_w / 2 + 48)      # same edge as the artifact panel
    return [round(X + x), round(Y + H * 0.06), round(W - x - W * 0.03), round(H * 0.84)]


def drive(w):
    """Put window w on stage if MARTIN is on screen. Cheap no-op otherwise."""
    if not w or w["cls"] in ("org.kde.plasmashell",):
        return
    try:
        cur = json.loads(DRIVE.read_text())
    except Exception:
        cur = None
    if cur and cur.get("id") == w["id"]:
        return
    r = fx.daemon_call({"cmd": "drive", "app": w["cls"].split(".")[-1], "caption": w["cap"]}, want="drive", timeout=1.5)
    if not r or not r.get("ok"):
        return
    if cur:
        release(tell_daemon=False)
    st = stage_rect()
    orig = kwin_js("""const w = workspace.windowList().find(x => x.internalId.toString() === %s);
if (!w) { out(null); } else {
  const o = {g: [w.frameGeometry.x, w.frameGeometry.y, w.frameGeometry.width, w.frameGeometry.height],
             max: w.maximizeMode, above: w.keepAbove, fs: w.fullScreen, min: w.minimized};
  w.fullScreen = false; w.minimized = false; w.setMaximize(false, false);
  w.frameGeometry = {x: %d, y: %d, width: %d, height: %d};
  w.keepAbove = true; workspace.activeWindow = w;
  out(o);
}""" % (json.dumps(w["id"]), *st))
    if orig:
        RUN.mkdir(parents=True, exist_ok=True)
        DRIVE.write_text(json.dumps({"id": w["id"], **orig}))
        fx.show("focus", win=[st[0], st[1] + 30, st[2], st[3] - 30], verb="Driving", label=w["cap"], snd="focus", lead=False)
        time.sleep(0.35)                               # let the app re-lay itself out
        windows(refresh=True)


def release(tell_daemon=True):
    """Give the driven window back its place."""
    try:
        cur = json.loads(DRIVE.read_text())
    except Exception:
        return "nothing to release"
    DRIVE.unlink(missing_ok=True)
    g = cur["g"]
    kwin_js("""const w = workspace.windowList().find(x => x.internalId.toString() === %s);
if (w) {
  w.keepAbove = %s;
  w.frameGeometry = {x: %d, y: %d, width: %d, height: %d};
  if (%d === 3) w.setMaximize(true, true);
  w.fullScreen = %s;
}
out(true);""" % (json.dumps(cur["id"]), json.dumps(bool(cur.get("above"))), *[round(v) for v in g],
                 int(cur.get("max", 0)), json.dumps(bool(cur.get("fs")))))
    if tell_daemon:
        fx.daemon_call({"cmd": "drive_end"})
    return "ok: window returned to its place"


# ---------------------------------------------------------------- AT-SPI access

def desktop():
    return Atspi.get_desktop(0)


def apps():
    d = desktop()
    out = []
    for i in range(d.get_child_count()):
        a = d.get_child_at_index(i)
        if a is not None:
            out.append(a)
    return out


def app_by_pid(pid: int):
    return next((a for a in apps() if _safe(a.get_process_id) == pid), None)


def _safe(fn, *a, default=None):
    try:
        return fn(*a)
    except Exception:
        return default


def states(o):
    st = _safe(o.get_state_set)
    return st


def showing(o) -> bool:
    st = states(o)
    return bool(st and st.contains(S.SHOWING))


def app_frames(app, only_showing=True):
    out = []
    for i in range(_safe(app.get_child_count, default=0)):
        f = _safe(app.get_child_at_index, i)
        if f is not None and (not only_showing or showing(f)):
            out.append(f)
    return out


def frame_for_window(w: dict):
    app = app_by_pid(w["pid"])
    if not app:
        return None, None
    frames = app_frames(app, only_showing=False)
    exact = [f for f in frames if (_safe(f.get_name) or "") == w["cap"]]
    if exact:
        return app, exact[0]
    vis = [f for f in frames if showing(f)]
    act = [f for f in vis if states(f).contains(S.ACTIVE)]
    return app, (act or vis or frames or [None])[0]


def index_path(o) -> tuple[int, list[int]]:
    path = []
    cur = o
    while True:
        p = _safe(cur.get_parent)
        if p is None or _safe(p.get_role) == Atspi.Role.DESKTOP_FRAME:
            break
        path.append(_safe(cur.get_index_in_parent, default=-1))
        cur = p
    return _safe(cur.get_process_id, default=0), list(reversed(path))


def resolve(i: int):
    meta = ids().lookup(i)
    if not meta:
        raise SystemExit(f"#{i}: unknown id — run `martin-ui see` or `tree` first")
    pid, path, role, name = meta
    app = app_by_pid(pid)
    if app is None:
        raise SystemExit(f"#{i}: that app is gone")
    o = app
    for k in path:
        o = _safe(o.get_child_at_index, k) if o is not None else None
    if o is not None and _safe(o.get_role_name) == role and ((_safe(o.get_name) or "") == name or role not in ("page tab", "menu item", "list item")):
        return o
    # the tree shifted: find the same role+name in that app
    hit = _search(app, lambda x: _safe(x.get_role_name) == role and (_safe(x.get_name) or "") == name, 1)
    if hit:
        return hit[0]
    raise SystemExit(f"#{i}: {role} {q(name)} is no longer on screen — look again with `tree`")


def _search(root, pred, limit=20, max_nodes=6000):
    out, stack, n = [], [root], 0
    while stack and len(out) < limit and n < max_nodes:
        o = stack.pop()
        n += 1
        if o is not root and not showing(o):
            continue
        if o is not root and pred(o):
            out.append(o)
        kids = [_safe(o.get_child_at_index, k) for k in range(min(_safe(o.get_child_count, default=0), 400))]
        stack.extend(reversed([k for k in kids if k is not None]))
    return out


# ---------------------------------------------------------------- rendering

def text_of(o, n=80):
    t = _safe(o.get_text_iface)
    if not t:
        return None
    c = _safe(t.get_character_count, default=0) or 0
    if c == 0:
        return ""
    s = _safe(t.get_text, 0, min(c, 4000), default="") or ""
    return s


def value_of(o):
    v = _safe(o.get_value_iface)
    if not v:
        return None
    cur, lo, hi = _safe(v.get_current_value), _safe(v.get_minimum_value), _safe(v.get_maximum_value)
    fmt = lambda x: ("%g" % x) if isinstance(x, float) else str(x)
    return f"{fmt(cur)} ({fmt(lo)}–{fmt(hi)})" if cur is not None else None


def geo(o, kind=Atspi.CoordType.SCREEN):
    e = _safe(o.get_extents, kind)
    return (e.x, e.y, e.width, e.height) if e else None


def line_for(o, role, name, st, opts) -> str:
    bits = [short_role(role)]
    if name:
        bits.append(q(name, 70))
    desc = (_safe(o.get_description) or "").split("\n")[0]
    if desc and (not name or opts.get("desc")) and desc != name:
        bits.append("~" + q(desc, 48))
    if role in TEXTY or (role == "label" and not name):
        if role == "password text":
            pass
        else:
            t = text_of(o)
            if t:
                if role == "terminal":
                    bits.append(f"({len(t)} chars; `read` shows the tail)")
                elif t.strip() != name:
                    bits.append("= " + q(t, 60))
    if role in VALUED or role == "combo box":
        v = value_of(o)
        if v:
            bits.append("= " + v)
    flags = [lbl for s, lbl in FLAGS if st.contains(s)]
    if role in CHECKABLE_ROLES and not st.contains(S.CHECKED):
        flags.append("off")
    if st.contains(S.EXPANDABLE) and not st.contains(S.EXPANDED):
        flags.append("collapsed")
    if st.contains(S.EDITABLE) and role in ("text", "entry", "combo box", "spin button"):
        flags.append("editable")
    if not st.contains(S.ENABLED) and role not in ("label", "image", "icon", "static", "heading"):
        flags.append("disabled")
    if flags:
        bits.append("[" + ",".join(flags) + "]")
    if opts.get("geo"):
        g = geo(o)
        if g:
            bits.append("@%d,%d %dx%d" % g)
    if opts.get("acts"):
        a = _safe(o.get_action_iface)
        if a:
            names = [n for n in (_safe(a.get_action_name, k) for k in range(_safe(a.get_n_actions, default=0))) if n and n != "SetFocus"]
            if names:
                bits.append("{" + ",".join(dict.fromkeys(names)) + "}")
    return " ".join(bits)


def render(root, opts=None, depth_limit=40) -> list[str]:
    """Compact, indented lines: only what's showing and meaningful."""
    opts = opts or {}
    lines: list[str] = []
    budget = [opts.get("max", MAX_LINES)]
    pid, base = index_path(root)

    def walk(o, path, depth, indent, parent_sig):
        if budget[0] <= 0:
            return
        role = _safe(o.get_role_name) or "?"
        st = states(o)
        if st is None or (depth > 0 and not st.contains(S.SHOWING)):
            return
        if role in SKIP and not opts.get("all"):
            return
        name = (_safe(o.get_name) or "").strip()
        sig = (role, name)
        printed = True
        if depth > 0 and ((role in LAYOUT and not name) or sig == parent_sig or
                          (role == "label" and name and name == parent_sig[1])):
            printed = False
        if role in ("application",):
            printed = False
        if printed:
            i = ids().el(f"{pid}:{'.'.join(map(str, path))}", [pid, path, role, name])
            lines.append(" " * indent + f"#{i} " + line_for(o, role, name, st, opts))
            budget[0] -= 1
        if depth >= depth_limit:
            return
        n = _safe(o.get_child_count, default=0) or 0
        if role == "terminal":
            return
        shown = 0
        for k in range(min(n, 2000)):
            if budget[0] <= 0:
                break
            c = _safe(o.get_child_at_index, k)
            if c is None:
                continue
            if shown >= MAX_CHILDREN and not opts.get("all"):
                rest = sum(1 for j in range(k, min(n, 2000)) if showing(_safe(o.get_child_at_index, j) or o))
                if rest:
                    lines.append(" " * (indent + 1) + f"… +{rest} more (use `find` or `tree #id --all`)")
                    budget[0] -= 1
                break
            before = len(lines)
            walk(c, path + [k], depth + 1, indent + (1 if printed else 0), sig if printed else parent_sig)
            if len(lines) > before:
                shown += 1

    walk(root, base, 0, 0, ("", ""))
    if budget[0] <= 0:
        lines.append(f"… truncated at {opts.get('max', MAX_LINES)} lines — narrow down: `tree #id` or `find TEXT`")
    return lines


def window_block(w, opts) -> list[str]:
    head = "== " + win_line(w)
    if w["min"]:
        return [head, " (minimized — `martin-ui focus %s` to see inside)" % w["w"]]
    app, frame = frame_for_window(w)
    if frame is None:
        return [head, " (no accessibility tree: Electron/Chromium without a11y, or an X11 app — "
                "use `actions`, `key`, or `shot` as a last resort)"]
    body = render(frame, opts)
    return [head] + body


def shell_block(opts) -> list[str]:
    """Plasma's own surfaces: panel, tray, desktop widgets, open popups."""
    sh = next((a for a in apps() if _safe(a.get_name) == "plasmashell"), None)
    if not sh:
        return []
    out = []
    for f in app_frames(sh):
        g = geo(f)
        name = _safe(f.get_name) or ""
        label = "desktop" if name.startswith("Desktop") else ("panel" if g and g[1] > 0 and g[3] < 120 else "shell popup")
        out.append(f"== {label}")
        out.extend(render(f, dict(opts, max=opts.get("max", 80)))[1:] if name.startswith("Desktop") or label == "panel"
                   else render(f, opts))
    return out


# ---------------------------------------------------------------- targets

def target(arg: str | None):
    """-> ('win', w) | ('el', obj) | ('app', app) | ('shell', None)"""
    if not arg:
        w = active_window()
        if w:
            return "win", w
        return "shell", None
    if re.fullmatch(r"#?\d+", arg):
        return "el", resolve(int(arg.lstrip("#")))
    if re.fullmatch(r"w\d+", arg):
        kid = ids().kwin_id(arg)
        w = next((x for x in windows() if x["id"] == kid), None)
        if not w:
            raise SystemExit(f"{arg}: no such window now — `martin-ui windows`")
        return "win", w
    if arg in ("shell", "panel", "tray", "desktop", "plasma"):
        return "shell", None
    low = arg.lower()
    ws = [w for w in windows() if low in w["cls"].lower() or low in w["cap"].lower()]
    if ws:
        ws.sort(key=lambda w: (not w["act"], w["min"]))
        return "win", ws[0]
    a = next((a for a in apps() if low in (_safe(a.get_name) or "").lower()), None)
    if a:
        return "app", a
    raise SystemExit(f"{arg!r}: no window or app by that name — `martin-ui windows`")


def owner_window(o):
    """KWin window that contains this element (or None for Plasma surfaces)."""
    pid, _ = index_path(o)
    frame = o
    while True:
        p = _safe(frame.get_parent)
        if p is None or _safe(p.get_role) == Atspi.Role.APPLICATION:
            break
        frame = p
    cap = _safe(frame.get_name) or ""
    cands = [w for w in windows() if w["pid"] == pid]
    return next((w for w in cands if w["cap"] == cap), cands[0] if len(cands) == 1 else None), frame


# ---------------------------------------------------------------- snapshots & diff

def snapshot(scope):
    kind, val = scope
    ws = windows(refresh=True)
    lines = []
    if kind == "app":
        for f in app_frames(val):
            lines += render(f, {"max": 400})
    elif kind == "shell":
        lines += shell_block({"max": 400})
    elif kind == "win":
        _, f = frame_for_window(val)
        if f is not None:
            lines += render(f, {"max": 400})
    return {"wins": {w["id"]: win_line(w) for w in ws}, "active": next((w["id"] for w in ws if w["act"]), None),
            "lines": lines}


def diff(before, after, scope) -> list[str]:
    out = []
    bw, aw = before["wins"], after["wins"]
    for k, v in aw.items():
        if k not in bw:
            out.append("+ window " + v)
        elif bw[k] != v:
            out.append("~ window " + v)
    for k, v in bw.items():
        if k not in aw:
            out.append("- window " + v)
    if after["active"] != before["active"] and after["active"]:
        w = next((x for x in windows() if x["id"] == after["active"]), None)
        if w:
            out.append("focus moved to:")
            out.extend(window_block(w, {"max": 70}))
            return out
    b = {l.strip(): l for l in before["lines"]}
    a = {l.strip(): l for l in after["lines"]}
    bid = {l.split(" ", 1)[0]: l.strip() for l in b}
    aid = {l.split(" ", 1)[0]: l.strip() for l in a}
    changes = []
    for k, l in aid.items():
        if k not in bid:
            changes.append("+ " + l)
        elif bid[k] != l:
            changes.append("~ " + l)
    for k, l in bid.items():
        if k not in aid:
            changes.append("- " + l)
    if len(changes) > MAX_DIFF:
        out.extend(changes[:MAX_DIFF])
        out.append(f"… +{len(changes) - MAX_DIFF} more changes — `martin-ui tree` to see all")
    else:
        out.extend(changes)
    return out or ["(no visible change yet — it may still be loading; `martin-ui wait TEXT` or look again)"]


def scope_of(o):
    w, frame = owner_window(o)
    if w:
        return "win", w
    pid, _ = index_path(o)
    app = app_by_pid(pid)
    if app is not None and _safe(app.get_name) == "plasmashell":
        return "shell", None
    return "app", app


def act_and_report(scope, fn, settle=0.3, patience=2.5):
    """Do it, then report what changed; keep looking a little while for slow reactions
    (apps starting, dialogs opening)."""
    before = snapshot(scope)
    msg = fn()
    end = time.time() + patience
    time.sleep(settle)
    while True:
        after = snapshot(scope)       # diff() follows focus into a new window
        if after["wins"] != before["wins"] or after["active"] != before["active"] \
                or after["lines"] != before["lines"] or time.time() > end:
            return [msg] + diff(before, after, scope)
        time.sleep(0.25)


# ---------------------------------------------------------------- the gate

RISKY = re.compile(r"\b(delete|remove|erase|wipe|format|uninstall|send|submit|post|publish|reply|forward|"
                   r"pay|purchase|buy|order|checkout|transfer|empty trash|discard|don.?t save|overwrite|"
                   r"sign out|log ?out|shut ?down|restart|reboot|power ?off|factory|reset|revoke|"
                   r"permanently|move to trash|trash)\b", re.I)
RISKY_KEYS = {"shift+delete", "ctrl+return", "ctrl+enter", "ctrl+shift+delete"}


def gate(what: str, o=None):
    """Ask the user through MARTIN before a destructive or outward-facing UI action."""
    if o is not None:
        show_el(o, "risky", "Needs your OK", "risky")
    else:
        w = active_window()
        fx.show("risky", win=win_rect(w), verb="Needs your OK", label=what, snd="risky", lead=False)
    r = fx.daemon_call({"cmd": "confirm", "id": time.time_ns(), "desc": what}, want="confirm_result", timeout=75)
    if not r or not r.get("ok"):
        raise SystemExit(f"blocked: the user didn't approve “{what}”. Don't retry; ask them what they want.")


def maybe_gate(o, verb="press"):
    name = (_safe(o.get_name) or "").strip()
    desc = (_safe(o.get_description) or "").strip()
    if RISKY.search(name) or (not name and RISKY.search(desc)):
        w, frame = owner_window(o)
        where = w["cls"] if w else "Plasma"
        gate(f"{verb} “{name or desc[:40]}” in {where}", o)


# ---------------------------------------------------------------- input (fallbacks)

KEYCODES = {
    **{c: k for k, c in enumerate("1234567890", start=2)},
    **dict(zip("qwertyuiop", range(16, 26))), **dict(zip("asdfghjkl", range(30, 39))),
    **dict(zip("zxcvbnm", range(44, 51))),
    "-": 12, "minus": 12, "=": 13, "equal": 13, "[": 26, "]": 27, ";": 39, "'": 40, "`": 41,
    "\\": 43, ",": 51, "comma": 51, ".": 52, "period": 52, "/": 53, "slash": 53,
    "esc": 1, "escape": 1, "backspace": 14, "tab": 15, "return": 28, "enter": 28,
    "ctrl": 29, "control": 29, "shift": 42, "alt": 56, "space": 57, "capslock": 58,
    **{f"f{i}": 58 + i for i in range(1, 11)}, "f11": 87, "f12": 88,
    "rctrl": 97, "print": 99, "altgr": 100, "home": 102, "up": 103, "pageup": 104, "pgup": 104,
    "left": 105, "right": 106, "end": 107, "down": 108, "pagedown": 109, "pgdn": 109,
    "insert": 110, "delete": 111, "del": 111, "meta": 125, "super": 125, "win": 125, "menu": 127,
}


def ydo(*args):
    r = subprocess.run(["ydotool", *args], capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        raise SystemExit("ydotool failed: " + (r.stderr.strip() or "is ydotoold running?"))


def key_combo(combo: str):
    parts = [p.strip().lower() for p in combo.split("+") if p.strip()]
    codes = []
    for p in parts:
        if p not in KEYCODES:
            raise SystemExit(f"unknown key {p!r} (e.g. ctrl+s, alt+f4, shift+tab, Return, Escape, F5)")
        codes.append(KEYCODES[p])
    ydo("key", *[f"{c}:1" for c in codes], *[f"{c}:0" for c in reversed(codes)])


def type_text(text: str):
    if text.isascii():
        ydo("type", "--key-delay", "4", "--", text)
    else:                                   # non-ASCII: paste it instead
        # The mark tells MARTIN's clipboard watcher this copy is ours, not the user's.
        mark = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "martin-ui-paste"
        mark.touch()
        old = subprocess.run(["wl-paste", "-n"], capture_output=True).stdout
        subprocess.run(["wl-copy", "--", text])
        time.sleep(0.05)
        key_combo("ctrl+v")
        time.sleep(0.15)
        subprocess.run(["wl-copy"], input=old)
        mark.touch()


def _flat_pointer():
    """ydotool moves the pointer relatively; make its virtual device 1:1 (no acceleration)."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    for n in range(0, 64):
        path = f"/org/kde/KWin/InputDevice/event{n}"
        try:
            name = bus.call_sync("org.kde.KWin", path, "org.freedesktop.DBus.Properties", "Get",
                                 GLib.Variant("(ss)", ("org.kde.KWin.InputDevice", "name")), None,
                                 Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
        except Exception:
            continue
        if "ydotool" in name:
            for prop, val in (("pointerAccelerationProfileFlat", GLib.Variant("b", True)),
                              ("pointerAcceleration", GLib.Variant("d", 0.0))):
                bus.call_sync("org.kde.KWin", path, "org.freedesktop.DBus.Properties", "Set",
                              GLib.Variant("(ssv)", ("org.kde.KWin.InputDevice", prop, val)), None,
                              Gio.DBusCallFlags.NONE, 500, None)
            return


def screen_rect(o):
    """[x,y,w,h] on screen, or None."""
    w, _ = owner_window(o)
    if w and not w["min"]:
        e = geo(o, Atspi.CoordType.WINDOW)
        if e and e[2] > 0:
            return [round(w["g"][0] + e[0]), round(w["g"][1] + e[1]), e[2], e[3]]
    e = geo(o)
    return list(e) if e and e[2] > 0 else None


def win_rect(w):
    return w["g"] if w else None


def show_el(o, kind, verb, snd):
    """Feedback for an action on one control: ring + ghost cursor + label + sound."""
    w, _ = owner_window(o)
    if w and not DRIVE_DONE.get(w["id"]):
        DRIVE_DONE[w["id"]] = True
        drive(w)
        w, _ = owner_window(o)
    fx.show(kind, rect=_safe(screen_rect, o), win=win_rect(w), verb=verb,
            label=(_safe(o.get_name) or _safe(o.get_description) or "").split("\n")[0], snd=snd)


DRIVE_DONE = {}


def focused_in(w):
    """The control that has keyboard focus in window w (for feedback)."""
    _, frame = frame_for_window(w) if w else (None, None)
    if frame is None:
        return None
    hit = _search(frame, lambda o: states(o).contains(S.FOCUSED), 1, max_nodes=1500)
    return hit[0] if hit else None


def screen_center(o):
    """Where the element is on screen (Wayland apps only know window-relative coordinates)."""
    w, frame = owner_window(o)
    if w and not w["min"]:
        e = geo(o, Atspi.CoordType.WINDOW)
        if e:
            return round(w["g"][0] + e[0] + e[2] / 2), round(w["g"][1] + e[1] + e[3] / 2)
    e = geo(o)
    if not e or e[2] <= 0:
        raise SystemExit("that element has no position on screen")
    return e[0] + e[2] // 2, e[1] + e[3] // 2


def cursor_pos():
    r = kwin_js("out([workspace.cursorPos.x, workspace.cursorPos.y]);")
    return (round(r[0]), round(r[1])) if r else None


def pointer_click(x, y, button="left", count=1):
    # Never `mousemove --absolute`: it slams the pointer into the top-left corner first,
    # which is Plasma's hot corner (Overview) — the click would land in Overview.
    _flat_pointer()
    for _ in range(3):
        cur = cursor_pos()
        if cur is None:
            raise SystemExit("can't read the pointer position from KWin")
        dx, dy = x - cur[0], y - cur[1]
        if abs(dx) <= 1 and abs(dy) <= 1:
            break
        ydo("mousemove", "-x", str(dx), "-y", str(dy))
        time.sleep(0.03)
    code = {"left": "0xC0", "right": "0xC1", "middle": "0xC2"}[button]
    ydo("click", "--repeat", str(count), "--next-delay", "90", code)


# ---------------------------------------------------------------- element actions

PREFERRED = ["press", "click", "activate", "toggle", "jump", "open", "select", "showmenu", "expand or contract"]


def actions_of(o) -> list[str]:
    a = _safe(o.get_action_iface)
    if not a:
        return []
    return [(_safe(a.get_action_name, k) or "") for k in range(_safe(a.get_n_actions, default=0) or 0)]


def do_named(o, want: list[str]):
    names = actions_of(o)
    low = [n.lower() for n in names]
    for w in want:
        if w in low:
            return o.get_action_iface().do_action(low.index(w)), names[low.index(w)]
    return None, None


def click(o, button="left", double=False, feedback=True):
    role = _safe(o.get_role_name) or ""
    name = _safe(o.get_name) or ""
    if feedback:
        verb = {"right": "Right-click"}.get(button, "Double-click" if double else
                                           ("Select" if role in ("list item", "table cell", "tree item") else "Press"))
        show_el(o, "menu" if button == "right" else "press", verb, "tick")
    if button == "left" and not double:
        ok, used = do_named(o, PREFERRED)
        if used:
            return f"ok: {used} {short_role(role)} {q(name, 40)}"
        # list/tree items: select through the parent's Selection interface
        parent = _safe(o.get_parent)
        sel = _safe(parent.get_selection_iface) if parent is not None else None
        if sel and states(o).contains(S.SELECTABLE):
            sel.select_child(_safe(o.get_index_in_parent, default=0))
            return f"ok: selected {short_role(role)} {q(name, 40)}"
    if button == "right":
        ok, used = do_named(o, ["showmenu", "menu", "context menu"])
        if used:
            return f"ok: opened the context menu of {q(name, 40)}"
    x, y = screen_center(o)
    pointer_click(x, y, button, 2 if double else 1)
    return f"ok: {'double-' if double else ''}{button}-clicked {short_role(role)} {q(name, 40)} at {x},{y} (pointer)"


def open_item(o):
    """Open a file/list item like a double-click, but through focus + Enter."""
    role, name = _safe(o.get_role_name) or "", _safe(o.get_name) or ""
    show_el(o, "open", "Open", "open")
    ok, used = do_named(o, ["open", "activate", "press", "click", "jump"])
    if used:
        return f"ok: {used} {short_role(role)} {q(name, 40)}"
    w, _ = owner_window(o)
    if w and not w["act"]:
        window_op(w, "focus", feedback=False)
        time.sleep(0.15)
    # A real double-click: keyboard focus inside item views is unreliable over AT-SPI
    # (Enter lands in whichever pane had focus), the pointer is not.
    x, y = screen_center(o)
    pointer_click(x, y, "left", 2)
    return f"ok: opened {short_role(role)} {q(name, 40)}"


def set_text(o, text: str):
    show_el(o, "set", "Fill in", "type")
    ed = _safe(o.get_editable_text_iface)
    if ed:
        if _safe(ed.set_text_contents, text):
            got = text_of(o) or ""
            if got == text or text in got:
                return f"ok: text set ({len(text)} chars)"
    v = _safe(o.get_value_iface)
    if v and re.fullmatch(r"-?\d+(\.\d+)?", text.strip()):
        if _safe(v.set_current_value, float(text)):
            return f"ok: value set to {text}"
    _safe(o.grab_focus)
    time.sleep(0.08)
    key_combo("ctrl+a")
    type_text(text)
    return f"ok: typed {len(text)} chars (keyboard)"


def read(o) -> list[str]:
    role = _safe(o.get_role_name) or "?"
    st = states(o)
    out = ["#? " + line_for(o, role, (_safe(o.get_name) or ""), st, {"desc": True, "geo": True, "acts": True})]
    desc = _safe(o.get_description)
    if desc:
        out.append("description: " + " ".join(desc.split()))
    t = text_of(o)
    if t and role != "password text":
        if role == "terminal":
            tail = [l.rstrip() for l in t.splitlines() if l.strip()][-40:]
            out.append("text (last lines):\n" + "\n".join(tail))
        else:
            out.append("text: " + (t if len(t) <= 3000 else t[:3000] + f"… ({len(t)} chars)"))
    v = value_of(o)
    if v:
        out.append("value: " + v)
    kids = _safe(o.get_child_count, default=0) or 0
    if kids:
        out.append(f"children: {kids} (`martin-ui tree #id`)")
    return out


# ---------------------------------------------------------------- KDE app actions (D-Bus)

def _bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION)


def _dbus(bus, name, path, iface, method, args=None, rtype=None, timeout=1500):
    return bus.call_sync(name, path, iface, method, args, rtype, Gio.DBusCallFlags.NONE, timeout, None).unpack()


def service_for_pid(pid: int):
    bus = _bus()
    names = _dbus(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames")[0]
    for n in names:
        if not n.startswith("org.kde.") and not n.startswith("org."):
            continue
        try:
            p = _dbus(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                      "GetConnectionUnixProcessID", GLib.Variant("(s)", (n,)))[0]
        except Exception:
            continue
        if p == pid and n.startswith("org.kde."):
            return n
    return None


def _children(bus, svc, path):
    xml = _dbus(bus, svc, path, "org.freedesktop.DBus.Introspectable", "Introspect")[0]
    return re.findall(r'<node name="([^"]+)"', xml)


def action_paths(svc: str) -> list[str]:
    bus = _bus()
    out = []
    for top in _children(bus, svc, "/"):
        for sub in _children(bus, svc, "/" + top):
            if re.match(r"(MainWindow|mainwindow)", sub) or "Window" in sub:
                p = f"/{top}/{sub}"
                if "actions" in _children(bus, svc, p):
                    out.append(p + "/actions")
    return out


def list_actions(w: dict, filt: str = "") -> list[str]:
    svc = service_for_pid(w["pid"])
    if not svc:
        return [f"{w['cls']} has no KDE actions on D-Bus (not a KXmlGui app) — use the tree"]
    bus = _bus()
    out = []
    for base in action_paths(svc):
        for a in _children(bus, svc, base):
            try:
                props = _dbus(bus, svc, f"{base}/{a}", "org.freedesktop.DBus.Properties", "GetAll",
                              GLib.Variant("(s)", ("org.qtproject.Qt.QAction",)))[0]
            except Exception:
                continue
            if not props.get("enabled", True) or not props.get("visible", True):
                continue
            text = (props.get("text") or "").replace("&", "")
            if filt and filt.lower() not in (a + " " + text).lower():
                continue
            chk = (" [on]" if props.get("checked") else " [off]") if props.get("checkable") else ""
            out.append(f"{a} {q(text, 50)}{chk}")
        break                                           # first main window is enough
    return sorted(set(out)) or [f"no matching actions (try without a filter)"]


def trigger_action(w: dict, name: str):
    svc = service_for_pid(w["pid"])
    if not svc:
        raise SystemExit(f"{w['cls']} has no KDE actions on D-Bus")
    bus = _bus()
    for base in action_paths(svc):
        if name in _children(bus, svc, base):
            p = f"{base}/{name}"
            props = _dbus(bus, svc, p, "org.freedesktop.DBus.Properties", "GetAll",
                          GLib.Variant("(s)", ("org.qtproject.Qt.QAction",)))[0]
            label = (props.get("text") or name).replace("&", "")
            if RISKY.search(name.replace("_", " ")) or RISKY.search(label):
                gate(f"use “{label}” in {w['cls']}")
            drive(w)
            fx.show("act", win=(active_window() or w)["g"], verb="Menu", label=label, snd="tick")
            _dbus(bus, svc, p, "org.qtproject.Qt.QAction", "trigger")
            return f"ok: triggered {name} ({label})"
    raise SystemExit(f"{name!r}: no such action — `martin-ui actions {w['w']} FILTER`")


# ---------------------------------------------------------------- global shortcuts (kglobalaccel)

def shortcuts(filt: str = "") -> list[str]:
    bus = _bus()
    comps = _dbus(bus, "org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", "allComponents")[0]
    out = []
    for c in comps:
        try:
            infos = _dbus(bus, "org.kde.kglobalaccel", c, "org.kde.kglobalaccel.Component", "allShortcutInfos")[0]
        except Exception:
            continue
        comp = c.rsplit("/", 1)[-1]
        for info in infos:
            # (contextUniqueName, contextFriendlyName, componentUniqueName, componentFriendlyName,
            #  uniqueName, friendlyName, keys, defaultKeys)
            uname, fname = info[4], info[5]
            if filt and filt.lower() not in (uname + " " + fname + " " + comp).lower():
                continue
            out.append(f"{comp}: {q(uname, 50)}" + (f" ({fname})" if fname and fname != uname else ""))
    return out[:120] + ([f"… +{len(out) - 120} more — add a filter"] if len(out) > 120 else [])


def invoke_shortcut(name: str, comp: str | None = None):
    bus = _bus()
    comps = _dbus(bus, "org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", "allComponents")[0]
    for c in comps:
        if comp and not c.endswith("/" + comp):
            continue
        try:
            names = _dbus(bus, "org.kde.kglobalaccel", c, "org.kde.kglobalaccel.Component", "shortcutNames")[0]
        except Exception:
            continue
        hit = next((n for n in names if n == name), None) or next((n for n in names if n.lower() == name.lower()), None)
        if hit:
            if RISKY.search(hit):
                gate(f"run the “{hit}” shortcut")
            fx.show("act", win=win_rect(active_window()), verb="Shortcut", label=hit, snd="tick")
            _dbus(bus, "org.kde.kglobalaccel", c, "org.kde.kglobalaccel.Component", "invokeShortcut",
                  GLib.Variant("(s)", (hit,)))
            return f"ok: invoked {c.rsplit('/', 1)[-1]}: {hit}"
    raise SystemExit(f"{name!r}: no such global shortcut — `martin-ui shortcuts FILTER`")


# ---------------------------------------------------------------- screenshot (last resort)

def shot(scope_arg: str | None, out: str | None):
    RUN.mkdir(parents=True, exist_ok=True)
    path = out or str(RUN / f"shot-{int(time.time())}.png")
    full = str(RUN / "full.png")
    subprocess.run(["spectacle", "-b", "-n", "-f", "-o", full], capture_output=True, timeout=20)
    box = None
    if scope_arg:
        kind, val = target(scope_arg)
        if kind == "win":
            box = val["g"]
        elif kind == "el":
            x, y = screen_center(val)
            g = geo(val, Atspi.CoordType.WINDOW) or (0, 0, 200, 100)
            box = [x - g[2] // 2, y - g[3] // 2, g[2], g[3]]
    crop = ["-crop", "%dx%d+%d+%d" % (box[2], box[3], box[0], box[1]), "+repage"] if box else []
    subprocess.run(["magick", full, *crop, "-resize", "1280x1280>", path], check=False)
    return path


# ---------------------------------------------------------------- relay for sandboxed brains

def reachable() -> bool:
    """Probe the accessibility bus with plain GDBus first: libatspi aborts the whole process
    (dbind-ERROR) when it can't connect, e.g. inside Codex's sandbox."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        addr = bus.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress", None,
                             GLib.VariantType("(s)"), Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
        Gio.DBusConnection.new_for_address_sync(
            addr, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None).close_sync(None)
    except Exception:
        return False
    try:
        return desktop().get_child_count() > 0
    except Exception:
        return False


def relay(argv: list[str]) -> int:
    """Codex's sandbox can't reach the accessibility bus: ask the MARTIN daemon to run it."""
    req_dir = Path.home() / "Martin" / ".requests"
    rid = uuid.uuid4().hex[:12]
    reply = req_dir / "replies" / f"{rid}.txt"
    reply.parent.mkdir(parents=True, exist_ok=True)
    tmp = req_dir / f".{rid}.tmp"
    tmp.write_text(json.dumps({"cmd": "ui", "argv": argv, "reply": str(reply)}))
    tmp.rename(req_dir / f"{rid}.json")
    end = time.time() + 90
    while time.time() < end:
        if reply.exists():
            txt = reply.read_text()
            reply.unlink(missing_ok=True)
            code, _, body = txt.partition("\n")
            sys.stdout.write(body)
            return int(code or 0)
        time.sleep(0.1)
    print("martin-ui: MARTIN didn't answer (is the daemon running?)")
    return 1


# ---------------------------------------------------------------- CLI

HELP = """martin-ui — see and drive the Plasma desktop as text (least vision first)

LOOK
  see [--desc]             windows + the active window's controls + the panel (start here)
  windows                  open windows: wN class "caption" [flags]
  tree [T] [--all|--desc|--geo|--acts|--max N]   controls of T (wN, app name, #id, shell)
  find TEXT [T] [--role R] search names/descriptions/text everywhere (or in T)
  read #id                 everything about one control, incl. full text (terminal tail)
  wait TEXT [T] [--gone] [--timeout S]   until a control with TEXT appears/disappears

ACT (each prints what changed afterwards)
  click #id [--right|--double]   press via the widget's own action; pointer only as fallback
  open #id                 open a file/folder/list item (like a double-click)
  set #id TEXT             replace a field's text / a slider's value
  focus wN|APP  close|min|max|restore|fullscreen wN  move wN X Y [W H]
  key COMBO...             e.g. ctrl+s, alt+f4, Return, Escape, ctrl+shift+t
  type TEXT                type into whatever has focus
  actions [T] [FILTER]     a KDE app's menu actions (D-Bus): name "Text"
  act [T] NAME             trigger one of those actions (no clicking)
  shortcuts [FILTER]       global shortcuts (KWin, Plasma, Spectacle…)
  shortcut NAME [COMP]     invoke one (e.g. "Overview", "Window Maximize")
  release                  put a window MARTIN staged back where it was
  do "STEP" "STEP"...      several commands in one call, stops at the first failure
                           e.g. do "focus dolphin" "key ctrl+l" "type ~/Downloads" "key Return"
  shot [T] [OUT.png]       LAST RESORT screenshot (window/element crop, ≤1280px)

T = wN | #id | app name (dolphin, konsole) | shell (panel, tray, desktop). Default: the active window.
Destructive or outward-facing presses (Delete, Send, Empty Trash, Log out…) ask the user first."""


STOP_OUTPUT = re.compile(r"^(failed|timeout|blocked|nothing showing)\b", re.M)


def batch(steps: list[str]) -> int:
    """Run several commands in one call; stop at the first one that fails. Each step
    prints what changed, so the caller sees the whole sequence in one reply."""
    import contextlib
    import io
    import shlex
    global _windows
    if not steps:
        raise SystemExit('do "STEP" "STEP"...  e.g. do "focus firefox" "key ctrl+l" "type example.com" "key Return"')
    for n, step in enumerate(steps, 1):
        argv = shlex.split(step)
        if not argv or argv[0] == "do":
            print(f"[{n}] {step!r}: not a step")
            return 2
        buf = io.StringIO()
        code, err = 0, ""
        try:
            with contextlib.redirect_stdout(buf):
                code = main(argv)
        except SystemExit as e:
            code, err = (1, str(e.code)) if isinstance(e.code, str) else (e.code or 0, "")
        _windows = None                     # the step may have changed the window list
        out = (buf.getvalue() + err).rstrip()
        print(f"[{n}] {step}\n" + ("\n".join("    " + l for l in out.splitlines()) or "    ok"))
        if code or STOP_OUTPUT.search(out):
            if n < len(steps):
                print(f"stopped: step {n} didn't work; steps {n + 1}-{len(steps)} not run")
            return code or 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP)
        return 0
    if not reachable():
        if os.environ.get("MARTIN_UI_RELAYED"):
            print("martin-ui: the accessibility bus is off. Run: busctl --user set-property org.a11y.Bus "
                  "/org/a11y/bus org.a11y.Status IsEnabled b true")
            return 1
        return relay(argv)

    if argv[0] == "do":
        return batch(argv[1:])

    cmd, rest = argv[0], argv[1:]
    opts = {"desc": "--desc" in rest, "geo": "--geo" in rest, "acts": "--acts" in rest, "all": "--all" in rest}

    def flag_val(name, default=None):
        if name in rest:
            i = rest.index(name)
            v = rest[i + 1] if i + 1 < len(rest) else default
            del rest[i:i + 2]
            return v
        return default

    mx = flag_val("--max")
    if mx:
        opts["max"] = int(mx)
    role = flag_val("--role")
    timeout = float(flag_val("--timeout", 10))
    pos = [a for a in rest if not a.startswith("--")]
    out: list[str] = []

    try:
        if cmd == "see":
            ws = windows()
            out.append("windows: " + ("; ".join(win_line(w) for w in ws) if ws else "(none)"))
            w = active_window()
            if w:
                drive(w)
                w = active_window() or w
                out.extend(window_block(w, dict(opts, max=opts.get("max", 120))))
            out.extend(shell_block(dict(opts, max=60)))
        elif cmd == "windows":
            out = [win_line(w) for w in windows()] or ["(no windows)"]
        elif cmd == "tree":
            kind, val = target(pos[0] if pos else None)
            if kind == "win":
                drive(val)
                val = next((x for x in windows() if x["id"] == val["id"]), val)
                out = window_block(val, opts)
            elif kind == "el":
                out = render(val, opts)
            elif kind == "app":
                for f in app_frames(val):
                    out += render(f, opts)
            else:
                out = shell_block(opts)
        elif cmd == "find":
            if not pos:
                raise SystemExit("find TEXT [T] [--role R]")
            text = pos[0].lower()
            roots = []
            if len(pos) > 1:
                kind, val = target(pos[1])
                roots = [val] if kind in ("el", "app") else (
                    [frame_for_window(val)[1]] if kind == "win" else
                    [a for a in apps() if _safe(a.get_name) == "plasmashell"])
            else:
                roots = [a for a in apps() if app_frames(a)]

            def match(o):
                r = _safe(o.get_role_name) or ""
                if role and role not in (r, short_role(r)):
                    return False
                if r in SKIP:
                    return False
                hay = ((_safe(o.get_name) or "") + " " + (_safe(o.get_description) or "")).lower()
                if text in hay:
                    return True
                if r in TEXTY and r != "terminal":
                    return text in (text_of(o) or "").lower()
                return False

            for r in roots:
                if r is None:
                    continue
                for o in _search(r, match, limit=20 - len(out)):
                    pid, path = index_path(o)
                    ro, nm = _safe(o.get_role_name) or "?", (_safe(o.get_name) or "").strip()
                    i = ids().el(f"{pid}:{'.'.join(map(str, path))}", [pid, path, ro, nm])
                    w, _ = owner_window(o)
                    where = w["w"] if w else "shell"
                    out.append(f"#{i} " + line_for(o, ro, nm, states(o), opts) + f"  ({where})")
            out = out or [f"nothing showing matches {pos[0]!r}"]
        elif cmd == "read":
            o = resolve(int(pos[0].lstrip("#")))
            out = read(o)
            out[0] = out[0].replace("#?", "#" + pos[0].lstrip("#"), 1)
        elif cmd == "wait":
            text, gone = pos[0].lower(), "--gone" in rest
            end = time.time() + timeout
            while True:
                roots = [a for a in apps() if app_frames(a)]
                hit = any(_search(r, lambda o: text in ((_safe(o.get_name) or "") + " " + (_safe(o.get_description) or "")).lower(), 1)
                          for r in roots)
                if hit != gone:
                    out = [f"ok: {pos[0]!r} {'gone' if gone else 'is showing'}"]
                    if not gone:
                        # a window that just appeared: put it on stage before reporting
                        ws = windows(refresh=True)
                        nw = next((x for x in ws if text in (x["cap"] + " " + x["cls"]).lower() and x["act"]), None)
                        if nw:
                            drive(nw)
                        ids().save()
                        return main(["find", *([pos[0]] + pos[1:])])
                    break
                if time.time() > end:
                    out = [f"timeout: {pos[0]!r} {'still there' if gone else 'not showing'} after {timeout:g}s"]
                    break
                time.sleep(0.3)
        elif cmd == "click":
            o = resolve(int(pos[0].lstrip("#")))
            maybe_gate(o)
            btn = "right" if "--right" in rest else "left"
            out = act_and_report(scope_of(o), lambda: click(o, btn, "--double" in rest))
        elif cmd == "open":
            o = resolve(int(pos[0].lstrip("#")))
            maybe_gate(o, "open")
            out = act_and_report(scope_of(o), lambda: open_item(o))
        elif cmd == "set":
            o = resolve(int(pos[0].lstrip("#")))
            text = " ".join(pos[1:]) if len(pos) > 1 else ""
            out = act_and_report(scope_of(o), lambda: set_text(o, text), settle=0.15)
        elif cmd in ("focus", "close", "min", "max", "restore", "fullscreen", "move", "above"):
            kind, val = target(pos[0] if pos else None)
            if kind != "win":
                raise SystemExit(f"{cmd} needs a window (wN or app name)")
            if cmd == "close":
                pass                                   # apps ask about unsaved work themselves
            ok = window_op(val, cmd, pos[1:5] if cmd == "move" else ())
            time.sleep(0.25)
            out = [("ok: " if ok else "failed: ") + f"{cmd} {win_line(val)}"]
            if cmd == "focus" and ok:
                w = next((x for x in windows(refresh=True) if x["id"] == val["id"]), val)
                out.extend(window_block(w, dict(opts, max=opts.get("max", 100))))
        elif cmd == "key":
            combos = pos
            for c in combos:
                if c.lower() in RISKY_KEYS:
                    gate(f"press {c}")
            w = active_window()
            drive(w)
            w = active_window() or w
            scope = ("win", w) if w else ("shell", None)
            pretty = lambda c: [k if len(k) > 1 and k[0].isupper() else (k.upper() if len(k) == 1 else k.capitalize())
                                for k in c.split("+")]
            fx.show("key", rect=_safe(screen_rect, focused_in(w)) if w else None, win=win_rect(w),
                    verb="Keys", keys=[k for c in combos for k in (pretty(c) + ["→"])][:-1], snd="tick")

            def press_all():
                for c in combos:
                    key_combo(c)
                    time.sleep(0.05)
                return f"ok: pressed {' '.join(combos)}"
            out = act_and_report(scope, press_all)
        elif cmd == "type":
            text = " ".join(pos)
            w = active_window()
            drive(w)
            w = active_window() or w
            scope = ("win", w) if w else ("shell", None)
            fx.show("type", rect=_safe(screen_rect, focused_in(w)) if w else None, win=win_rect(w),
                    verb="Typing", label=text if len(text) < 40 else text[:39] + "…", snd="type")
            out = act_and_report(scope, lambda: type_text(text) or f"ok: typed {len(text)} chars", settle=0.15)
        elif cmd in ("actions", "act"):
            t = pos[0] if pos and (re.fullmatch(r"w\d+", pos[0]) or len(pos) > 1) else None
            args = pos[1:] if t else pos
            kind, val = target(t)
            if kind != "win":
                raise SystemExit("actions work on an app window (wN or app name)")
            if cmd == "actions":
                out = list_actions(val, args[0] if args else "")
            else:
                out = act_and_report(("win", val), lambda: trigger_action(val, args[0]))
        elif cmd == "release":
            out = [release(tell_daemon="--from-daemon" not in rest)]
        elif cmd == "shortcuts":
            out = shortcuts(pos[0] if pos else "")
        elif cmd == "shortcut":
            w = active_window()
            out = act_and_report(("win", w) if w else ("shell", None),
                                 lambda: invoke_shortcut(pos[0], pos[1] if len(pos) > 1 else None))
        elif cmd == "shot":
            t = next((p for p in pos if not p.endswith(".png")), None)
            o = next((p for p in pos if p.endswith(".png")), None)
            out = [shot(t, o) + "  (vision is the expensive path: prefer `tree`/`find` next time)"]
        else:
            print(HELP)
            return 2
    finally:
        ids().save()
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
