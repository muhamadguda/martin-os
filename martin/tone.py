"""How something was said, next to how you usually say things: faster and louder, or slower and quieter.

Only running averages are kept (loudness, pitch, words a second), on this PC. What comes of it is one hint to the brain to
keep it short or gentle. He never says "you sound…", and a hint is never remembered. `martin set tone off` ends it.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

FILE = Path.home() / ".local/share/martin/tone.json"
RATE = 16000
ENOUGH = 12                                          # sentences before he knows what is usual for you
_now = {"at": 0.0, "hint": ""}


def measure(pcm: bytes, text: str) -> dict | None:
    """{"loud": dB, "pitch": semitones, "pace": words a second} of the voiced part."""
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    n = len(x) // 640
    words = len(text.split())
    if n < 25 or words < 4:
        return None
    f = x[:n * 640].reshape(n, 640)
    e = np.sqrt((f ** 2).mean(1)) + 1e-6
    f, e = f[e > max(0.004, np.percentile(e, 90) * 0.15)], e[e > max(0.004, np.percentile(e, 90) * 0.15)]
    if len(f) < 12:
        return None
    hz = []
    for w in f[:200]:
        c = np.fft.irfft(np.abs(np.fft.rfft((w - w.mean()) * np.hanning(640), 1280)) ** 2)[:320]
        lo = RATE // 400
        k = lo + int(np.argmax(c[lo:RATE // 65]))
        if c[k] > 0.45 * c[0]:
            hz.append(RATE / k)
    if len(hz) < 6:
        return None
    return {"loud": 20 * math.log10(float(np.median(e))), "pitch": 12 * math.log2(float(np.median(hz)) / 100), "pace": words / (len(f) * 0.04)}


def compare(d: dict, x: dict) -> str:
    """What stands out against the averages in `d`; empty when nothing does."""
    if d.get("n", 0) < ENOUGH:
        return ""
    z = {k: (x[k] - d[k][0]) / max(math.sqrt(d[k][1]), {"loud": 2.0, "pitch": 1.0, "pace": 0.35}[k]) for k in ("loud", "pitch", "pace")}
    up = z["loud"] + z["pace"] + 0.5 * z["pitch"]
    if up > 3.2 and max(z["loud"], z["pace"]) > 1.4:
        return "faster and louder than usual: get to the point, one or two sentences, act first"
    if up < -3.2 and min(z["loud"], z["pace"]) < -1.4:
        return "slower and quieter than usual: keep it calm and short, and offer to take something off their hands if it fits"
    return ""


def learn(d: dict, x: dict) -> dict:
    n = d.get("n", 0) + 1
    a = max(1 / n, 0.04)
    out = {"n": n}
    for k in ("loud", "pitch", "pace"):
        mean, var = d.get(k, [x[k], 0.0])
        diff = x[k] - mean
        out[k] = [mean + a * diff, (1 - a) * (var + a * diff * diff)]
    return out


def hear(pcm: bytes, text: str) -> str:
    x = measure(pcm, text)
    if not x:
        return ""
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    hint = compare(d, x)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(learn(d, x)), encoding="utf-8")
    _now.update(at=time.time(), hint=hint)
    return hint


def context() -> str:
    """One line for the brain, for the sentence just said and no other."""
    hint, fresh = _now["hint"], time.time() - _now["at"] < 20
    _now["hint"] = ""
    return f"(How it was said, against how they usually talk: {hint}. Don't mention it.)\n" if hint and fresh else ""
