#!/usr/bin/env python3
"""Dictation, captions, cutting in, Arabic, voices, tone and the phone's hand-over. No microphone, no window, no brain."""
import asyncio, json, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import asr, captions as C, daemon as D, dictate as W, guardrails, oneshot, phone as P, remote, tone as T, voiceid as V  # noqa: E402
tmp = Path(tempfile.mkdtemp(prefix="voice-check-"))
from martin import artifacts as _art; _art.ROOT = tmp / "artifacts"      # not among the user's own
V.FILE, T.FILE, W.FILE, P.FILE, P.CONF, guardrails.DIR = tmp / "v.json", tmp / "t.json", tmp / "w.json", tmp / "h.json", tmp, tmp / "cfg"

# --- cutting in: his own words coming back are not you
reply = "The meeting with Lena is at three, and the train to Cairo leaves at five."
for said, yes in {"the meeting with Lena is at three": False, "at tree and the train": False, "stop": True, "wait martin": True, "what about the hotel booking": True, "hm": False, "": False, "the train to Cairo leaves at stop": False}.items():
    assert D.cuts_in(said, reply) is yes, said
assert D.plausible("نعم") and D.YES.match("نعم") and not D.YES.match("لا") and D.sentences("كيف حالك؟ أنا بخير.") == ["كيف حالك؟", "أنا بخير."]

# --- dictation: as written, not as spoken
fix = {"gooda": "Gouda"}
for said, before, chat, want in [("um hello there comma how are you question mark", "", False, "Hello there, how are you?"), ("And then we left.", "We ate", False, " and then we left."), ("I agree.", "Yes, and", False, " I agree."),
                                 ("Thanks, see you.", "", True, "Thanks, see you"), ("dear gooda comma new paragraph the plan is ready full stop", "", False, "Dear Gouda,\n\nThe plan is ready."), ("Um.", "", False, "")]:
    assert W.tidy(said, before, chat, fix) == want, (W.tidy(said, before, chat, fix), want)
wrote, keys = [], []
class Ears:
    deaf = capturing = followup_window = False; followup_secs = 8
    def begin(self, *a, **k): self.on = True
    def abort(self): self.on = False
m = NS(state="idle", ears=Ears(), focus=None, voice=NS(stop=lambda: None), locked=lambda: False, notice=lambda *a, **k: wrote.append(a), who=lambda: "Gouda", name="MARTIN", greet_if_silent=False)
m.set_state = lambda s, **k: setattr(m, "state", s)
front = {"id": 7}
def write(t):
    if W._front() != W._on["at"]: return False
    wrote.append(t); return True
with patch.object(W, "_front", lambda: front["id"]), patch.object(W, "_write", write), patch.object(W, "_keys", lambda *k: keys.append(k)), patch("martin.host.copy_text", lambda t: wrote.append(("copied", t))):
    W.toggle(m); assert W.on() and m.ears.on and m.state == "listening"
    W.heard(m, b"x", "Hello there."); W.heard(m, b"x", "This is wrong."); W.heard(m, b"x", "scratch that"); W.heard(m, b"x", "How are you?")
    assert wrote == ["Hello there.", " This is wrong.", " How are you?"] and keys == [(0x11, 0x5A)], (wrote, keys)
    W.heard(m, None, ""); assert not W.on() and m.state == "idle"
    W.start(m); front["id"] = 8; W.heard(m, b"x", "Secret."); assert not W.on() and ("copied", "Secret.") in wrote       # another window: nothing typed there
    m.focus = NS(window={"id": 8, "exe": "alacritty.exe".removesuffix(".exe"), "app": "Alacritty"})
    try: W.start(m); raise SystemExit("typed into a terminal")
    except ValueError: pass
    m.focus = None; front["id"] = 9; W.start(m, polish=True); W.heard(m, b"x", "Um, the the plan is good."); n = len(wrote)
    with patch.object(oneshot, "ask", lambda *a, **k: "The plan is good."): W.heard(m, b"x", "stop dictation"); time.sleep(.3)
    assert wrote[n:] == ["The plan is good."] and not W.on()

