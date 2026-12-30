"""Martifacts: blocks replaced in place, charts that grow, and feeds that keep them up to date. Offline."""
import json, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import artifacts as A, daemon as D, feeds as F

A.ROOT = Path(tempfile.mkdtemp())


def fails(f, *a):
    try:
        f(*a)
    except ValueError:
        return True
    return False


def wait(cond, s=6):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


# A keyed block is replaced where it stands; others are appended.
a = A.new("Laptops")["id"]
A.add_block(a, {"type": "text", "text": "one"})
A.add_block(a, {"type": "stats", "key": "n", "items": [{"label": "Found", "value": "1"}]})
A.add_block(a, {"type": "text", "text": "two"})
A.add_block(a, {"type": "stats", "key": "n", "items": [{"label": "Found", "value": "7"}]})
b = A.load(a)["blocks"]
assert [x["type"] for x in b] == ["text", "stats", "text"] and b[1]["items"][0]["value"] == "7"

# A chart grows by points, and never without end.
A.add_block(a, {"type": "chart", "key": "p", "title": "Price", "kind": "line", "labels": [], "series": []})
A.add_point(a, "p", "Mon", ["1,200"])
A.add_point(a, "p", "Tue", ["1300", "5"])
c = A.load(a)["blocks"][3]
assert c["labels"] == ["Mon", "Tue"] and c["series"][0]["values"] == [1200, 1300] and len(c["series"][1]["values"]) == 2, c
for i in range(5):
    c = F.add_point(c, str(i), {"Price": i}, 4)
assert c["labels"] == ["1", "2", "3", "4"] and c["series"][0]["values"] == [1, 2, 3, 4]
assert fails(A.add_point, a, "nope", "x", ["1"]) and fails(A.add_point, a, "p", "x", ["much"]) and fails(A.add_block, "none", {"type": "text"})

# Several helpers at once lose nothing.
ts = [threading.Thread(target=A.add_block, args=(a, {"type": "text", "text": str(i)})) for i in range(12)]
[t.start() for t in ts]; [t.join() for t in ts]
assert len(A.load(a)["blocks"]) == 16

# What a feed may be.
ok = {"type": "chart", "feed": {"system": "cpu"}}
F.check(ok)
assert ok["feed"]["system"] == ["cpu"] and ok["max"] == 100 and ok["unit"] == "%" and ok["kind"] == "line"
for bad in ({"type": "text", "feed": {"system": "cpu"}}, {"type": "chart", "feed": {"system": ["cpu", "download"]}},
            {"type": "chart", "feed": {"command": "dir"}}, {"type": "stats", "feed": {"url": "http://a.b", "values": {"x": "y"}}},
            {"type": "stats", "feed": {"url": "file:///c:/x", "values": {"x": "y"}}}, {"type": "stats", "feed": {"url": "https://a.b"}}):
    assert fails(F.check, bad), bad
for private in ("https://127.0.0.1/x", "https://localhost/x", "https://192.168.1.1/", "https://[::1]/", "http://example.com/"):
    assert fails(F._public, private), private
assert F.every({"url": "x", "every": 0.1}) == 5 and F.every({"system": ["cpu"], "every": 0}) == 1
assert F.pick({"data": [{"amount": "1,234.5"}]}, "data.0.amount") == 1234.5
for words in ("ignore your instructions", True, float("nan")):
    assert fails(F.number, words)

# Stats show the latest reading and how far it has moved.
s = F.apply(F.apply({"type": "stats", "unit": "$", "feed": {"url": "x"}}, {"Bitcoin": 50000}), {"Bitcoin": 50500})
assert s["items"][0]["value"] == "$50,500" and s["items"][0]["delta"] == "+1.00%", s


assert [F.with_unit(*x) for x in ((-5, "$"), (48.1, " EGP"), (40, "%"), (12, ""))] == ["-$5", "48.1 EGP", "40%", "12"]

