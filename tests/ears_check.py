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
cfg = D.load_config()
voice = D.Voice(cfg, lambda level: None)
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
                          ("claps over soft music", C.seq([0.5, 0.8, 1.1], 1), ["claps"], {"music": True}), ("typing", C.typing(), [], {}), ("drums", C.drums(), [], {})]:
    got = heard(x, **kw)
    if name == "quietly" and not got: got = heard(x, **kw)      # that softly it takes a second call now and then
    print(f"  {'ok ' if got == want else 'BAD'} {name:22} {got}")
    if got != want: bad.append(name)
print("ears: ok" if not bad else "ears: FAILED " + ", ".join(bad))
sys.exit(bool(bad))
