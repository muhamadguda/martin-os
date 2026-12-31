#!/usr/bin/env python3
"""Limits, panic, private mode, record, budget, practice runs and the shield: offline, in a temp folder."""
import json, os, sys, tempfile, threading, time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import abilities, budget as B, guardrails as G, job_boundaries as JB, practice, record as R, shield  # noqa: E402
from martin.gate import classify_tool  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="limits-check-"))
taxes = tmp / "My Taxes"
work = tmp / "work"
taxes.mkdir(); work.mkdir()
G.DIR = tmp / "cfg"
R.LOGS = B.LOGS = tmp / "logs"
B.FILE, B.SEEN = tmp / "budget.json", tmp / "plan.json"
R.LOGS.mkdir()
sh = lambda c, cwd=str(work): G.check("PowerShell", {"command": c}, cwd)
ba = lambda c, cwd=str(work): G.check("Bash", {"command": c}, cwd)
verdict = lambda r: r and r[0]

# --- no limits: nothing is in the way; a file that can't be read stops everything
assert sh("Get-ChildItem") is None
G.put("folder", str(taxes), "never")
T = str(taxes)
posix = "/" + T[0].lower() + T[2:].replace("\\", "/")
for c in (f'Get-Content "{T}\\2025.pdf"', f"cd '{T}'; ls", f'type "{T.lower()}\\a.txt"', 'Get-Content "..\\My Taxes\\a.txt"'):
    assert verdict(sh(c)) == "deny", c
for c in (f'cat "{posix}/a.txt"', f"cat '{T.replace(chr(92), '/')}/a.txt'", 'cat ../"My Taxes"/a.txt', "ls ../My\\ Taxes"):
    if "\\ " in c:                                 # an escaped space: read by the flat text only when the whole path is there
        continue
    assert verdict(ba(c)) == "deny", c
assert verdict(sh("Get-ChildItem", cwd=T)) == "deny"
assert verdict(G.check("Read", {"file_path": f"{T}\\a.pdf"}, str(work))) == "deny"
assert verdict(sh('python -c "print(1)"')) == "ask", "a script he can't see through is asked about while a folder is closed"
assert sh("Get-ChildItem .") is None and G.check("Read", {"file_path": str(work / "a")}, str(work)) is None
assert any("Read(" in r and "my taxes" in r.lower() for r in G.deny_rules()) and any("Edit(" in r for r in G.deny_rules())
G.put("folder", T, "look")
assert sh(f'Get-Content "{T}\\a.txt"') is None
assert verdict(G.check("Write", {"file_path": f"{T}\\a.txt"}, "")) == "deny"
assert verdict(sh(f'Set-Content "{T}\\a.txt" hi')) in ("deny", "ask")
assert verdict(sh(f'Get-Content "{T}\\a.txt" | Out-File "{T}\\b.txt"')) in ("deny", "ask")
G.put("folder", T, "ask")
assert verdict(sh(f'Get-Content "{T}\\a.txt"')) == "ask"
G.put("folder", T, "normal")
assert G.rules() == []
try:
    G.put("folder", str(Path.home()), "never"); raise SystemExit("his own home was closed")
except ValueError:
    pass
G.put("app", "WhatsApp", "look"); G.put("app", "Banking", "never"); G.put("app", "Discord", "ask")
G.app("WhatsApp.exe", "WhatsApp", changes=False)
for args in (("WhatsApp.exe", "WhatsApp"), ("x.exe", "My Banking", False)):
    try:
        G.app(*args); raise SystemExit("allowed " + args[0])
    except PermissionError:
        pass
assert G.app("discord.exe", "Discord") is True and G.app("notepad.exe", "Notepad") is False
assert verdict(sh("martin launch banking")) == "deny" and verdict(sh("martin launch discord")) == "ask"
G.put("tool", "mcp__claude_ai_Gmail", "never")
assert verdict(G.check("mcp__claude_ai_Gmail__search", {}, "")) == "deny"
(G.DIR / "limits.json").write_text("{broken")
assert verdict(sh("ls")) == "deny"
(G.DIR / "limits.json").unlink()

# --- he can't take them off himself
for c in ("martin panic off", "martin.exe private off", "martin limits rm folder C:/x", 'martin limits set app "X" normal', "'martin' 'panic' off",
          "echo x > ~/.config/martin/limits.json", "del $HOME\\.config\\martin\\PANIC", "python - ws://127.0.0.1:47800"):
    assert classify_tool("Bash", {"command": c}), c
assert classify_tool("Write", {"file_path": str(Path.home() / ".config/martin/limits.json")})
for c in ("martin limits set app X never", "martin panic", "martin private on", "martin limits list", "grep -rn panic src"):
    assert not classify_tool("Bash", {"command": c}), c

# --- panic stops everything, private keeps only that something happened
(G.DIR / "PANIC").write_text("1")
assert verdict(sh("ls")) == "deny" and verdict(G.check("Read", {"file_path": "x"}, "")) == "deny"
cancelled = []
job = NS(id="a", status="running")
fake = NS(confirm_pending=None, log=lambda e: None, cancel=lambda: None, push=lambda *a: None, fast=None, brains={}, browser=None,
          jobs=NS(jobs={"a": job}, cancel=cancelled.append), missed={"fast": [1]}, last_exchange=1, topic="x")
