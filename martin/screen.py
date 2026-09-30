"""Screen awareness: which window you're working in, given to MARTIN as context.

A small persistent KWin script reports the *id* of the focused app window whenever focus
moves (to the journal, which we follow: no polling). Titles never go to the journal: the
caption is looked up over D-Bus (~10 ms) only when you ask MARTIN something.

Left out: MARTIN's own windows, the shell, private/incognito browser windows and
password managers. Config: screen_context = true.
"""

import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

PLUGIN = "martin-focus"
MARK = "MARTIN_FOCUS="

SCRIPT = r"""
// MARTIN: report the focused app window's id (never its title).
function report(c) {
    if (!c || !c.normalWindow || c.skipTaskbar) return;
    if (c.resourceClass === "org.qt-project.qml" || c.resourceClass === "plasmashell") return;
    print("%(mark)s" + c.internalId.toString());
}
workspace.windowActivated.connect(report);
report(workspace.activeWindow);
"""

PRIVATE = re.compile(r"(Private Browsing|Incognito|InPrivate)\s*$", re.I)
SECRET_APPS = re.compile(r"keepass|bitwarden|1password|seahorse|kwalletmanager|pinentry", re.I)


class Focus:
    def __init__(self):
        self.uuid = ""
        self.since = 0.0
        threading.Thread(target=self._follow, daemon=True).start()
        threading.Thread(target=self._load, daemon=True).start()

    def _qdbus(self, *args, timeout=5):
        return subprocess.run(["qdbus6", "org.kde.KWin", *args], capture_output=True, text=True,
                              timeout=timeout).stdout.strip()

    def _load(self):
        time.sleep(0.5)                       # let the follower attach first
        f = Path(tempfile.gettempdir()) / f"{PLUGIN}.js"
        f.write_text(SCRIPT % {"mark": MARK})
        try:
            self._qdbus("/Scripting", "org.kde.kwin.Scripting.unloadScript", PLUGIN)
            sid = self._qdbus("/Scripting", "org.kde.kwin.Scripting.loadScript", str(f), PLUGIN)
            if sid.lstrip("-").isdigit() and int(sid) >= 0:
                self._qdbus(f"/Scripting/Script{sid}", "org.kde.kwin.Script.run")
        except Exception as e:
            print("screen: couldn't load KWin script:", repr(e), flush=True)

    def _follow(self):
        while True:
            try:
                p = subprocess.Popen(["journalctl", "--user", "-f", "-n", "0", "-o", "cat", "--grep", MARK],
                                     stdout=subprocess.PIPE, text=True)
                for line in p.stdout:
                    i = line.find(MARK)
                    if i >= 0:
                        uuid = line[i + len(MARK):].strip()
                        if uuid != self.uuid:
                            self.uuid, self.since = uuid, time.time()
            except Exception:
                pass
            time.sleep(3)

    def active(self):
        """{"app", "title", "class"} of the window you're in, or None."""
        if not self.uuid:
            return None
        try:
            out = self._qdbus("/KWin", "org.kde.KWin.getWindowInfo", self.uuid, timeout=1)
        except Exception:
            return None
        info = dict(l.split(": ", 1) for l in out.splitlines() if ": " in l)
        if not info.get("caption") or info.get("excludeFromCapture") == "true":
            return None
        cls = info.get("resourceClass", "")
        if SECRET_APPS.search(cls) or SECRET_APPS.search(info.get("desktopFile", "")):
            return None
        title = info["caption"].strip()
        if PRIVATE.search(title):
            title = ""
        app = app_name(info.get("desktopFile") or cls)
        # "Page title — Mozilla Firefox": drop the app name that browsers and editors append
        title = re.sub(r"\s+[—–-]\s+[^—–-]*$", "", title) if app and title.lower().endswith(app.lower()) else title
        return {"app": app, "title": title[:160], "class": cls}

    def describe(self) -> str:
        w = self.active()
        if not w:
            return ""
        return f"active window: {w['app']}" + (f' — "{w["title"]}"' if w["title"] else " (private window)")


def app_name(desktop_id: str) -> str:
    """org.kde.konsole -> Konsole, firefox -> Firefox (the .desktop Name if there is one)."""
    if not desktop_id:
        return ""
    for d in (Path.home() / ".local/share/applications", Path("/usr/share/applications")):
        f = d / f"{desktop_id}.desktop"
        if f.exists():
            try:
                m = re.search(r"^Name=(.+)$", f.read_text(errors="ignore"), re.M)
                if m:
                    return m.group(1).strip()
            except OSError:
                pass
    return desktop_id.rsplit(".", 1)[-1].replace("-", " ").title()
