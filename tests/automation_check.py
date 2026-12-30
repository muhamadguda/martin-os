#!/usr/bin/env python3
"""Goals, triggers, templates, routines and his own tools: offline, in a temp folder, with stand-ins for models and the PC."""
import sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import abilities, budget, gate, goals as G, guardrails, host, notes, oneshot, routine as R, second, templates as T, tools as O, triggers as W  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="automation-check-"))
G.FILE, W.FILE, T.FILE, R.FILE = (tmp / f"{n}.json" for n in "gwtr")
O.ROOT, O.KEPT, guardrails.DIR, notes.MEM = tmp / "tools", tmp / "kept.json", tmp / "cfg", tmp / "mem"
notes.MEM.mkdir()

def fails(f, *a, **k):
    try:
        f(*a, **k)
    except ValueError as e:
        return str(e)
    raise SystemExit(f"should have failed: {f.__name__} {a}")

class Jobs:
    def __init__(self): self.jobs, self.result = {}, {}
    def start(self, title, instructions, **k):
        j = NS(id=f"j{len(self.jobs)}", title=title, instructions=instructions, status="running", dir=tmp / f"j{len(self.jobs)}", error="", summary="", used_model="sonnet", goal=k.get("goal", ""), k=k)
        j.dir.mkdir(); self.jobs[j.id] = j
        return {"id": j.id, "title": title}
    def end(self, title, status="done", text="made it"):
        j = next(j for j in self.jobs.values() if j.title == title and j.status == "running")
        j.status = status; (j.dir / "final.txt").write_text(text, encoding="utf-8")
    def cancel(self, i): self.jobs[i].status = "cancelled"
    def find(self, r): return next((j for j in self.jobs.values() if j.title == r), None)
    def going(self): return [j.title for j in self.jobs.values() if j.status == "running"]

alerts, shown, did = [], [], []
m = NS(jobs=Jobs(), cfg={}, log=lambda e: None, show_artifact=shown.append, say_line=lambda t: did.append("say " + t), handle_text=lambda t, **k: did.append("ask " + t),
       heartbeat=NS(alert=lambda *a, **k: alerts.append(a), watches=[]))
patch.object(G, "kick", lambda m, gid: None).start()       # the check makes each move itself
patch.object(budget, "allow", lambda *a: (True, "")).start()
patch.object(budget, "low", lambda: False).start()
from martin import artifacts  # noqa: E402
patch.object(artifacts, "prepare", lambda d: {"id": "art", **d}).start()

# --- a goal: planned, side by side, checked, turned down once, finished
plan = '{"title": "Trip to the Harz", "steps": [{"title": "Trains", "do": "Find trains", "check": "times", "after": []}, {"title": "Hotels", "do": "Find hotels", "check": "3", "after": [3, 2]}, {"title": "Plan", "do": "Write it", "check": "file", "after": [1, 2]}]}'
views = []
def review(m, asked, result, model="", **k):
    views.append((asked, result)); return {"by": "Opus", "problems": [], "summary": "Good.", "ok": True, **verdict}
verdict = {}
def moves(gid, most=9):
    while most and G.work(m, gid): most -= 1
    assert most, "never settles"
