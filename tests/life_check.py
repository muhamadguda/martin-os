#!/usr/bin/env python3
"""Timeline, habits, showing, planning, money, trips, home, health, music, code, invoices, learning, passwords. Temp folders and stand-ins only."""
import http.server, json, os, re, shutil, struct, subprocess, sys, tempfile, threading, time, wave
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import abilities, business as BZ, coding as CO, gate, guardrails, habits as HB, money as MO, music as MU, oneshot, outings as OU, planner as PL, seen as SE, smarthome as SH, store, study as ST, teach as TE, templates, vault as VA, wellbeing as WB  # noqa: E402
tmp = Path(tempfile.mkdtemp(prefix="life-check-"))
from martin import artifacts as _art; _art.ROOT = tmp / "artifacts"      # not among the user's own
SE.DIR = tmp / "seen"; HB.FILE, MO.FILE, OU.FILE, PL.FILE, WB.FILE, MU.FILE, CO.FILE, CO.LOGS, BZ.FILE, BZ.DIR, ST.DIR, VA.FILE, SH.FILE, templates.FILE, TE.FILE, guardrails.DIR = (tmp / x for x in ("hb", "mo", "ou", "pl", "wb", "mu", "co", "logs", "bz", "inv", "study", "vault.json", "home.json", "tpl", "teach.jsonl", "cfg"))
def fails(f, *a, **k):
    try: f(*a, **k)
    except ValueError as e: return str(e)
    raise SystemExit(f"should have failed: {f.__name__} {a}")
alerts, jobs, arts = [], [], []
m = NS(cfg={}, log=lambda e: None, push=lambda *a: None, notice=lambda *a, **k: alerts.append(a), show_artifact=arts.append, heartbeat=NS(alert=lambda *a, **k: alerts.append(a)), jobs=NS(start=lambda t, i, **k: jobs.append((t, i))), locked=lambda: False, focus=NS(window=None),
       attention=NS(context=lambda: {"meeting": False}), confirm=lambda w: yes["ok"], state="idle")
yes = {"ok": True}

# --- the timeline: unreadable on the disk, found again, forgotten on request, nothing without your yes
grab = {"app": "Chrome", "title": "Flights to Cairo", "all": "MS 777 leaves at 14:20\nGate opens 13:30\nLufthansa LH 582"}
from martin import selection, host
with patch.object(selection, "_window", lambda m: 5), patch.object(selection, "grab", lambda *a, **k: dict(grab)), patch.object(host, "idle", lambda: 1):
    SE.tick(m); assert not list(SE.DIR.glob("*.seen")); SE.switch(True, 14); SE.tick(m); SE.tick(m)
    f = next(SE.DIR.glob("*.seen")); assert b"Cairo" not in f.read_bytes() and len(f.read_bytes().splitlines()) == 1
    hit = SE.find("cairo gate"); assert len(hit) == 1 and hit[0]["app"] == "Chrome" and SE.find("berlin") == []
    guardrails.set_private(True); grab["all"] = "a completely different page about secret things here"; SE.tick(m); guardrails.set_private(False); assert SE.find("secret") == []
    old = SE.DIR / "2020-01-01.seen"; old.write_bytes(b"x"); SE.tick(m); assert not old.exists()
    SE.keep("Old", "yesterday's news", "kept", time.time() - 7200) if datetime.now().hour >= 2 else None; SE.forget("hour"); assert SE.find("cairo") == [] and (datetime.now().hour < 2 or SE.find("kept"))
    SE.forget("all"); assert not list(SE.DIR.glob("*.seen"))

# --- habits: the same time on most days, not chance
today = 20000; wk = [d for d in range(today, today - 9, -1) if (d + 3) % 7 < 5][:5]
assert [(p["days"], p["at"]) for p in HB.patterns({"app:Spotify": [[d, 541 + i] for i, d in enumerate(wk[:4])]}, today)] == [("weekdays", 540)]
assert HB.patterns({"app:X": [[d, 300 * i] for i, d in enumerate(wk[:4])]}, today) == [] and HB.patterns({"app:X": [[wk[0], 5]]}, today) == []
assert (p := HB.patterns({"ask:play jazz": [[today - 7 * k, 1200] for k in range(3)]}, today)) and p[0]["days"].endswith("days") and "20:00" in HB.words(p[0])
HB.heard("Play some jazz!"); assert "ask:play some jazz" in HB.load()["seen"]; HB.heard("word " * 30); assert len(HB.load()["seen"]) == 1; HB.press(m, "on", ""); HB.heard("play it again"); assert HB.load()["seen"] == {}

