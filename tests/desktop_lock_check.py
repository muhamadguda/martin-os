"""Locking on Windows: Smooth's curtain first, Windows itself whenever the curtain can't be trusted.

Nothing is really locked: the calls to Windows are replaced."""
import sys
from pathlib import Path
from types import SimpleNamespace

if sys.platform != "win32":
    sys.exit("Windows only")
from martin.host import desktop

done = []
desktop.time = SimpleNamespace(sleep=lambda s: None)


def lock(screens=1, installed=True, falls=True):
    """What locking does with that many screens, with Smooth there or not, and with a curtain that falls or doesn't."""
    done.clear()
    desktop.SMOOTH = Path(sys.executable if installed else "nowhere/smooth.exe")
    desktop.subprocess = SimpleNamespace(CREATE_NO_WINDOW=0, Popen=lambda a, **k: done.append(a[1:]))
    desktop.user32 = SimpleNamespace(GetSystemMetrics=lambda n: screens, LockWorkStation=lambda: done.append("windows"),
                                     FindWindowW=lambda c, t: 1 if falls and done else None)
    desktop.lock()
    return list(done)


curtain = ["--martin", "curtain"]
assert lock() == [curtain]
assert lock(falls=False) == [curtain, "windows"]
assert lock(screens=2) == ["windows"]
assert lock(installed=False) == ["windows"]

desktop.session_locked = lambda: False
desktop.user32 = SimpleNamespace(FindWindowW=lambda c, t: 1)
assert desktop.locked()
desktop.user32 = SimpleNamespace(FindWindowW=lambda c, t: None)
assert not desktop.locked()
print("desktop lock checks passed")

# A reminder is spoken behind the curtain, which falls by itself after five minutes, but not behind Windows' lock.
import json
import tempfile

from martin import attention, daemon

with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "reminders.json"
    daemon.notify = daemon.log = lambda *a, **k: None
    for down, left in ((False, 1), (True, 0)):
        f.write_text(json.dumps([{"at": 1, "text": "tea"}]))
        said = []
        m = SimpleNamespace(REMINDERS=f, _reminders=lambda: json.loads(f.read_text()), locked=lambda: True, name="Martin",
                            ambient=SimpleNamespace(curtain=lambda: down), push=lambda: None, state="idle",
                            set_state=lambda *a, **k: None, speak=said.append, followup=lambda s: None)
        clear = {"locked": True, "meeting": False, "night": False, "shift": False, "video": False, "playing": False}
        m.attention = SimpleNamespace(m=m, current_mode=lambda: "auto", context=lambda playing: clear)
        m.attention.delivery = lambda u: attention.Attention.delivery(m.attention, u)
        assert m.attention.delivery("normal") == "hold"
        daemon.Martin.due_reminders(m)
        assert len(json.loads(f.read_text())) == left, (down, f.read_text())
        assert bool(said) == down, said
print("reminder checks passed")
