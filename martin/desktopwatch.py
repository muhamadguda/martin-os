"""Is MARTIN's desktop widget actually visible, or is an app window covering it?

Decides the orb's entrance: visible desktop -> the orb morphs out of the widget;
an app in the way -> the orb drops in from the top of the screen.

A small persistent KWin script re-checks whenever windows open, close, move,
(un)minimize, change desktop, or "show desktop" toggles, and prints a marker line
to the journal; we follow the journal, so there's no polling.
"""

import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from martin.host import WINDOWS

PLUGIN = "martin-desktopwatch"
MARK = "MARTIN_DESKTOP_COVERED="

SCRIPT = r"""
// MARTIN: report whether any normal app window overlaps the MARTIN desktop widget.
const R = %(rect)s;
function covered() {
    if (workspace.showingDesktop) return false;
    const list = workspace.stackingOrder;
    for (let i = 0; i < list.length; i++) {
        const c = list[i];
        if (!c.normalWindow || c.minimized || c.skipTaskbar || c.hidden) continue;
        if (c.desktops && c.desktops.length && c.desktops.indexOf(workspace.currentDesktop) < 0) continue;
        const g = c.frameGeometry;
        if (g.x < R.x + R.w && g.x + g.width > R.x && g.y < R.y + R.h && g.y + g.height > R.y) return true;
    }
    return false;
}
let last = null;
function report() {
    const now = covered();
    if (now !== last) { last = now; print("%(mark)s" + (now ? "1" : "0")); }
}
function watch(c) {
    // Only connect signals this KWin version actually has (names vary between releases).
    ["minimizedChanged", "frameGeometryChanged", "desktopsChanged", "desktopChanged", "hiddenChanged"]
        .forEach(n => { if (c[n] && c[n].connect) c[n].connect(report); });
}
workspace.windowList().forEach(watch);
[["windowAdded", c => { watch(c); report(); }], ["windowRemoved", report], ["windowActivated", report],
 ["currentDesktopChanged", report], ["showingDesktopChanged", report]]
    .forEach(p => { if (workspace[p[0]] && workspace[p[0]].connect) workspace[p[0]].connect(p[1]); });
last = null; report();
"""


class DesktopWatch:
    def __init__(self):
        self.covered = True          # safe default: drop from the top
        self.rect = None
        self._lock = threading.Lock()
        self._follower = None
        if WINDOWS:                 # no desktop widget there: Smooth's orb lives in the bar
            return
        threading.Thread(target=self._follow, daemon=True).start()

    _sd = {"t": 0.0, "v": False}

    def showing_desktop(self) -> bool:
        """KWin's Show Desktop mode (not visible to scripts on this KWin; ask D-Bus)."""
        if time.monotonic() - self._sd["t"] > 0.4:
            try:
                out = subprocess.run(["qdbus6", "org.kde.KWin", "/KWin", "org.freedesktop.DBus.Properties.Get",
                                      "org.kde.KWin", "showingDesktop"], capture_output=True, text=True, timeout=1).stdout
                self._sd["v"] = out.strip() == "true"
            except Exception:
                self._sd["v"] = False
            self._sd["t"] = time.monotonic()
        return self._sd["v"]

    def widget_visible(self) -> bool:
        return not WINDOWS and self.rect is not None and (self.showing_desktop() or not self.covered)

    def set_rect(self, x, y, w, h):
        if WINDOWS:
            return
        rect = {"x": int(x), "y": int(y), "w": int(w), "h": int(h)}
        with self._lock:
            if rect == self.rect:
                return
            self.rect = rect
        threading.Thread(target=self._load, daemon=True).start()

    def forget(self):
        with self._lock:
            self.rect = None
            self.covered = True
        if not WINDOWS:
            self._unload()

    # ---- KWin script ----
    def _qdbus(self, *args):
        return subprocess.run(["qdbus6", "org.kde.KWin", *args], capture_output=True, text=True, timeout=5).stdout.strip()

    def _unload(self):
        try:
            self._qdbus("/Scripting", "org.kde.kwin.Scripting.unloadScript", PLUGIN)
        except Exception:
            pass

    def _load(self):
        with self._lock:
            rect = dict(self.rect) if self.rect else None
        if not rect:
            return
        self._unload()
        f = Path(tempfile.gettempdir()) / f"{PLUGIN}.js"
        f.write_text(SCRIPT % {"rect": json.dumps(rect), "mark": MARK})
        try:
            sid = self._qdbus("/Scripting", "org.kde.kwin.Scripting.loadScript", str(f), PLUGIN)
            if sid.lstrip("-").isdigit() and int(sid) >= 0:
                self._qdbus(f"/Scripting/Script{sid}", "org.kde.kwin.Script.run")
                print(f"desktopwatch: watching widget at {rect}", flush=True)
        except Exception as e:
            print("desktopwatch: couldn't load KWin script:", repr(e), flush=True)

    # ---- journal follower ----
    def _follow(self):
        while True:
            try:
                p = subprocess.Popen(["journalctl", "--user", "-f", "-n", "0", "-o", "cat", "--grep", MARK],
                                     stdout=subprocess.PIPE, text=True)
                self._follower = p
                for line in p.stdout:
                    i = line.find(MARK)
                    if i >= 0:
                        self.covered = line[i + len(MARK):].strip().startswith("1")
            except Exception:
                pass
            time.sleep(3)