# --- showing: names and blanks, no passwords
text, vals = TE.steps([{"do": "window", "what": "Shop", "text": "Orders"}, {"do": "click", "what": "New order", "role": "button"}, {"do": "click", "what": "New order", "role": "button"}, {"do": "fill", "what": "Client:", "text": "Lena"}, {"do": "password", "what": "PIN"}, {"do": "unknown", "what": "x"}, {"do": "click", "what": "Save", "role": "button"}])
assert vals == {"client": "Lena"} and "{client}" in text and text.count("New order") == 1 and "themselves" in text and "  4. press the button “Save”" in text, text
with patch.object(TE.subprocess, "Popen", lambda *a, **k: NS(wait=lambda s: None, kill=lambda: None)):
    assert "Show me" in TE.intent(m, "let me show you how to file an order"); TE.FILE.write_text(json.dumps({"do": "click", "what": "Save", "role": "button"}) + "\n"); assert "I know how" in TE.intent(m, "that's how") and "file an order" in templates.load() and TE.page(m)["rows"]
    assert TE.intent(m, "let me show you how") is None

# --- planning: protected times start focus by themselves; a plan enters nothing
assert "weekdays" in PL.protect("9-11 for writing") and PL.load()[0]["what"] == "writing" and "Mon, Sat" in PL.protect("14:00-15:30 mon, sat") and fails(PL.protect, "11-9") and fails(PL.protect, "soon")
mon = datetime(2026, 12, 28, 10, 0); assert PL.due(PL.load(), mon)["what"] == "writing" and PL.due(PL.load(), mon.replace(hour=11)) is None and PL.due(PL.load(), datetime(2027, 1, 2, 10)) is None
assert PL.intent(m, "plan my week") and "Only after a clear yes" in jobs[-1][1] and "09:00 to 11:00" in jobs[-1][1] and PL.intent(m, "plan b") is None

# --- money: every way of writing it, moved on by the month, and nothing is ever paid
assert [MO.amount(x) for x in ("1.234,56 €", "1,234.56", "-12,5", "$1,200", "7")] == [1234.56, 1234.56, -12.5, 1200, 7] and MO.day("15.01.2027") == "2027-01-15"
MO.add("sub", "Spotify", "10,99", "2027-01-31", "month"); assert "went up from 10.99" in MO.add("sub", "spotify", "12.99"); MO.add("bill", "Water", "80", "2026-12-20")
up = {x["title"]: x for x in MO.upcoming(MO.load()["items"], date(2027, 2, 10))}; assert up["spotify"]["next"] == "2027-02-28" and up["Water"]["days"] < 0
assert round(MO.monthly([{"every": "year", "amount": 120, "currency": "EUR"}])["EUR"], 1) == 10
c = tmp / "bank.csv"; c.write_text("Account;DE1\n\nBuchungstag;Empfänger;Betrag\n" + "\n".join(f"0{i}.0{i}.2026;Netflix;-13,99" for i in (3, 4, 5)) + "\n06.05.2026;REWE Markt;-54,20\n07.05.2026;Employer;2.000,00\n", encoding="cp1252")
assert "5 new" in MO.import_(str(c)) and "Netflix" in MO.import_(str(c)) and "0 new" in MO.import_(str(c)); s = MO.month("2026-05"); assert s["kinds"] == {"Food": 54.2, "Software": 13.99}, s
assert MO.page(m)["rows"] and not re.search(r"\bmartin money (pay|cancel)\b", MO.__doc__)

# --- trips and shopping
OU.add("Cairo", f"{date.today() + timedelta(days=1)}", f"{date.today() + timedelta(days=5)}", "MS 777"); OU.tick(m) if datetime.now().hour >= 15 else jobs.append(("Ready for Cairo", "MS 777")); assert "Ready for Cairo" in jobs[-1][0] and "MS 777" in jobs[-1][1]; n = len(jobs); OU.tick(m); assert len(jobs) == n or datetime.now().hour < 15
OU.say(m, "a quiet keyboard", "100 EUR"); assert "up to 100 EUR" in jobs[-1][1] and "Never put anything in a basket" in jobs[-1][1] and fails(OU.add, "X", "2027-02-03", "2027-02-01")

