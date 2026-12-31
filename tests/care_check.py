#!/usr/bin/env python3
"""Health, apps, settings, tidying and backups: in a temp folder, with stand-ins for the registry, winget and Windows."""
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import abilities, backup as B, care as C, changes as G, gate, guardrails, tidy as T  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="care-check-")).resolve()
C.FILE, G.FILE, T.FILE, B.FILE, guardrails.DIR = tmp / "c.json", tmp / "g.json", tmp / "t.json", tmp / "b.json", tmp / "cfg"
T.HOME = tmp


def fails(f, *a, **k):
    try:
        f(*a, **k)
    except ValueError as e:
        return str(e)
    raise SystemExit(f"should have failed: {f.__name__} {a}")


# --- health: what each reading leads to
def answers(d):
    return patch.object(C, "ps", lambda cmd, timeout=60: next((v for k, v in d.items() if k in cmd), []))


with answers({"PhysicalDisk": [{"name": "A", "health": "Warning"}, {"name": "B", "health": "Healthy", "wear": 91}, {"name": "C", "health": "Healthy", "wear": 3, "temp": 40, "errors": 0}]}):
    assert [f["level"] for f in C.disks()] == ["bad", "soon"]
with answers({"FullCharged": [{"FullChargedCapacity": 20000}], "StaticData": [{"DesignedCapacity": 45000}]}):
    assert "44%" in C.battery()[0]["title"]
with answers({"PnpDevice": [{"FriendlyName": None, "InstanceId": f"PCI{i}", "code": 28} for i in range(3)] + [{"FriendlyName": "Camera", "InstanceId": "USB1", "code": 43}]}):
    f = C.drivers()
    assert len(f) == 2 and f[0]["title"] == "3 devices don't work" and "no driver" in f[0]["text"] and f[1]["fix"] == "device" and "fault" in f[1]["text"], f
with patch("shutil.disk_usage", lambda p: NS(free=60e9, total=1e12, used=9e11)):
    ago = time.time() - 10 * 86400
    assert C.space([]) == [] and "days" in C.space([[ago, 160.0]])[0]["title"] and C.space([[ago, 61.0]]) == []


# --- settings and startup, in a registry that exists only here
class Key(str):
    __enter__ = lambda s: s
    __exit__ = lambda s, *a: None


class Reg:
    HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, KEY_SET_VALUE = "HKCU", "HKLM", 2
    REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD = 1, 2, 3, 4

    def __init__(s): s.d = {}

    def OpenKey(s, root, path, *a):
        if f"{root}|{path}" not in s.d:
            raise FileNotFoundError(path)
        return Key(f"{root}|{path}")

    def CreateKeyEx(s, root, path, *a):
        s.d.setdefault(f"{root}|{path}", {})
        return Key(f"{root}|{path}")

    def QueryInfoKey(s, k): return (0, len(s.d[k]), 0)

    def EnumValue(s, k, i):
        n, (v, t) = list(s.d[k].items())[i]
        return n, v, t

    def QueryValueEx(s, k, n):
        if n not in s.d[k]:
            raise FileNotFoundError(n)
        return s.d[k][n]

    def SetValueEx(s, k, n, _, t, v): s.d[k][n] = (v, t)

    def DeleteValue(s, k, n): s.d[k].pop(n)


reg = Reg()
run = C.RUNS[0][1]
reg.d["HKCU|" + run] = {"Tea timer": ("tea.exe", 1), "SecurityHealth": ("SecurityHealthSystray.exe", 1)}
with patch.dict(sys.modules, winreg=reg), patch.dict(os.environ, APPDATA=str(tmp), ProgramData=str(tmp)):
    tea = lambda: next(s["on"] for s in C.startup() if s["name"] == "Tea timer")
    assert tea() and "no longer" in C.set_startup("tea timer", False) and not tea()
    assert "Taken back" in G.undo(1) and tea() and "Windows Security" in fails(C.set_startup, "SecurityHealth", False)
    colour = lambda: reg.d["HKCU|Software\\Clock"].get("Colour")
    assert "undo-setting" in G.set_setting("HKCU\\Software\\Clock", "Colour", "7", dword=True, why="Bigger clock") and colour() == (7, 4)
    n = G.load()[-1]["n"]
    G.set_setting("HKCU\\Software\\Clock", "Colour", "9")
    assert colour()[0] == 9 and "changed again" in fails(G.undo, n)
    G.undo(n + 1)
    assert colour()[0] == 7
    G.undo(n)
    assert colour() is None and fails(G.undo, n)
    for path in ("HKLM\\Software\\X", "HKCU\\" + run, r"HKCU\Software\Policies\X", r"HKCU\Software\Microsoft\Windows Defender\X"):
        assert fails(G.set_setting, path, "a", "1"), path