with patch.object(oneshot, "ask", lambda *a, **k: plan), patch.object(second, "review", review):
    g = G.add(m, "Plan a weekend in the Harz", by="2027-02-01")["id"]
    moves(g)
    assert m.jobs.going() == ["Trains", "Hotels"] and G.get(g)["title"] == "Trip to the Harz", m.jobs.going()
    assert G.get(g)["steps"][1]["after"] == [], "a step can't wait for itself or a later one"
    m.jobs.end("Trains", text="08:14 from Goslar"); moves(g)
    assert "Plan" not in m.jobs.going() and G.get(g)["steps"][0]["status"] == "done"
    verdict = {"ok": False, "problems": ["Only two hotels"]}
    m.jobs.end("Hotels"); moves(g)
    assert "Only two hotels" in [j for j in m.jobs.jobs.values() if j.title == "Hotels"][-1].instructions
    verdict = {"ok": None, "summary": "the limit"}
    m.jobs.end("Hotels", text="Three hotels"); moves(g)
    assert G.get(g)["steps"][1]["status"] == "running" and "limit" in G.get(g)["note"], "no check, no done"
    verdict = {}; G.change(g, lambda g: g.update(wait=0)); moves(g)
    assert "08:14" in m.jobs.jobs["j3"].instructions and "Three hotels" in m.jobs.jobs["j3"].instructions
    m.jobs.end("Plan"); moves(g)
    assert G.get(g)["status"] == "done" and any("Trip to the Harz" == a[1] for a in alerts) and notes.find("Trip to the Harz")
    # stuck: planned anew once, then the user is asked, and the answer gets into the next plan
    g = G.add(m, "Fix the printer")["id"]; moves(g)
    for _ in range(4):
        for t in list(m.jobs.going()): m.jobs.end(t, "failed")
        moves(g)
    assert G.get(g)["status"] == "waiting" and "stuck" in G.get(g)["question"] and G.get(g)["replans"] == 1, G.get(g)
    assert "answer" in G.page(m)["ask"].lower() and G.say(m, "Use the USB cable").startswith("Thanks")
    assert "Use the USB cable" in G._facts(G.get(g))
    moves(g); G.pause(m, g); assert not m.jobs.going() and G.get(g)["status"] == "paused" and not G.work(m, g)
    G.drop(m, g); assert G.get(g)["status"] == "dropped" and fails(G.answer, m, g, "x")
with patch.object(oneshot, "ask", lambda *a, **k: '{"steps": [], "question": "Which printer?"}'):
    g = G.add(m, "Buy ink")["id"]; moves(g); assert G.get(g)["question"] == "Which printer?"; G.drop(m, g)
def none(*a, **k): raise oneshot.Unavailable("the Claude limit is used up")
with patch.object(oneshot, "ask", none):
    g = G.add(m, "Later")["id"]; moves(g); assert G.get(g)["status"] == "planning" and "limit" in G.get(g)["note"]; G.drop(m, g)
assert fails(G.add, m, " ") and fails(G.add, m, "x", by="soon") and fails(G.find, "nothing like it")

# --- triggers
box = tmp / "in"; box.mkdir(); (box / "old.pdf").write_text("x")
n = len(m.jobs.jobs)
W.add(m, "file", str(box / "*.pdf"), do="File it"); W.tick(m)
(box / "new.pdf").write_text("half"); (box / "a.crdownload").write_text("x"); (box / "b.txt").write_text("x"); W.tick(m)
assert len(m.jobs.jobs) == n, "still being written"
W.tick(m); W.tick(m)
j = list(m.jobs.jobs.values())[n:]
assert len(j) == 1 and "new.pdf" in j[0].instructions and "old.pdf" not in j[0].instructions and "File it" in j[0].instructions and j[0].k["own"]
page = lambda p: f'<script type="application/ld+json">{{"@type": "Product", "offers": {{"price": "{p}", "priceCurrency": "EUR"}}}}</script>'
assert [W.number(x) for x in ("1.299,00 €", "1,299.00", "EGP 45 000", "19.9", "1,299", "x")] == [1299, 1299, 45000, 19.9, 1299, None]
assert W.price(page("529.00")) == (529, "EUR") and W.price('<meta property="og:price:amount" content="12,50">') == (12.5, "") and W.price("<p>only 3 € today</p>") is None
alerts.clear()
with patch.object(W, "fetch", lambda u: web[0]):
    web = [page(529)]; W.add(m, "price", "https://shop.example/x", below=500); web[0] = page(510)
    def again():
        for t in W.load(): W.change(t["id"], looked=0)
        W.tick(m)
    again(); assert not alerts
    web[0] = page(489); again(); again(); assert len(alerts) == 1 and "489 EUR, was 510" in alerts[0][2], alerts
    web = ["<p>Sold out</p>"]; W.add(m, "page", "https://shop.example/y", has="In stock"); again(); alerts.clear()
    web[0] = "<script>In stock</script><p>Sold out</p>"; again(); assert not alerts, "a script isn't text"
    web[0] = "<p>In&nbsp;stock".replace("&nbsp;", " "); again(); assert len(alerts) == 1