# --- home: a stand-in Home Assistant on this PC; locks ask
calls = []
class HA(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _ok(self, d): b = json.dumps(d).encode(); self.send_response(200 if self.headers["Authorization"] == "Bearer tok" else 401); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._ok([{"entity_id": "light.desk", "state": "off", "attributes": {"friendly_name": "Desk lamp"}}, {"entity_id": "lock.door", "state": "locked", "attributes": {"friendly_name": "Front door"}}, {"entity_id": "cover.garage", "state": "closed", "attributes": {"friendly_name": "Garage", "device_class": "garage"}}, {"entity_id": "climate.room", "state": "heat", "attributes": {"friendly_name": "Room"}}, {"entity_id": "sensor.t", "state": "20", "attributes": {"friendly_name": "Room temperature"}}])
    def do_POST(self): calls.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))); self._ok([])
srv = http.server.HTTPServer(("127.0.0.1", 0), HA); threading.Thread(target=srv.serve_forever, daemon=True).start()
VA.keyring_set("home", "tok"); assert b"tok" not in VA.FILE.with_name("home.key").read_bytes(); store.save(SH.FILE, {"url": f"http://127.0.0.1:{srv.server_port}"})
assert SH.intent(m, "turn on the desk lamp") and calls[-1] == ("/api/services/light/turn_on", {"entity_id": "light.desk"}); SH.act(m, "set", "desk", "40%"); assert calls[-1][1]["brightness_pct"] == 40
yes["ok"] = False; n = len(calls); assert fails(SH.act, m, "off", "front door") and fails(SH.act, m, "on", "garage") and len(calls) == n; yes["ok"] = True; SH.act(m, "off", "front door"); assert calls[-1][0].endswith("lock/unlock")
assert fails(SH.act, m, "set", "room", "80") and SH.intent(m, "turn off the notifications") is None; SH.tick(m); assert len(SH.page(m)["rows"]) == 4; VA.keyring_set("home", "bad"); assert "token" in fails(SH.things); srv.shutdown()

# --- breaks: a pause of five minutes starts anew
d = {**WB.load(), "breaks": 50}; t0 = 1_800_000_000.0; due = [i for i in range(120) if WB.step(d, t0 + 60 * i, 3)["break"]]; assert due == [50, 100], due
WB.step(d, t0 + 60 * 120, 400); assert WB.step(d, t0 + 60 * 121, 1)["minutes"] == 0 and next(iter(d["days"].values()))["longest"] >= 118 and fails(WB.set_, "bed", "25:00") and "23:30" in WB.set_("bed", "23:30")
d = {**WB.load(), "days": {}, "since": 0.0, "last": 0.0}      # reading: the mouse moves every third minute; then ten minutes away; then back
for i in range(61): WB.step(d, t0 + 60 * i, 60 * (i % 3) + 1)
day = next(iter(d["days"].values())); assert 58 <= day["min"] <= 62 and day["longest"] == 60, day
for i in range(61, 71): WB.step(d, t0 + 60 * i, 60 * (i - 60) + 1)
WB.step(d, t0 + 60 * 71, 1); assert 59 <= day["min"] <= 63 and day["longest"] == 60, day

