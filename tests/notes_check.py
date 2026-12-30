#!/usr/bin/env python3
"""The vault, promises, the small local brain, the second opinion and parts: offline, in a temp folder, with stand-ins."""
import http.server, json, sys, tempfile, threading, time
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import budget, checkpoints, guardrails, local, notes as N, oneshot, parts, recall, second  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="notes-check-"))
N.MEM, checkpoints.ROOT, guardrails.DIR = tmp / "Martin/memory", tmp / "cp", tmp / "cfg"
N.MEM.mkdir(parents=True)

def fails(f, *a, **k):
    try:
        f(*a, **k)
    except (ValueError, oneshot.Unavailable) as e:
        return str(e)
    raise SystemExit(f"should have failed: {f.__name__} {a}")

assert N.save("Lena", "Vegetarian, likes the Harz", "people", ["Weekend trip"]) == "Saved to Lena."
assert N.save("lena", "vegetarian, likes the harz").startswith("Already") and "Saved" in N.save("Lena", "Moved to Bonn")
N.save("Weekend trip", "By train, with [[Lena]]", "projects")
f = N.find("lena")
assert f == N.MEM / "people/Lena.md" and "[[Weekend trip]]" in f.read_text(encoding="utf-8") and f.read_text(encoding="utf-8").count("- 20") == 2
assert N.linked(f) == (["Weekend trip"], ["Weekend trip"]) and (N.MEM / ".obsidian/app.json").exists()
(N.MEM / ".obsidian/app.json").write_text('{"mine": 1}'); N.ensure()
assert "mine" in (N.MEM / ".obsidian/app.json").read_text(), "the user's Obsidian settings stay"
assert "password" in fails(N.save, "Bank", "password: hunter2222") and fails(N.save, "x", "y", "nowhere") and fails(N.save, "", "y")
assert N.save("../../evil", "x").startswith("Saved") and not (tmp.parent / "evil.md").exists() and (N.MEM / "facts").exists()
guardrails.set_private(True); assert "Private" in fails(N.save, "A", "b"); guardrails.set_private(False)
got = N.facts_for("What does Lena like to eat?")
assert "Bonn" in got and "[[" not in got and N.facts_for("what is on today") == "" and N.facts_for("the leNA-case") != "" and not N.facts_for("Lenas")

yesterday = str(date.today() - timedelta(days=1))
N.promise("Send the photos", "Lena", yesterday); N.promise("Call the bank"); N.promise("Fix the lamp", by="2030-01-01")
assert [(p["what"], p["to"], p["by"]) for p in N.promises()] == [("Send the photos", "Lena", yesterday), ("Call the bank", "", ""), ("Fix the lamp", "", "2030-01-01")]
said = []
m = NS(heartbeat=NS(alert=lambda *a, **k: said.append(a)), cfg={}, log=lambda e: None)
N.tick(m)
assert len(said) == 1 and "was due" in said[0][2]
assert N.kept("photos") == "Kept: Send the photos." and fails(N.kept, "photos") and fails(N.kept, "the") and fails(N.promise, "x", by="soon")
said.clear(); N.tick(m); assert not said
rows = N.page(m)["rows"]
assert rows[0]["title"] == "Fix the lamp" and {"People", "Projects"} <= {r["group"] for r in rows}
assert N.say(m, "Learn to juggle. With clubs.").startswith("Saved") and N.press(m, "p:Call the bank", "kept")
with patch.object(recall, "index", lambda *a: None), patch.object(recall, "search", lambda *a, **k: [dict(path=str(f), when="2026", preview="Vegetarian  here"), dict(path="x.jsonl", when="", preview="no")]):
    got = N.ask("food")
    assert got.startswith("Lena (2026): Vegetarian here\nLinked: Weekend trip"), got

# --- the small brain: starts nothing that isn't there; drops its thinking; a stand-in answer says what it is
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.out({"status": "ok"})
    def do_POST(self):
        H.asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.out({"choices": [{"message": {"content": "<think>hm</think>\nFour."}}]})
    def out(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
s = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
with patch.object(local, "server", lambda: None), patch.object(local, "_ollama", lambda: ""):
    assert not local.available() and local.ask("x") is None and local.stand_in("x") is None
with patch.object(local, "server", lambda: Path("s")), patch.object(local, "model", lambda: Path("m")), patch.object(local, "_start", lambda: True), patch.object(local, "PORT", s.server_port):
    assert local.ask("2+2") == "Four." and local.stand_in("2+2").startswith("Four. (From my small brain")
    assert H.asked["messages"][1]["content"].startswith("2+2")

# --- the second opinion: another model than the one that did it; an answer that isn't JSON is no approval
seen = {}
def fake(m, prompt, model="", **k):
    seen.update(model=model, prompt=prompt); return seen["say"]
with patch.object(oneshot, "ask", fake), patch.object(second, "_codex", lambda *a: None), patch.object(budget, "low", lambda: False):
    seen["say"] = 'Here: ```json\n{"ok": false, "problems": ["The price is wrong"], "summary": "No."}\n```'
    r = second.review(m, "Find the price", "9 €", "sonnet")
    assert r["ok"] is False and r["problems"] == ["The price is wrong"] and r["by"] == "Opus" and seen["model"] == "opus"
    seen["say"] = "Looks good to me"
    assert second.review(m, "a", "b", "opus")["ok"] is None and seen["model"] == "sonnet"
assert oneshot.data('x {"a": [1]} y') == {"a": [1]} and oneshot.data("[1, 2]") == [1, 2] and fails(oneshot.data, "none")
with patch.object(budget, "allow", lambda *a: (False, "the reserve")):
    assert fails(oneshot.ask, m, "x", own=True) == "the reserve"
assert all(p["for"] and p["from"] and p["mb"] for p in parts.PARTS.values())
assert all(len(sha) in (0, 64) and url.startswith("https://huggingface.co/") and (sha or size < 5e6) for p in parts.PARTS.values() for _, url, size, sha in p.get("files", ()))
print("notes: ok")