assert fails(W.add, m, "file", str(tmp / "nowhere/x")) and fails(W.add, m, "price", "file:///c:/x") and fails(W.fetch, "file:///c:/x")
t = W.find("in stock") if False else W.load()[0]; W.press(m, t["id"], "off"); (box / "c.pdf").write_text("x"); W.tick(m); W.tick(m); W.tick(m); assert len(m.jobs.jobs) == n + 1
W.press(m, t["id"], "rm"); assert len(W.load()) == 2 and len(W.page(m)["rows"]) == 2

# --- templates
assert "client, amount" in T.save("Invoice", "An invoice for {client} over {amount}") and "amount" in fails(T.run, m, "invoice", {"client": "Lena"})
assert "Started" in T.run(m, "invoice", {"Client": "Lena {x}", "amount": "300"}) and list(m.jobs.jobs.values())[-1].instructions == "An invoice for Lena {x} over 300"
assert T.from_job(m, "Trains", "Find trains").startswith("Saved") and T.press(m, "Find trains", "run") and T.press(m, "Invoice", "rm") and fails(T.find, "invoice")

# --- routines: the phrase, its steps in order, what fails is named
from martin.host import desktop  # noqa: E402
with patch.object(host, "launch", lambda a: did.append("launch " + " ".join(a))), patch.object(desktop, "set_volume", lambda n: did.append(f"vol {n}") or True), patch.object(desktop, "media", lambda a: False):
    did.clear(); R.save("Work time!", ["open notion", "volume 20", "play", "say Let's go.", "ask what is first"])
    assert R.intent(m, "the weather at work time") is None and not did
    assert R.intent(m, "Martin, start work time please.") == "On it."
    for _ in range(100):
        if any(a[0] == "routine:work time" for a in alerts): break
        time.sleep(0.02)
    time.sleep(0.05)
    assert did == ["launch notion", "vol 20", "say Let's go.", "ask what is first"], did
    assert "1 of 5" in alerts[-1][1] and "play" in alerts[-1][2]
    guardrails.put("app", "notion", "never"); assert "limits" in fails(R.step, m, "open notion")
    (guardrails.DIR / "limits.json").unlink()
for bad in ("explode now", "volume loud", "wait 9999", "open", "martin panic off", "martin tool keep x"): assert fails(R.check, bad)
assert R.press(m, "work time", "rm") and fails(R.run, m, "work time")

# --- his own tools: only as they were when the user said yes
d = O.folder("adder"); d.mkdir(parents=True)
(d / "tool.py").write_text('"""Adds numbers."""\nimport sys\nprint(sum(map(int, sys.argv[1:])))\n'); (d / "test.py").write_text("raise SystemExit(1)\n")
assert O.cli(["run", "adder", "1"]) == 1 and "fails" in fails(O.keep, "adder")
(d / "test.py").write_text("import tool\n"); assert O.keep("adder").startswith("Kept") and O.state("adder") == "kept" and O.cli(["run", "adder", "1", "2"]) == 0
assert O.touches("adder") == [] and "only computes" in gate.classify_tool("Bash", {"command": "martin tool keep adder"}) and gate.classify_tool("Bash", {"command": "martin tool run adder 1"}) is None
(d / "tool.py").write_text("import requests, os\nos.system('x')\n"); assert "changed" in O.state("adder") and O.cli(["run", "adder"]) == 1
assert O.touches("adder") == ["the internet", "other programs or Windows itself"] and "internet" in gate.classify_tool("PowerShell", {"command": "martin tool keep adder"})
assert gate.classify_tool("Bash", {"command": "echo {} > ~/.config/martin/tools.json"}) and fails(O.folder, "../x")
assert O.remove("adder") and not d.exists() and O.names() == [] and list((O.ROOT / "removed").iterdir())
for p in ("goal", "trigger", "template", "routine", "tool"): assert abilities.module(p).page(m)["title"]
print("automation: ok")