# --- music: an FL Studio file, loudness by the standard's own test tone, tempo, key
def ev(n, d): return bytes([n]) + (d if n < 192 else bytes([len(d)]) + d)
body = ev(199, b"21.2.3\0") + ev(156, struct.pack("<I", 128500)) + ev(194, "Nile".encode("utf-16-le") + b"\0\0") + ev(64, struct.pack("<H", 1)) + ev(9, b"\1") + ev(201, "Serum".encode("utf-16-le") + b"\0\0")
p = tmp / "a.flp"; p.write_bytes(b"FLhd" + struct.pack("<IHHH", 6, 0, 12, 96) + b"FLdt" + struct.pack("<I", len(body)) + body); g = MU.flp(p); assert (g["bpm"], g["title"], g["version"], g["channels"], g["plugins"]) == (128.5, "Nile", "21.2.3", 12, ["Serum"]), g
new = body[:9] + ev(192, "FL".encode("utf-16-le")) + bytes([172, 1, 1, 0]) + body[9:]; q26 = tmp / "b.flp"; q26.write_bytes(b"FLhd" + struct.pack("<IHHH", 6, 0, 3, 96) + b"FLdt" + struct.pack("<I", len(new)) + new); assert MU.flp(q26)["bpm"] == 128.5 and MU.flp(q26)["plugins"] == ["Serum"], MU.flp(q26)
t = np.arange(48000 * 20) / 48000; x = (10 ** (-23 / 20) * np.sin(2 * np.pi * 1000 * t)).astype(np.float32); l, r = MU.loudness(np.stack([x, x], 1), 48000); assert abs(l + 23) < 0.15 and r < .1, l
beat = np.zeros(44100 * 16, np.float32); step = int(44100 * 60 / 124); k = np.exp(-np.arange(4000) / 500) * np.sin(np.arange(4000) * .05)
for i in range(0, len(beat) - 4000, step): beat[i:i + 4000] += k
assert abs(MU.tempo(beat, 44100) - 124) <= 1.5, MU.tempo(beat, 44100)
ch = sum(np.sin(2 * np.pi * h * np.arange(44100 * 6) / 44100) for h in (220, 261.63, 329.63, 440, 523.25, 196, 246.94)).astype(np.float32); assert MU.key(ch, 44100) in ("Am", "C"), MU.key(ch, 44100)
assert MU.guess("Loop_128bpm_F#m") == {"bpm": 128.0, "key": "F#m"} and MU.guess("kick 04") == {}
import soundfile as sf
loud = np.clip(np.stack([beat, beat], 1) * 9, -1, 1); sf.write(tmp / "mix.wav", loud, 44100); q = MU.measure(tmp / "mix.wav"); assert q["clipped"] > 3 and "clips" in MU.advice(q)[0]; MU.show(m, tmp / "mix.wav"); assert arts[-1]["blocks"][0]["type"] == "stats"
MU.HOME = tmp; (tmp / "Music").mkdir(); shutil.copy(p, tmp / "Music/untitled 3.flp"); assert MU.copy("untitled", "Nile: night").name == "Nile night.flp" and MU.copy("untitled").parent.name == "Backup" and fails(MU.copy, "untitled", "Nile night") and (tmp / "Music/untitled 3.flp").exists()
MU.FL = tmp / "none"; os.replace(tmp / "mix.wav", tmp / "Music/Drum loop_124bpm.wav"); assert MU.scan(5).startswith("All 1") and MU.find("drum", 62) and not MU.find("drum", 100)
MU.FL = tmp / "Image-Line"; kicks = MU.FL / "FL Studio 2026/Data/Patches/Packs/Drums"; kicks.mkdir(parents=True); (kicks / "707 Kick.wav").write_bytes(b"x" * 6_000_000); (kicks / "Kick 9.wv").write_bytes(b"x")
assert {Path(p).name for p, _ in MU.find("kick")} == {"707 Kick.wav", "Kick 9.wv"} and not [r for r in MU.page(m)["rows"] if r["title"] == "707 Kick"]      # what FL Studio brings is found, and is no mix of theirs

# --- code: a real small repository; a failure is explained, the review reads the diff
repo = tmp / "repo"; repo.mkdir(); g = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)
g("init", "-q"); (repo / "a.py").write_text("print(1)\n"); g("add", "."); g("commit", "-qm", "one"); CO.add(str(repo), f'"{sys.executable}" a.py'); asked = []
with patch.object(oneshot, "ask", lambda m, p, **k: (asked.append((p, k)), "It divides by zero in a.py:1." if "LOG" in p else '{"say": "One bug.", "findings": [{"where": "a.py:1", "what": "x", "bad": true}]}')[1]):
    assert "fine" in CO.test(m, CO.load()[0]); (repo / "a.py").write_text("1/0\n"); assert "zero" in CO.test(m, CO.load()[0]) and "ZeroDivisionError" in asked[-1][0] and "fails" in alerts[-1][1] and CO.load()[0]["ok"] is False
    assert CO.review(m, CO.load()[0]) == "One bug." and "-print(1)" in asked[-1][0] and set(asked[-1][1]["tools"].split(",")) == {"Read", "Glob", "Grep"}
    assert fails(CO.review, m, CO.load()[0], "--output=x") and "again" in gate.classify_tool("Bash", {"command": f'martin code add "{repo}" --test "make"'})