# --- apps through a stand-in winget
LIST = "Name      Id           Version Available Source\n---------------------------------------------------\nTea Timer Tea.Timer    1.0     1.2       winget\n"
state = {"list": LIST, "calls": []}


def winget(*a, timeout=0):
    state["calls"].append(a)
    if a[0] == "install":
        state["list"] += "Obsidian  Obsidian.Obs 1.16              winget\n"
    if a[0] == "uninstall":
        state["list"] = LIST
    if a[0] == "upgrade" and "--id" in a:
        state["list"] = state["list"].replace("1.0     1.2       ", "1.2               ")
    return NS(returncode=0, stdout="\r  -\r" + state["list"], stderr="")


with patch.object(G, "_winget", winget), patch.object(G, "restore_point", lambda w: True):
    assert G.installed() == [{"name": "Tea Timer", "id": "Tea.Timer", "version": "1.0", "available": "1.2", "source": "winget"}], G.installed()
    assert "is installed" in G.install("Obsidian.Obs") and "already" in G.install("obsidian.obs")
    assert "Taken back" in G.undo(G.load()[-1]["n"]) and state["calls"][-1][0] == "uninstall"
    assert "1.0 to 1.2" in G.update("Tea.Timer") and "up to date" in G.update("Tea.Timer") and fails(G.install, "x; y")
for c, w in {"martin apps install X.Y": "install", "martin apps remove X.Y": "uninstall", "martin repair fix files": "repair", "martin tidy away x": "recycle bin", "martin set-setting HKCU a b": "setting"}.items():
    assert w in (gate.classify_tool("Bash", {"command": c}) or ""), c
for c in ("martin apps find x", "martin repair look", "martin tidy big", "martin backup now", "martin undo-setting list"):
    assert gate.classify_tool("Bash", {"command": c}) is None, c

# --- tidying: only counted and moved inside the temp folder; the recycle bin is never called
d = tmp / "in"
(d / "deep").mkdir(parents=True)
for name, data in {"a.jpg": b"x" * 300_000, "deep/b.jpg": b"x" * 300_000, "c.jpg": b"x" * 299_999 + b"y", "song.mp3": b"1", "odd.xyz": b"1"}.items():
    (d / name).write_bytes(data)
    os.utime(d / name, (time.time() - 1000,) * 2)
assert [{Path(p).name for p in ps} for _, ps in T.twice(str(d))] == [{"a.jpg", "b.jpg"}]
assert T.big(str(d))["files"][0][0] == 300_000 and T.old(str(d)) == []
assert "2 into Pictures" in T.sort(str(d)) and (d / "Pictures/a.jpg").exists() and (d / "odd.xyz").exists() and (d / "deep/b.jpg").exists()
assert "3 files" in T.back() and (d / "a.jpg").exists() and fails(T.back)
for p in (tmp, tmp.parent, tmp / "Martin/memory/x", tmp / "AppData/x", d, Path("C:/Windows/x")):
    assert T.refuse(p), p
assert T.refuse(d / "a.jpg") == ""
guardrails.put("folder", str(d), "never")
assert fails(T.big, str(d)) and T.refuse(d / "a.jpg")
(guardrails.DIR / "limits.json").unlink()

