#!/usr/bin/env python3
"""Windows, modes, marked text, projects and small apps, on a hidden desktop with windows of its own: the user's stay untouched."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import hidden as H  # noqa: E402
H.NAME = "MARTINDESK"

FORM = '''param($t,$x) Add-Type -A System.Windows.Forms; $f=New-Object Windows.Forms.Form -Property @{Text=$t;Width=420;Height=260;StartPosition="Manual";Left=$x;Top=120}
$b=New-Object Windows.Forms.RichTextBox -Property @{AccessibleName="Letter";Text="Dear Lena, this are a letter.";Dock="Fill"}; $f.Controls.Add($b); $f.Add_Shown({$b.Select(11,18)}); [void]$f.ShowDialog()'''

def child(tmp):
    H.enter(); from martin import uia  # noqa: F401  (first, so that COM starts the way it needs)
    from martin import abilities, guardrails, modes as M, notes, routine, selection as S, smallapps as A, windowing as W, workspace as P
    W.FILE, M.FILE, P.FILE, guardrails.DIR, A.ROOT, routine.FILE = tmp / "w.json", tmp / "m.json", tmp / "p.json", tmp / "cfg", tmp / "apps", tmp / "r.json"
    mine = lambda: {w["title"]: w for w in W.look() if w["title"].startswith("Desk ")}
    for _ in range(80):
        if len(mine()) == 2: break
        time.sleep(0.25)
    assert set(mine()) == {"Desk one", "Desk two"}, W.look()
    W.save("Work"); at = mine()["Desk one"]["at"]
    h = mine()["Desk one"]["id"]
    W.place(h, [500, 300, 900, 560], "normal"); time.sleep(.2); assert mine()["Desk one"]["at"] == [500, 300, 900, 560]
    said = W.restore("work"); time.sleep(.2); assert "2 windows" in said and mine()["Desk one"]["at"] == at, (said, mine())
    assert "Cleared 2" in W.clear() and (time.sleep(.3) or all(w["show"] == "min" for w in mine().values()))
    assert W.intent(None, "Bring everything back.") == "2 windows are back." and (time.sleep(.3) or all(w["show"] == "normal" for w in mine().values()))
    assert W.intent(None, "clear the desk of my argument") is None
    assert W._visible([9000, 9000, 9400, 9300])[0] < 9000 and W._visible(at) == at
    # an app behind the edge comes back into reach when it is let go
    with patch.object(W, "watch_edges", lambda: None):
        assert "left" in W.slide("Desk two", "left"); k, a = next(iter(W._read()["slide"].items()))
        hid, shown = W._spots(a)
        with W.pixels(): W._move(int(k), shown, hid, 40)
        time.sleep(.2); assert hid[2] <= 2 and mine()["Desk two"]["at"][2] <= 60, mine()
        W.release_all(); time.sleep(.3); assert mine()["Desk two"]["at"][0] > 100 and not W._read().get("slide")
    assert {r["group"] for r in W.page(None)["rows"]} >= {"Desk", "Saved groups"}
    # modes: what they changed is put back
    log = []
    m = NS(attention=NS(set_mode=lambda *a: log.append(a)), log=lambda e: None, push=lambda: None, cfg={}, heartbeat=NS(alert=lambda *a, **k: log.append(a)), focus=NS(window=None), notice=lambda *a, **k: log.append(a), show_artifact=log.append, jobs=NS(start=lambda t, i: log.append((t, i))))
    assert "until" in M.intent(m, "Martin, focus mode for 25 minutes") and log[-1] == ("quiet", 25); time.sleep(.3)
    assert sorted(w["show"] for w in mine().values()) == ["min", "normal"] and M.current() == "focus"
    assert "over" in M.intent(m, "stop focus mode") and log[-1] == ("auto",); time.sleep(.3); assert all(w["show"] == "normal" for w in mine().values())
    assert M.intent(m, "what is calm mode good for") is None
    M._save({"drain": {"points": [[time.time() - 1800, 80]]}}); M.learn_drain({"pct": 70, "status": "Discharging"})
    assert 19 < M._read()["drain"]["rate"] < 21 and M.left(65, 20) == 3
    M._save({**M._read(), "battery": {"until": time.time() + 8 * 3600}}); assert "not" in M.advice({"pct": 65, "status": "Discharging"}) and M.advice({"pct": 65, "status": "Charging"}) == ""
    # marked text, and what the window says
    g = S._read(h, True)
    assert g["text"] == "this are a letter." and g["can_write"] and "Desk one" in g["title"], g
    from martin import taint; taint.FILE = tmp / "taint.json"
    m.focus.window = {"id": h, "hidden": False}
    with patch.object(S, "grab", lambda *a, **k: g):
        assert "marked: this are a letter." in S.context(m, "fix this please") and S.context(m, "what is the weather") == "" and S.context(m, "I like this song very much") == ""
        guardrails.set_private(True); assert S.context(m, "fix this") == ""; guardrails.set_private(False)
    guardrails.put("app", "powershell", "never"); assert S._read(h, True) == {}; (guardrails.DIR / "limits.json").unlink()
    # projects: each comes back as it was left
    P.desktop_dir = lambda: tmp; (tmp / "one").mkdir(); (tmp / "two").mkdir()
    P.add("Album", str(tmp / "one")); P.add("Shop", str(tmp / "two")); assert (tmp / "Album.lnk").exists() and "Album" in P.context()
    from martin import host
    with patch.object(host, "open_target", lambda t: log.append(("open", t))):
        assert P.intent(m, "switch to shop").startswith("Shop"); time.sleep(.3)
        assert log[-1] == ("open", str(tmp / "two")) and all(w["show"] == "min" for w in mine().values()) and len(P.load()["all"]["Album"]["windows"]) == 2
        P.switch(m, "album"); time.sleep(.3); assert all(w["show"] == "normal" for w in mine().values())
        assert P.intent(m, "open the door") is None and P.press(m, "Shop", "rm") and (tmp / "two").is_dir() and not (tmp / "Shop.lnk").exists()
    # small apps are locked in whatever they say
    assert "making" in A.say(m, "make me a tea timer") and "tea-timer" in log[-1][1]
    f = A.ROOT / "tea-timer/index.html"; f.write_text('<html><head><meta http-equiv="content-security-policy" content="default-src *"><title>Tea</title></head></html>')
    assert A.safe("tea-timer").count("ontent-") and "default-src *" not in f.read_text() and "default-src 'none'" in f.read_text() and A.page(m)["rows"][0]["title"] == "Tea"
    assert A.press(m, "tea-timer", "rm") and A.names() == []
    for p in ("mode", "project", "windows", "app", "this", "capture", "signs"): assert abilities.module(p).page(m)["title"], p
    from martin import devices as D
    assert D.sounds() is not None and isinstance(D.known(), list)
    print("child ok", flush=True)

if len(sys.argv) > 1:
    sys.exit(child(Path(sys.argv[1])))
tmp = Path(tempfile.mkdtemp(prefix="desk-check-")); H.FILE = tmp / "h.json"; (tmp / "form.ps1").write_text(FORM)
H._command = lambda t: ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(tmp / "form.ps1"), t, "200" if t.endswith("one") else "700"]
try:
    H.open_("Desk one"); H.open_("Desk two")
    r = subprocess.run([sys.executable, "-X", "utf8", __file__, str(tmp)], capture_output=True, text=True, encoding="utf-8", timeout=100)
    assert r.returncode == 0 and "child ok" in r.stdout, r.stdout[-800:] + r.stderr[-1500:]
finally:
    H.end()
print("desk: ok")