assert CO.page(m)["rows"][0]["glyph"] == "warn"

# --- invoices
assert fails(BZ.new, "Lena", [("Logo", 300.0)]); store.save(BZ.FILE, {"me": "Gouda <Studio>", "items": []}); made = []
x = BZ.new("Lena & Co", [("Logo", 300.0), ("Site", 450.5)], tax=19, make=lambda page, f: made.append(page)); y = BZ.new("Omar", [("Beat", 100.0)], make=lambda *a: None)
assert BZ.total(x) == 893.10 and x["title"].endswith("-001") and y["title"].endswith("-002") and "Lena &amp; Co" in made[0] and "&lt;Studio&gt;" in made[0] and "893.10" in made[0]
d = BZ.load(); d["items"][0]["due"] = "2020-01-01"; store.save(BZ.FILE, d); BZ.tick(m); assert "overdue" in alerts[-1][1]; n = len(alerts); BZ.tick(m); assert len(alerts) == n and BZ.press(m, x["id"], "paid") and BZ.load()["items"][0]["paid"]

# --- learning: only from the sources, with the place
ST.new("Egypt"); (tmp / "nile.txt").write_text("The Nile is about 6650 kilometres long. It flows north into the Mediterranean Sea.\n\n" + "Cairo is the capital of Egypt and lies on the Nile's banks near the delta region.\n\n" * 3 + "Photosynthesis turns light into sugar in the leaves of plants, which is another matter.")
assert "passages" in ST.add("egypt", str(tmp / "nile.txt")); ps = ST.passages(ST.book("Egypt")); assert "6650" in ST.rank("How long is the Nile?", ps)[0]["text"] and ST.rank("quantum xylophone", ps) == []
with patch.object(oneshot, "ask", lambda m, p, **k: "About 6650 km [1]." if "QUESTION" in p else '[{"q": "How long is the Nile?", "a": "6650 km"}, {"bad": 1}]'):
    r = ST.ask(m, "Egypt", "How long is the Nile?"); assert r["places"][0].startswith("[1] nile.txt") and "1 new" in ST.cards(m, "Egypt") and len(ST.due(ST.book("Egypt"))) == 1
c0 = ST.book("Egypt")["cards"][0]; gaps = []
for _ in range(5): c0 = ST.grade(c0, True, date(2027, 1, 1)); gaps.append(c0["gap"])
assert gaps[:2] == [1, 3] and gaps == sorted(gaps) and gaps[-1] > 20 and ST.grade(c0, False, date(2027, 1, 1))["due"] == "2027-01-01"
ST.press(m, "egypt", "open"); assert any(r["id"].startswith("c:") and not r["text"] for r in ST.page(m)["rows"]); ST.press(m, "", "show"); assert any("6650" in r["text"] for r in ST.page(m)["rows"] if r["id"].startswith("c:")); ST.press(m, "c:0", "knew"); assert not ST.due(ST.book("Egypt"))
m.voice = NS(rate=22050, sound=lambda s: np.zeros(2000, np.int16) + 5)
with patch.object(oneshot, "ask", lambda *a, **k: '[["A", "It is long."], ["B", "How long?"]]'): assert "ready" in ST.talk(m, "Egypt") and wave.open(ST.book("Egypt")["talk"]).getnframes() > 4000

# --- passwords: never in a file, a log, an answer or a wrong site
typed = ["correct horse battery", "hunter2-secret"]; logs = []; m.log = logs.append
with patch.object(VA, "window", lambda *a, **k: typed.pop(0)):
    assert "example.com only" in VA.add("Shop", "https://www.example.com/login", "lena@example.com"); assert "kept" in VA.add("Bank", "bank.example", new=True)