# --- backups: everything comes back as it was; damage is found and mended; nothing is overwritten
src, disk = tmp / "docs", tmp / "disk"
(src / "sub").mkdir(parents=True)
(src / "node_modules").mkdir()
disk.mkdir()
photo = os.urandom(2_500_000)
(src / "letter.txt").write_text("one")
(src / "sub/photo.jpg").write_bytes(photo)
(src / "node_modules/x").write_text("x")
B._save(folders=[str(src)])
assert fails(B.now) and fails(B.set_place, str(src)) and "Backups go to" in B.set_place(str(disk)) and "2 files" in B.now()
time.sleep(1.1)
(src / "letter.txt").write_text("two!")
B.now()
assert len(B.lists(B.store())) == 2 and "good: 2 of 2" in B.test()
first = B.lists(B.store())[0].stem
(src / "sub/photo.jpg").rename(tmp / "moved.jpg")
assert "is back" in B.restore(str(src / "sub/photo.jpg")) and (src / "sub/photo.jpg").read_bytes() == photo
B.restore("letter.txt", when=first)
assert next(src.glob("letter (from*")).read_text() == "one" and (src / "letter.txt").read_text() == "two!"
assert "2 files" in B.restore(str(src), into=str(tmp / "out")) and (tmp / "out/sub/photo.jpg").read_bytes() == photo
blob = B._blob(B.store(), B._files(B.lists(B.store())[-1])[str(src / "sub/photo.jpg")][0])
raw = bytearray(blob.read_bytes())
raw[5000] ^= 255
blob.write_bytes(raw)
assert "photo.jpg" in fails(B.test) and "damaged" in fails(B.restore, "photo.jpg", into=str(tmp / "o2")) and not any((tmp / "o2").glob("*"))
time.sleep(1.1)
B.now()
assert "good" in B.test()
assert "in" in B.folder(str(d), True) and "docs" in B.folder("in", False) and fails(B.folder, "docs", False)

# --- MARTIN's own data goes to GitHub: only to a private repository, never with a key in it
import subprocess  # noqa: E402
home, hub = tmp / "hub-home", tmp / "hub.git"
data = home / "Martin"
data.mkdir(parents=True)
g = lambda *a: subprocess.run(["git", "-C", str(data), "-c", "user.name=T", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", "--bare", str(hub)], check=True)
g("init", "-q", "-b", "main"); (data / "a.md").write_text("one"); g("add", "-A"); g("commit", "-q", "-m", "first")
g("remote", "add", "origin", "https://github.com/x/data.git"); g("config", f"url.{hub.as_uri()}.insteadOf", "https://github.com/x/data.git")
real, B.HOME, kept = B._run, home, B.HOME
said = ["PRIVATE"]
B._run = lambda *a: NS(returncode=0, stdout="https://github.com/x/data.git", stderr="") if "get-url" in a else NS(returncode=0 if said[0] else 1, stdout=said[0], stderr="") if a[0] == "gh" else real(*a)
there = lambda: subprocess.run(["git", "--git-dir", str(hub), "log", "--format=%an %s", "main"], capture_output=True, text=True).stdout.splitlines()
(data / "a.md").write_text("two")
said[0] = "PUBLIC"; assert "isn't private" in fails(B.github) and not there()
said[0] = ""; assert "can't be reached" in fails(B.github) and not there()
said[0] = "PRIVATE"; assert "1 files" in B.github() and len(there()) == 2 and there()[0].startswith("T MARTIN data") and B.load()["github"]
assert "0 files" in B.github() and len(there()) == 2
(data / "k.txt").write_text("gh" + "p_" + "a1" * 18); assert "k.txt" in fails(B.github) and len(there()) == 2
(data / "k.txt").unlink(); told = []
hm = NS(log=told.append, heartbeat=NS(alert=lambda *a, **k: told.append(a)))
B._daily_github(hm, B.load(), time.time(), True); assert not told
B._daily_github(hm, B.load(), time.time() + 23 * 3600, True); assert "is on GitHub" in told.pop()["said"]
B._run, B.HOME = real, kept

m = NS(cfg={}, attention=NS(presence=lambda: {"idle": 999}), heartbeat=NS(alert=lambda *a, **k: None))
for p in ("repair", "apps", "tidy", "backup"):
    assert abilities.module(p).page(m)["title"], p
print("care: ok")