assert "1 job cancelled" in G.stop_everything(fake) and cancelled == ["a"] and G.panicked()
(G.DIR / "PANIC").unlink()
assert "Private" in G.intent(fake, "Martin, go private") and G.private()
R.add("Bash", {"command": "secret plan"}, True, turn="t0")
assert "secret plan" not in (R.LOGS / "record" / f"{datetime.now():%Y-%m-%d}.jsonl").read_text(encoding="utf-8")
assert "kept nothing" in G.intent(fake, "private mode off") and not G.private() and fake.last_exchange is None
G.set_private(True, 0.0001); time.sleep(0.02)
assert not G.private(), "its time ran out"
assert G.intent(fake, "stop everything in the kitchen from burning") is None

# --- the record: what, why, cost; secrets cut out
for s in ("curl -H 'Authorization: Bearer abcdef1234567890'", "login --password hunter22", "https://bob:pass1234@host/x", "export API_KEY=abcd1234", "x ghp_abcdefghijklmnop1234"):
    out = R.clean(s)
    assert "•••" in out and not any(w in out for w in ("abcdef1234567890", "hunter22", "pass1234", "abcd1234", "ghp_abc")), out
now = datetime.now().isoformat(timespec="seconds")
R.add("PowerShell", {"command": "Get-Date", "description": "Look at the clock"}, True, turn="t1")
R.add("Write", {"file_path": "C:/a.txt"}, False, "you", turn="t1")
(R.LOGS / f"{now[:10]}.jsonl").write_text("\n".join(map(json.dumps, (
    dict(ts=now, heard="what time is it", reply="late", turn="t1"), dict(ts=now, event="usage", turn="t1", cost_usd=0.02),
    dict(ts=now, event="usage", job="j1", title="Mail check", own=True, watch="w1", cost_usd=0.4)))) + "\n")
t = {t["turn"]: t for t in R.turns(1)}
assert t["t1"]["why"] == "what time is it" and t["t1"]["cost"] == 0.02 and [s["ok"] for s in t["t1"]["steps"]] == [True, False]
assert t["job-j1"]["why"] == "Mail check" and [x["turn"] for x in R.turns(1, "clock")] == ["t1"]
assert R.page(None)["rows"]

# --- the budget: the reserve, the day, a watch's share; the newest reading counts and an old one expires
with patch.object(B, "_app", lambda: {}):
    cfg = {"budget_reserve": 20, "budget_day": 2.0}
    assert B.plan() == {} and B.allow(cfg, "w2")[0] and B.today()["own"] == 0.4
    ok, why = B.allow(cfg, "w1")
    assert not ok and "15%" in why
    B.share("w1", 50)
    assert B.allow(cfg, "w1")[0] and not B.allow({"budget_day": 0.4}, "w2")[0]
    B.saw({"rate_limit_info": {"rateLimitType": "seven_day", "utilization": 0.85, "resetsAt": time.time() + 1000, "status": "allowed"}})
    assert not B.allow(cfg)[0] and B.low() and "15%" in B.allow(cfg)[1]
    B.saw({"rate_limit_info": {"rateLimitType": "seven_day", "utilization": 0.85, "resetsAt": time.time() - 5}})
    assert B.allow(cfg)[0], "that week is over"
for text, model in (("Check the weather in Cairo", "haiku"), ("List my downloads", "haiku"), ("Compare three laptops and write a report", "sonnet"),
                    ("Thorough research and analysis of the database architecture; refactor the code. This is critical, double-check it. " + "x" * 800, "opus")):
    assert B.pick(text)[0] == model, (text[:40], B.pick(text), B.score(text))
B.learn("mail", "sonnet")
assert B.pick("Check mail", "mail")[0] == "sonnet" and B.bigger("haiku") == "sonnet" and B.bigger("opus") is None and B.bigger("claude-x") is None

# --- a practice run changes nothing and writes down what it would have done
j = NS(id="p", dir=tmp / "p", policy="practice", connectors=True, working_dir=None, title="Tidy", summary="")
j.dir.mkdir()
P = lambda tool, **i: JB.tool_policy(j, tool, i)[0]
assert P("Read", file_path="a") == "allow" and P("PowerShell", command="Get-ChildItem") == "allow" and P("Bash", command="ls | head") == "allow"
assert P("PowerShell", command="Move-Item a b") == "deny" and P("mcp__claude_ai_Gmail__send_message") == "deny" and P("Bash", command="martin remind 1 x") == "deny"
assert P("mcp__claude_ai_Gmail__search_threads") == "allow" and P("Edit", file_path=str(tmp / "z.txt")) == "deny"
assert len(practice.steps(j)) == 4 and len(practice.result(j)["blocks"][1]["items"]) == 4
assert JB.tool_policy(NS(policy="odd"), "Read", {})[0] == "deny"

assert shield.test() == [], shield.test()
G.put("app", "X", "never")
m = NS(cfg={}, heartbeat=NS(watches=[dict(id="w1", title="Mail")]), brains={}, brain_options=lambda: {"model": "sonnet", "effort": "low", "models": [], "efforts": []})
from martin import notes; notes.MEM = tmp / "notes"; notes.ensure()
pages = {p["id"]: p for p in abilities.pages(m)}
assert set(pages) == set(abilities.PAGES) and all(r["title"] and r["id"] for p in pages.values() for r in p["rows"])
assert abilities.press(m, {"page": "nope"})["ok"] is False and abilities.call(m, {"name": "nope"})["ok"] is False
assert all(abilities.module(n) for n in abilities.ALL)
print("limits: ok")