# --- captions: cut at pauses, brought to 16 kHz
t = np.arange(48000 * 2) / 48000; x = np.sin(2 * np.pi * 440 * t).astype(np.float32)
d = C.down(x, 3.0, 32000); assert len(d) == 32000 and abs(np.argmax(np.abs(np.fft.rfft(d))) / 2 - 440) < 2
d = C.down(x[:44100], 44100 / 16000, 16000); assert len(d) == 16000 and np.abs(d).max() > .8
loud = lambda f: 1.0 if np.abs(f).max() > 1000 else 0.0
cut = C.Cutter(loud); talk, quiet = np.full(16000, .3, np.float32), np.zeros(16000, np.float32)
got = [len(p) / 16000 for x in (quiet, talk, talk, quiet, talk, quiet) for p in cut.feed(x)]; assert len(got) == 2 and 2 < got[0] < 3 and 1 < got[1] < 2, got
got = [p for _ in range(20) for p in C.Cutter.feed(cut, talk)]; assert len(got) == 2 and all(len(p) <= 9.2 * 16000 for p in got)
shown = []
m2 = NS(state="idle", artifact=None, asr=NS(name="parakeet"), transcribe=lambda b: "Good morning", show_artifact=lambda a: shown.append(json.dumps(a)), notice=lambda *a, **k: None, close_artifact=lambda: shown.append("closed"))
def plays(stop):
    for b in (talk, quiet): yield b
    stop.wait(3)
with patch.object(C, "loopback", plays), patch("martin.vad.VAD", lambda: loud), patch.object(oneshot, "ask", lambda *a, **k: "Guten Morgen"), patch("martin.artifacts._save", lambda a: None):
    assert C.intent(m2, "show captions in German") == "Captions are on."; time.sleep(1.5); assert "Good morning" in shown[-1] and "Guten Morgen" in shown[-1], shown[-1:]
    m2.artifact = {"id": C._on["d"]["art"]["id"]}; C.end(m2); assert shown[-1] == "closed" and not C._on
assert C.intent(m2, "what do captions cost") is None

# --- Arabic goes to its own model, English doesn't
a = asr.Arabic(); a.big = NS(transcribe=lambda x, **k: ([NS(text=" ازيك "), NS(text="يا جودة")], None)); a.tiny = NS(detect_language=lambda x: ("ar", .9, []))
assert a.hear(np.zeros(16000)) == "ازيك يا جودة"; a.tiny = NS(detect_language=lambda x: ("en", .9, [])); assert a.hear(np.zeros(16000)) is None

# --- a voice in a program of its own: it streams, orders the next sentence early, stops at once, and Piper stands in
from martin import pocket, voices  # noqa: E402
fake = tmp / "engine.py"
fake.write_text('''import json, os, queue, struct, sys, threading, time
out, todo, upto = os.fdopen(os.dup(1), "wb"), queue.Queue(), [0]
if os.name == "nt":
    import msvcrt; msvcrt.setmode(out.fileno(), os.O_BINARY)
log = open(sys.argv[1], "a")
def send(n, b=b""): out.write(struct.pack("<II", n, len(b)) + b); out.flush()
def listen():
    for l in sys.stdin.buffer:
        x = json.loads(l); log.write(l.decode()); log.flush()
        if "stop" in x: upto[0] = x["stop"]
        else: todo.put(x)
    os._exit(0)
threading.Thread(target=listen, daemon=True).start()
send(0, b'{"rate": 24000}')
while True:
    x = todo.get()
    if x["say"] == "Die.": os._exit(1)
    for _ in range(max(3, len(x["say"]))):
        if x["id"] <= upto[0]: break
        time.sleep(.004); send(x["id"], b"\\x10\\x10" * 1920)
    send(x["id"])
''', encoding="utf-8")
class Card:
    def __init__(s): s.stdin, s.n = s, 0
    def write(s, b): s.n += len(b)
    def close(s): pass
    wait = close
    def poll(s): return 0
