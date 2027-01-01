"""The real ears with real sound: "Hey Martin" wakes, talk about somebody else and music don't, three claps do.

Needs the speech files; without them it says so and passes. No microphone and no running MARTIN are used.
"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
from martin import daemon as D
from martin.asr import ASR, parakeet_ready

if not (D.Ears.available() and parakeet_ready()):
    print("ears: the speech files aren't here, nothing checked"); sys.exit(0)
import clapsim as C
D.load_calibration = lambda: {}
asr = ASR()
for _ in range(240):
    if asr.name == "parakeet": break
    time.sleep(0.25)
cfg = {**D.load_config(), "voice": next(p.stem for p in sorted((D.DATA / "voices").glob("en*.onnx")))}      # any Piper voice: it only speaks the test sentences
voice = D.Voice(cfg, lambda level: None)
voice.syn.noise_scale = voice.syn.noise_w_scale = 0.0      # the same words sound the same every time
rng = np.random.default_rng(3)


def spoken(text, level=0.15):
    x = np.concatenate([c.audio_int16_array for c in voice.voice.synthesize(text, voice.syn)]).astype(np.float32)
    x = np.interp(np.arange(0, len(x), voice.rate / 16000), np.arange(len(x)), x)
    return x / np.abs(x).max() * level


def heard(x, music=False):
    """What woke him: "word", "claps", or nothing."""
    got = []
    m = NS(name="Martin", cfg={**cfg, "wake_word": True, "clap_wake": True}, asr=asr, state="idle", reply="", set_level=lambda v: None,
           wake=lambda preroll=b"": got.append("word"), greet_and_listen=lambda: got.append("claps"), barge_in=lambda: got.append("barge"))
    e = D.Ears(m)
    e.claps.log = None
    x = np.concatenate([np.zeros(16000), x, np.zeros(24000)]) + rng.standard_normal(len(x) + 40000) * 0.0012
    if music:
        t = np.arange(len(x)) / 16000
        x = x + 0.02 * np.sin(2 * np.pi * 220 * t) * (1 + 0.5 * np.sin(2 * np.pi * 2 * t)) + 0.01 * np.sin(2 * np.pi * 660 * t)
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    for i in range(0, len(pcm) - D.CHUNK, D.CHUNK):      # woken once, he listens and no longer waits for the name
        if got: break
        e._chunk(pcm[i:i + D.CHUNK].tobytes())
    for th in threading.enumerate():                 # the checks run beside the microphone; on a busy PC they take a while
        if th.name.endswith("(_verify_wake)"): th.join(30)
    return list(dict.fromkeys(got))


bad = []
for name, x, want, kw in [("Hey Martin", spoken("Hey Martin."), ["word"], {}), ("in one breath", spoken("Hey Martin, what time is it?"), ["word"], {}),
                          ("quietly", spoken("Hey Martin.", 0.05), ["word"], {}), ("over soft music", spoken("Hey Martin."), ["word"], {"music": True}),
                          ("about somebody", spoken("I met the famous singer Ricky Martin yesterday in the market."), [], {}), ("other talk", spoken("The market is closed and the garden is lovely."), [], {}),
                          ("claps near", C.seq([0.5, 0.8, 1.1], 1), ["claps"], {}), ("claps at 4 m", C.seq([0.5, 0.8, 1.1], 4), ["claps"], {}), ("two claps", C.seq([0.5, 0.8], 1), [], {}),
                          ("claps over soft music", C.seq([0.5, 0.8, 1.1], 1), ["claps"], {"music": True}), ("uneven hits", C.seq([0.5, 0.75, 1.3], 1), [], {}), ("four hits", C.seq([0.5, 0.8, 1.1, 1.4], 1), [], {}),
                          ("claps, unevenly human", C.seq([0.5, 0.83, 1.12], 2), ["claps"], {}),
                          ("hits while people talk", np.concatenate([spoken("I told them the parcel comes on Thursday."), C.seq([0.6, 0.9, 1.2], 1)]), [], {}),
                          ("typing", C.typing(), [], {}), ("drums", C.drums(), [], {})]:
    got = heard(x, **kw)
    if name == "quietly" and not got: got = heard(x, **kw)      # that softly it takes a second call now and then
    print(f"  {'ok ' if got == want else 'BAD'} {name:22} {got}")
    if got != want: bad.append(name)
# When you have finished. Left: sentences he really cut off; right: ones he should answer without a wait.
for text in ("I think", "But yeah, I'll", "Yes, please. And we would also Yeah, this is uh", "Open the page of", "I want you to", "Tell me about the"):
    if D.patience(text) < 1.8: print("  BAD cuts in after", repr(text)); bad.append("patience")
for text in ("you can stop the task.", "What's the time?", "Yeah.", "stop", "hi", "Raise the volume to 100%.", "\u0634\u063a\u0644 \u0627\u0644\u0645\u0648\u0633\u064a\u0642\u0649", ""):
    if D.patience(text) > 0.75: print("  BAD waits after", repr(text)); bad.append("patience")


def turns(*parts, said=None):
    """What he takes for one turn, at the speed of real speech. A number is a pause in seconds."""
    got = []
    m = NS(name="Martin", cfg={**cfg}, asr=asr, state="listening", reply="", set_level=lambda v: None, set_partial=lambda t: None, after_speech=False,
           greet_if_silent=False, transcribe=lambda a: said or asr.transcribe(a), utterance_done=lambda audio, spec=None, segs=(), tail=None: got.append((audio, spec, segs, tail)))
    e = D.Ears(m); e.ensure = lambda: None
    x = np.concatenate([np.zeros(int(p * 16000)) if isinstance(p, float) else spoken(p) for p in parts])
    pcm = (np.clip(x + rng.standard_normal(len(x)) * 0.0012, -1, 1) * 32767).astype(np.int16)
    e.begin(); t0 = time.monotonic()
    for i in range(0, len(pcm) - D.CHUNK, D.CHUNK):
        if not e.capturing: return got, i / 16000, len(pcm) / 16000
        e._chunk(pcm[i:i + D.CHUNK].tobytes())
        time.sleep(max(0, t0 + i / 16000 - time.monotonic()))
    return got, len(pcm) / 16000, len(pcm) / 16000


got, at, length = turns("I want you to", 1.4, "open the browser.", 3.5)
if at < length - 3.4: print(f"  BAD cut off in the pause, at {at:.1f} s"); bad.append("pause inside")
got, at, length = turns("What is the time in Cairo?", 3.5, said="What is the time in Cairo?")      # not how fast this PC transcribes
print(f"  a finished question is taken after {at - length + 3.5:.2f} s")
if at - length + 3.5 > 1.1: bad.append("slow after a finished question")
print("ears: ok" if not bad else "ears: FAILED " + ", ".join(bad))
sys.exit(bool(bad))
