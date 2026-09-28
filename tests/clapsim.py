"""Clap detector test bench: claps at several distances vs things that must NOT wake MARTIN.

  python tests/clapsim.py '<ClapDetector params as JSON>'   (defaults if omitted)

Distant claps are quieter and "wetter": the direct sound falls with distance while the
room's echo stays, so they decay more slowly. False-trigger cases: keyboard typing,
music with a steady drum beat, and speech (including "Tap. Tap. Tap.").
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin.claps import ClapDetector  # noqa: E402

SR = 16000
GAIN = 3.1                              # MARTIN's current digital input gain
rng = np.random.default_rng(11)


def room_noise(sec, lvl=0.0012):
    return rng.standard_normal(int(sec * SR)) * lvl


def clap(dist):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    direct = rng.standard_normal(n) * np.exp(-t / 0.006) * (0.35 / dist)
    reverb = rng.standard_normal(n) * np.exp(-t / 0.12) * 0.035 * np.clip(1.2 - 0.05 * dist, 0.5, 1)
    y = direct + reverb
    ramp = int(0.002 * SR)
    y[:ramp] *= np.linspace(0, 1, ramp)
    return y


def seq(times, dist, total=4.5):
    x = room_noise(total)
    for t0 in times:
        c = clap(dist)
        i = int(t0 * SR)
        x[i:i + len(c)] += c[:len(x) - i]
    return x


def typing(total=5):
    x = room_noise(total)
    t = 0.3
    while t < total - 0.2:
        n = int(0.03 * SR)
        k = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / 0.004) * 0.05
        i = int(t * SR)
        x[i:i + n] += k
        t += rng.uniform(0.09, 0.35)
    return x


def drums(total=6, bpm=120):
    x = room_noise(total)
    tt = np.arange(len(x)) / SR
    x += 0.03 * np.sin(2 * np.pi * 110 * tt) * (1 + 0.5 * np.sin(2 * np.pi * 0.5 * tt)) + rng.standard_normal(len(x)) * 0.01
    for t0 in np.arange(0.2, total - 0.3, 60 / bpm):
        n = int(0.25 * SR)
        d = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / 0.03) * 0.25
        i = int(t0 * SR)
        x[i:i + n] += d
    return x


def speech():
    from martin.daemon import Voice, load_config
    v = Voice(load_config(), lambda l: None)
    pcm = np.concatenate([c.audio_int16_array for c in v.voice.synthesize(
        "Tap. Tap. Tap. Check, check, check. Hey Martin, what's the weather like today? Hello there.", v.syn)])
    return np.interp(np.linspace(0, len(pcm), int(len(pcm) * SR / v.rate), endpoint=False), np.arange(len(pcm)), pcm) / 32768 * 0.3


def run(x, params):
    d = ClapDetector(**params)
    fired = 0
    pcm = (np.clip(x * GAIN, -1, 1) * 32767).astype(np.int16)
    for i in range(0, len(pcm), 512):
        fired += d.feed(pcm[i:i + 512])
    return fired


CASES = [("claps 1 m", lambda: seq([0.5, 0.8, 1.1], 1), 1), ("claps 3 m", lambda: seq([0.5, 0.8, 1.1], 3), 1),
         ("claps 5 m", lambda: seq([0.5, 0.8, 1.1], 5), 1), ("2 sets @ 4 m", lambda: seq([0.4, 0.7, 1.0, 2.8, 3.1, 3.4], 4), 2),
         ("typing", typing, 0), ("music + drums", drums, 0), ("speech", speech, 0)]


def main():
    params = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    ok = True
    for name, make, want in CASES:
        got = run(make(), params)
        ok &= got == want
        print(f"  {'ok ' if got == want else 'BAD'} {name:16} fired {got} (want {want})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