class Piper:
    def __init__(self, cfg, on_level, voice_id=None):
        self.id, self.on_level, self.say_as, self.stop_flag, self.proc = voice_id, on_level, {"Sam": "Sahm"}, threading.Event(), None
    def sound(self, s): return np.ones(777, np.int16)
lively = []
engine = lambda v, l: lively.append(l) or real_speaker(v, l, [sys.executable, str(fake), str(tmp / "asked")])
real_speaker, piper = pocket.Speaker, {k: getattr(Piper, k) for k in ("__init__", "sound")}
(tmp / "voices").mkdir(); (tmp / "voices/en_US-joe-medium.onnx").touch()
asked = lambda: [json.loads(l) for l in (tmp / "asked").read_text().splitlines()]
with patch.object(pocket, "Speaker", engine), patch.multiple(D.Voice, **piper), patch.object(D, "DATA", tmp), patch.object(D.audio, "play_stream", lambda *a: Card()), patch.object(D, "speaker", lambda: None):
    pv = D.make_voice({"voice_lively": 0.7}, lambda l: None, "pocket-marius"); assert lively == [0.7] and pv.live.up.wait(20) and pv.rate == 24000
    assert len(pv.sound("Hi Sam.")) == 8 * 1920 and asked()[-1]["say"] == "Hi Sahm." and len(pv.sound("صباح الخير")) == 777
    import queue as Q
    q, at, off = Q.Queue(), [], 0
    for s in ("One.", "Two, a bit longer.", "Three."): q.put((s, off)); off += len(s) + 1
    q.put(None); assert pv.say_stream(q, at.append) and at == sorted(at) and at[-1] == off - 1, at
    assert [x["say"] for x in asked()[-3:]] == ["One.", "Two, a bit longer.", "Three."]
    at.clear(); assert pv.say("One. And two.", at.append) and at == sorted(at) and at[-1] == 13
    q = Q.Queue(); [q.put((s, 0)) for s in ("A long sentence that goes on and on and on.", "Never said, because it was stopped before.")]
    threading.Timer(.4, pv.stop).start(); t0 = time.time(); assert pv.say_stream(q) is False and time.time() - t0 < 1
    t0 = time.time(); next(pv.pieces("Now.")); assert time.time() - t0 < .3, "waits behind the old answer"
    pv.stop(); pv.stop_flag.clear()
    assert len(next(pv.pieces("Die."))[0]) == 777 and len(pv.sound("Still here.")) == 777         # it ended: Piper goes on
    pv.close(); assert pv.live._p.poll() is not None
assert voices.resolve("marius") == "pocket-marius" and voices.resolve("alan") == "en_GB-alan-medium" and voices.resolve("alba") == "pocket-alba"

# --- voices: likeness decides; a stranger gets no brain with your things in it, and no yes
f = V.fbank(np.random.default_rng(1).normal(0, .1, 16000)); assert f.shape == (98, 80) and abs(f.mean()) < 1e-3
tone_ = V.fbank(np.sin(2 * np.pi * 1000 * np.arange(16000) / 16000) + 1e-4 * np.random.default_rng(1).normal(size=16000)); b = V._bank(); assert b.shape == (80, 256) and (b.sum(1) > 0).all()
e = np.eye(8); people = [{"name": "Gouda", "level": "owner", "print": list(e[0])}, {"name": "Lena", "level": "guest", "print": list(e[1])}]
assert V.judge(e[0], people)[0] == "owner" and V.judge(e[1], people) == ("known", people[1]) and V.judge(e[2], people)[0] == "other" and V.judge(None, people)[0] == "unsure" and V.judge(.4 * e[0] + .9 * e[3], people)[0] == "unsure"
said = []
m3 = NS(ears=Ears(), who=lambda: "Gouda", name="MARTIN", state="idle", speak=said.append, followup=lambda s: None); m3.set_state = lambda s, **k: setattr(m3, "state", s)
with patch.object(V, "ready", lambda: True), patch.object(V, "print_of", lambda pcm: pcm), patch.object(V, "_ask", lambda m, l: said.append(l)):
    V.learn(m3, "")
    for v in (e[0], e[5], e[0], e[0]): V.step(m3, v, "I had breakfast")
    assert [p["name"] for p in V.load()] == ["Gouda"] and V.load()[0]["level"] == "owner" and any("someone else" in s for s in said) and not V.learning()
    V.learn(m3, "Lena"); V.step(m3, e[1], "no thank you"); assert len(V.load()) == 1 and said[-1] == "Then I won't."
    V.learn(m3, "Lena"); V.step(m3, e[1], "yes of course"); [V.step(m3, e[1], "x") for _ in range(3)]; assert V.load()[1]["level"] == "guest"
    assert "family" in V.set_level("lena", "family") and "Forgot" in V.forget("Lena").replace("I've forgotten", "Forgot") and len(V.load()) == 1