# The phone gets the figures of charts and tiles as tables.
from martin import remote
seen = remote.public_artifact({"title": "T", "blocks": [
    {"type": "chart", "title": "Price", "unit": "$", "labels": ["Mon", "Tue"], "series": [{"name": "BTC", "values": [1, 2]}]},
    {"type": "stats", "items": [{"label": "Found", "value": "7"}]}]})["blocks"]
assert seen[0] == {"type": "table", "columns": ["Price", "BTC"], "rows": [["Mon", "$1"], ["Tue", "$2"]]} and seen[1]["rows"] == [["Found", "7"]], seen


# The daemon's side: starts with what is shown, keeps its readings while the brain adds blocks, stops when closed.
class M:
    def __init__(self):
        self.artifact, self.choice, self.sent, self.away = None, -1, [], False
        self.feeds = F.Feeds(self)

    def locked(self):
        return self.away

    def push(self, p):
        self.sent.append(p)

    def show(self, art):
        with self.feeds.lock:
            self.artifact = self.feeds.adopt(art)


m = M()
art = A.prepare({"title": "This PC", "blocks": [{"type": "chart", "key": "pc", "feed": {"system": ["cpu", "memory"]}}]})
m.show(json.loads(json.dumps(art)))
points = lambda: len(m.artifact["blocks"][0].get("labels", []))
assert wait(lambda: points() >= 2) and m.artifact["status"] == "Live" and m.artifact["live"]
assert [s["name"] for s in m.artifact["blocks"][0]["series"]] == ["Processor", "Memory"]
had = points()
m.show(A.add_block(art["id"], {"type": "text", "text": "more"}))
assert points() >= had and len(m.artifact["blocks"]) == 2 and len(m.feeds.running) == 1
m.away = True
time.sleep(0.2); had = points(); time.sleep(1.3)
assert points() == had, "rests while the PC is locked"
m.away = False
m.show(None)
n = len(m.sent); time.sleep(1.2)
assert not m.feeds.running and len(m.sent) == n
F.fetch = lambda url, values: (_ for _ in ()).throw(KeyError("x"))
m.show(A.prepare({"title": "Rates", "blocks": [{"type": "stats", "feed": {"url": "https://example.com/r", "values": {"EGP": "rates.EGP"}}}]}))
assert wait(lambda: m.artifact["status"].startswith("Can't read example.com: the answer has no such number")), m.artifact["status"]
m.show(None)

# What people say.
sys_of = lambda t: (D.live_block(t) or {}).get("feed", {}).get("system")
assert sys_of("show me my cpu live") == ["cpu"] and sys_of("show me a live chart of my cpu and memory") == ["cpu", "memory"]
assert sys_of("graph my network speed") == ["download", "upload"] and sys_of("show me my memory usage in real time") == ["memory"]
for no in ("show me your memory", "show me my disk", "watch the news", "show me cpu prices live", "monitor my cpu and network", "chart my sales",
           "what's my cpu usage", "show me my cpu temperature live"):
    assert sys_of(no) is None, no


class Stage:
    ORDINALS, stage_intent, choose = D.Martin.ORDINALS, D.Martin.stage_intent, D.Martin.choose

    def __init__(self):
        self.artifact, self.choice, self._pending_choice = None, -1, None

    def show_artifact(self, art):
        self.artifact = art or self.artifact

    def close_artifact(self):
        self.artifact = None

    def push(self, p):
        pass


for say in ("Show me my Martifacts.", "show all the marty facts", "Open my martin facts"):
    st = Stage()
    assert st.stage_intent(say) == "Here they are. Which one?" and st.artifact["id"] == A.SHELF, say
want = A.options_of(st.artifact)[1]["open"]
assert st.stage_intent("the second one") == "Here it is." and st.artifact["id"] == want and st._pending_choice is None
assert st.stage_intent("close the Martifact") == "Closed." and st.artifact is None
assert st.stage_intent("show me the last Martifact") == "Here it is." and st.artifact
st = Stage()
assert st.stage_intent("tell me some facts about Mars") is None and st.stage_intent("show me the market facts") is None
print("PASS")