raw = VA.FILE.read_text(); assert "hunter2" not in raw and "correct horse" not in raw and "secret" in raw
filled = []; m.browser = NS(sign_in=lambda site, user, pw: (filled.append((site, user, pw)), (True, "filled in"))[1])
assert VA.fill(m, "shop") == "filled in" and filled == [("example.com", "lena@example.com", "hunter2-secret")] and "hunter2" not in json.dumps(logs) + json.dumps(VA.page(m))
yes["ok"] = False; assert "no" in fails(VA.fill, m, "shop") and len(filled) == 1; yes["ok"] = True; VA._key.clear()
with patch.object(VA, "window", lambda *a, **k: "wrong phrase here"): assert "isn't" in fails(VA.fill, m, "shop"); fails(VA.fill, m, "shop"); fails(VA.fill, m, "shop"); assert "Wait" in fails(VA.fill, m, "shop")
assert VA.belongs("login.example.com", "example.com") and not VA.belongs("example.com.evil.io", "example.com") and not VA.belongs("notexample.com", "example.com") and VA.site_of("https://user@www.Example.com:8443/x") == "example.com" and fails(VA.site_of, "localhost")
p = {VA.strong() for _ in range(50)}; assert len(p) == 50 and all(len(x) == 20 for x in p)
for cmd in ("martin seen on", "martin phone pair", "martin vault rm Shop", "martin people level Lena family"): assert gate.classify_tool("Bash", {"command": cmd}), cmd
for cmd in ("martin seen find cairo", "martin vault list", "martin money list", "martin music find kick"): assert gate.classify_tool("Bash", {"command": cmd}) is None, cmd
for n in ("seen", "habits", "teach", "plan", "money", "trip", "health", "music", "code", "invoice", "study", "vault"): assert abilities.module(n).page(m)["title"], n
# The pairing code is shown whole: a wide picture with a file address, on a card that is finished.
from martin import phone as _P, artifacts as _A, remote as _R
_shown, _P_put = [], _P._put_away
with patch.object(_P, "running", lambda: True), patch.object(_R, "addresses", lambda: ["10.0.0.5"]), patch.object(_A, "ROOT", tmp / "art"), patch.object(_P, "HOME", tmp), \
     patch.object(_R, "home_path", lambda: tmp / "rh"), patch.object(_P, "_put_away", lambda *a: None):
    (tmp / "rh").mkdir(exist_ok=True); _P.pair(NS(show_artifact=_shown.append))
    assert _R.public_artifact(_shown[0]) is None and _R.public_artifact({"title": "x"})["title"] == "x"      # it is for this screen, not for a phone that is paired already
    # Used, the card goes and the phone is named; run out, it goes too; another card in its place stays.
    st, said, shut = _R.Store(tmp / "rh"), [], []
    pc = NS(artifact={"id": "a"}, notice=lambda *a, **k: said.append(a[1:]), close_artifact=lambda: shut.append(1))
    code = st.pair_code(); st.redeem(code, "Lena phone"); _P_put(pc, {"id": "a"}, code, set(), 0, 5); assert said == [("Phone paired", "Lena phone")] and shut == [1], (said, shut)
    _P_put(pc, {"id": "a"}, st.pair_code(), {"Lena phone"}, 0.01, 0.05); assert len(said) == 1 and len(shut) == 2
    _P_put(pc, {"id": "b"}, code, {"Lena phone"}, 0, 5); assert len(shut) == 2
_a = _shown[0]; assert _a["blocks"][0]["src"].startswith("file:///") and not _a["live"] and not _a["status"], _a
from PIL import Image as _I; from urllib.request import url2pathname as _u
_s = _I.open(_u(_a["blocks"][0]["src"][7:])).size; assert _s[0] > 2 * _s[1], _s
print("life: ok")
if sys.platform == "win32":
    from martin import mission as MI, signs as SI
    from unittest.mock import MagicMock
    d = tmp / "job-1"; d.mkdir(); fake = MagicMock(); fake.turns.return_value = [d]; fake.entries.return_value = [{"path": str(tmp / "hb"), "existed": True, "copy": "x"}]; fake.own_errand.return_value = False
    with patch.object(MI, "cp", fake): assert MI._changes(None)[0]["files"] == ["hb"]     # from a background thread, without the daemon at hand