asked = []
with patch.object(oneshot, "ask", lambda m, p, **k: (asked.append((p, k)), "Hello!")[1]): assert V.answer(m3, "read me his mail", None) == "Hello!" and not asked[0][1].get("tools")
# the whole way in: a stranger's yes is a no
import inspect; src = inspect.getsource(D.Martin._handle_audio)
assert src.index("voiceid.who(audio)") < src.index("self._answer_confirm(text)") and 'in ("other", "known"):\n            text = ""' in src

# --- tone: only against your own usual
def talk_(hz, amp, sec): t = np.arange(int(16000 * sec)) / 16000; return (sum(np.sin(2 * np.pi * hz * k * t) / k for k in (1, 2, 3)) * amp * 32767 / 2).astype(np.int16).tobytes()
usual, ten = talk_(120, .1, 4), "one two three four five six seven eight nine ten"
x = T.measure(usual, ten); assert abs(x["pitch"] - 12 * np.log2(1.2)) < .5 and 2.2 < x["pace"] < 2.8, x
for _ in range(14): assert T.hear(usual, ten) == ""
assert "faster" in T.hear(talk_(150, .4, 2), ten) and "hurry" not in T.context() and T.context() == "" and "slower" in T.hear(talk_(110, .02, 9), ten)
assert set(json.loads(T.FILE.read_text())) == {"n", "loud", "pitch", "pace"}

# --- the phone: it can hand over, and nothing more
assert remote.command({"cmd": "handoff", "action": "give", "text": "x", "name": "limits"}) == {"cmd": "ability", "name": "phone", "action": "give", "text": "x"}
for bad in ({"cmd": "handoff", "action": "send"}, {"cmd": "ability", "name": "phone", "action": "give"}, {"cmd": "handoff", "action": "pair"}, {"cmd": "handoff", "action": "give", "text": "x" * 5000}):
    try: remote.command(bad); raise SystemExit(f"let through: {bad}")
    except ValueError: pass
opened = []
m4 = NS(push=lambda x: None, jobs=NS(jobs={}), heartbeat=NS(alert=lambda *a, **k: None))
with patch.object(P, "running", lambda: False), patch.object(P, "devices", dict), patch("martin.host.open_target", opened.append), patch("martin.host.copy_text", opened.append):
    P.send(m4, "https://example.com/a"); i = P.call(m4, {"action": "list"})["items"]; assert i[0]["link"] and P.call(m4, {"action": "taken", "text": i[0]["id"]})["items"] == []
    P.call(m4, {"action": "give", "text": "buy tea"}); P.call(m4, {"action": "give", "text": "https://example.com/b"})
    assert P.intent(m4, "open what my phone sent") and opened == ["https://example.com/b"] and P.open_it(m4) and opened[-1] == "buy tea" and "nothing" in P.open_it(m4)
    assert P.page(m4)["rows"]
print("voice: ok")
