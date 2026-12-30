#!/usr/bin/env python3
"""Updates against two small repositories made here: news, taking it, a bad one, going back, own changes stay. And the setup list."""
import json, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import gate, setup_guide as SG, store, updates as U  # noqa: E402
tmp = Path(tempfile.mkdtemp(prefix="update-check-")); U.FILE, SG.SKIPPED = tmp / "u.json", tmp / "s.json"
far, near = tmp / "far", tmp / "near"
def g(d, *a): return subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
def commit(text, msg): (far / "a.py").write_text(text); g(far, "add", "."); g(far, "commit", "-qm", msg)
def fails(f):
    try: f()
    except ValueError as e: return str(e)
    raise SystemExit("should have failed")
far.mkdir(); g(far, "init", "-q", "-b", "main"); commit("1", "One"); subprocess.run(["git", "clone", "-q", str(far), str(near)], check=True, capture_output=True); U.SRC = near
good = patch.object(U, "passes", lambda: "")
with good:
    assert U.look()["new"] == [] and "newest" in U.take(); commit("2", "Louder voice"); d = U.look(); assert d["new"] == ["Louder voice"]
    (near / "a.py").write_text("mine"); assert "aren't committed" in fails(U.take) and (near / "a.py").read_text() == "mine"; g(near, "checkout", "-q", "a.py")
    assert "Updated: 1" in U.take() and (near / "a.py").read_text() == "2" and U.load()["new"] == []
    assert "before" in U.back() and (near / "a.py").read_text() == "1" and "no version" in fails(U.back)
with patch.object(U, "passes", lambda: "its gate test fails"):
    assert "went back" in fails(U.take) and (near / "a.py").read_text() == "1" and U.load()["failed"] == g(far, "rev-parse", "HEAD")
alerts, started = [], []
m = NS(state="idle", jobs=NS(jobs={}), heartbeat=NS(alert=lambda *a, **k: alerts.append(a)))
from martin import host, modes  # noqa: E402
from martin.host import supervise  # noqa: E402
with good, patch.object(host, "idle", lambda: 5000), patch.object(modes, "saving", lambda: False), patch.object(supervise, "restart", lambda: started.append(1)):
    def day(**k): U._save(looked="", **k); U.tick(m)
    day(); assert not alerts                                        # the one that failed isn't offered again
    commit("3", "Fixed"); day(); assert "newer version" in alerts[-1][1] and (near / "a.py").read_text() == "1"; n = len(alerts); day(); assert len(alerts) == n
    commit("4", "More"); m.state = "listening"; day(auto=True); assert (near / "a.py").read_text() == "1"; m.state = "idle"
    commit("5", "Yet more"); day(auto=True); assert (near / "a.py").read_text() == "5" and "updated myself" in alerts[-1][1] and not started
    m.state = "speaking"; U.tick(m); assert not started; m.state = "idle"; U.tick(m); assert started
g(near, "commit", "-q", "--allow-empty", "-m", "own"); commit("6", "Six"); assert "of its own" in fails(U.take)
assert U.page(m)["rows"] and gate.classify_tool("Bash", {"command": "martin update now"}) and gate.classify_tool("Bash", {"command": "martin update"}) is None
rows = SG.page(m)["rows"]; assert rows and all(r["title"] for r in rows); first = next(r for r in rows if r["actions"]); SG.press(m, first["id"], "skip"); assert first["id"] not in [r["id"] for r in SG.page(m)["rows"]]
req = (Path(__file__).resolve().parents[1] / "requirements-windows.txt").read_text(); assert "websockets==" in req and "py-spy" not in req
if sys.platform == "win32":
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).resolve().parents[1] / "install.ps1"), "-Check", "-Speech", "-SignIn"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "martin-web" in r.stdout and "Go ahead" not in r.stdout, r.stdout + r.stderr
print("update: ok")
