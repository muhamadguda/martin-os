"""Interaction sounds per theme, synthesised (numpy), nothing sampled. Run with the MARTIN
venv (needs numpy): ~/.local/share/martin/venv/bin/python -m forge sounds [theme]

  glass   Halo      airy glass strikes, high and bright, a long soft tail
  click   Monolith  dry mechanical clicks and a two-tone beep: no reverb, no melody
  wood    Solace    a soft marimba in a warm low register, short room
  relay   Vanguard  relay clicks, band-limited CRT beeps, a teletype burst
Same 12 names as the deck (sfx/*.wav, played by Sfx.qml).
"""
import importlib.util
from pathlib import Path

import numpy as np

from .util import out_dir

_spec = importlib.util.spec_from_file_location("ms", Path(__file__).resolve().parent.parent / "tools" / "make_sounds.py")
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)
SR, t, env, glass, tick, noise_sweep, seq, finish, note = (ms.SR, ms.t, ms.env, ms.glass, ms.tick, ms.noise_sweep,
                                                           ms.seq, ms.finish, ms.note)
rng = np.random.default_rng(11)


def marimba(freq, dur=0.5, level=1.0, bright=1.0):
    x = t(dur)
    s = (np.sin(2 * np.pi * freq * x) * env(len(x), 0.002, 0.18)
         + 0.35 * bright * np.sin(2 * np.pi * freq * 3.93 * x) * env(len(x), 0.001, 0.03)
         + 0.12 * bright * np.sin(2 * np.pi * freq * 9.2 * x) * env(len(x), 0.0005, 0.01))
    return level * s


def click(dur=0.02, tone=1800, level=0.6, body=0.4):
    """A mechanical click: a short noise burst through a resonance plus a tiny thunk."""
    x = t(dur)
    n = rng.standard_normal(len(x)) * env(len(x), 0.0002, 0.0025)
    res = np.sin(2 * np.pi * tone * x) * env(len(x), 0.0002, 0.004)
    thunk = np.sin(2 * np.pi * 140 * x) * env(len(x), 0.0005, 0.008)
    return level * (0.6 * n + 0.6 * res + body * thunk)


def beep(freq, dur=0.07, level=0.4, square=0.0, lp=1.0):
    x = t(dur)
    s = np.sin(2 * np.pi * freq * x)
    if square:
        s = (1 - square) * s + square * np.sign(s) * 0.6
    if lp < 1.0:     # one-pole low-pass: a band-limited CRT speaker
        out = np.zeros_like(s)
        a = lp
        for i in range(1, len(s)):
            out[i] = out[i - 1] + a * (s[i] - out[i - 1])
        s = out
    return level * s * env(len(x), 0.002, dur * 0.5, hold=dur * 0.4)


def ui_set(kind):
    U = {}
    if kind == "glass":     # Halo: the deck's glass, a fourth higher and airier
        up = lambda n: note(n) * 4 / 3
        U["hover"] = finish(tick(0.016, 5200, 0.25), -36, rev=False)
        U["select"] = finish(tick(0.022, 4300, 0.3), -31, rev=False)
        U["type"] = finish(tick(0.012, 6000, 0.22), -39, rev=False)
        U["press"] = finish(0.6 * glass(up("A5"), 0.12, attack=0.001, release=0.03, bright=0.3), -26, rev_len=0.4, rev_mix=0.15)
        U["toggle"] = finish(seq([(0, 0.6 * glass(up("E5"), 0.1, release=0.03)), (0.05, 0.6 * glass(up("A5"), 0.1, release=0.03))], 0.2), -28, rev_len=0.4, rev_mix=0.15)
        U["open"] = finish(seq([(0, noise_sweep(0.24, 1200, 9000, 0.08)), (0.09, glass(up("E6"), 0.4, release=0.12, bright=0.5)),
                                (0.13, 0.6 * glass(up("B5"), 0.4, release=0.14, bright=0.4))], 0.6), -22, rev_len=0.9, rev_mix=0.28)
        U["close"] = finish(seq([(0, noise_sweep(0.16, 7000, 1200, 0.06)), (0, 0.5 * glass(up("E5"), 0.22, release=0.06))], 0.3), -27, rev_len=0.6, rev_mix=0.2)
        U["launch"] = finish(seq([(0.0, noise_sweep(0.3, 600, 9000, 0.08)), (0.05, glass(up("A5"), 0.5, release=0.14, bright=0.6)),
                                  (0.10, glass(up("E6"), 0.5, release=0.14, bright=0.5)), (0.15, 0.7 * glass(up("A6"), 0.45, release=0.12))], 0.75), -20, rev_len=1.0, rev_mix=0.28)
        U["ask"] = finish(seq([(0, glass(up("C#5"), 0.6, release=0.2)), (0.06, glass(up("F#5"), 0.6, release=0.2)),
                               (0.12, glass(up("B5"), 0.7, release=0.25, bright=0.7))], 0.9), -20, rev_len=1.1, rev_mix=0.3)
        U["window-open"] = finish(seq([(0, 0.8 * glass(up("E5"), 0.3, release=0.08)), (0.05, 0.8 * glass(up("B5"), 0.3, release=0.08))], 0.4), -28, rev_len=0.6, rev_mix=0.2)
        U["window-close"] = finish(seq([(0, 0.8 * glass(up("B5"), 0.3, release=0.07)), (0.05, 0.8 * glass(up("E5"), 0.3, release=0.08))], 0.4), -30, rev_len=0.6, rev_mix=0.18)
        U["focus"] = finish(0.7 * glass(up("A5"), 0.12, attack=0.001, release=0.04, bright=0.2), -32, rev=False)
    elif kind == "click":   # Monolith: dry, mechanical, exact
        U["hover"] = finish(click(0.012, 3200, 0.3, 0.0), -38, rev=False)
        U["select"] = finish(click(0.015, 2600, 0.5, 0.1), -32, rev=False)
        U["type"] = finish(click(0.010, 4200, 0.35, 0.0), -38, rev=False)
        U["press"] = finish(click(0.03, 1500, 0.8, 0.8), -24, rev=False)
        U["toggle"] = finish(seq([(0, click(0.02, 1900, 0.7, 0.4)), (0.06, click(0.02, 1400, 0.7, 0.6))], 0.1), -26, rev=False)
        U["open"] = finish(seq([(0, click(0.02, 1800, 0.6, 0.5)), (0.03, beep(1320, 0.05, 0.3))], 0.1), -26, rev=False)
        U["close"] = finish(seq([(0, beep(990, 0.045, 0.3)), (0.05, click(0.02, 1300, 0.6, 0.6))], 0.1), -28, rev=False)
        U["launch"] = finish(seq([(0, click(0.02, 1800, 0.7, 0.6)), (0.04, beep(1320, 0.05, 0.32)), (0.10, beep(1760, 0.06, 0.32))], 0.2), -23, rev=False)
        U["ask"] = finish(seq([(0, beep(880, 0.06, 0.35)), (0.08, beep(1320, 0.09, 0.35))], 0.2), -22, rev=False)
        U["window-open"] = finish(seq([(0, click(0.015, 2200, 0.5, 0.3)), (0.03, beep(1500, 0.03, 0.2))], 0.08), -30, rev=False)
        U["window-close"] = finish(seq([(0, beep(1100, 0.03, 0.2)), (0.035, click(0.015, 1600, 0.5, 0.3))], 0.08), -31, rev=False)
        U["focus"] = finish(click(0.015, 2400, 0.5, 0.2), -32, rev=False)
    elif kind == "wood":    # Solace: soft marimba, warm and low
        U["hover"] = finish(0.5 * marimba(note("E5"), 0.05, bright=0.2), -40, rev=False)
        U["select"] = finish(0.7 * marimba(note("A4"), 0.08, bright=0.3), -33, rev=False)
        U["type"] = finish(0.4 * marimba(note("C#5"), 0.04, bright=0.1), -42, rev=False)
        U["press"] = finish(marimba(note("E4"), 0.2, bright=0.5), -26, rev_len=0.35, rev_mix=0.12)
        U["toggle"] = finish(seq([(0, marimba(note("C#4"), 0.15)), (0.07, marimba(note("E4"), 0.15))], 0.3), -28, rev_len=0.35, rev_mix=0.12)
        U["open"] = finish(seq([(0, marimba(note("A3"), 0.4)), (0.06, marimba(note("E4"), 0.4)), (0.12, 0.8 * marimba(note("A4"), 0.4))], 0.6), -24, rev_len=0.5, rev_mix=0.16)
        U["close"] = finish(seq([(0, marimba(note("A4"), 0.3)), (0.07, 0.8 * marimba(note("E4"), 0.3))], 0.45), -28, rev_len=0.5, rev_mix=0.14)
        U["launch"] = finish(seq([(0, marimba(note("E4"), 0.4)), (0.07, marimba(note("A4"), 0.4)), (0.14, marimba(note("C#5"), 0.45)),
                                  (0.21, 0.8 * marimba(note("E5"), 0.5))], 0.8), -22, rev_len=0.6, rev_mix=0.18)
        U["ask"] = finish(seq([(0, marimba(note("F#4"), 0.5)), (0.09, marimba(note("B4"), 0.5)), (0.18, marimba(note("E5"), 0.6))], 0.9), -22, rev_len=0.7, rev_mix=0.2)
        U["window-open"] = finish(seq([(0, 0.7 * marimba(note("C#5"), 0.25)), (0.06, 0.7 * marimba(note("E5"), 0.25))], 0.35), -30, rev_len=0.4, rev_mix=0.12)
        U["window-close"] = finish(seq([(0, 0.7 * marimba(note("E5"), 0.25)), (0.06, 0.7 * marimba(note("C#5"), 0.25))], 0.35), -32, rev_len=0.4, rev_mix=0.12)
        U["focus"] = finish(0.6 * marimba(note("A4"), 0.12, bright=0.2), -34, rev=False)
    else:                   # relay: Vanguard
        crt = lambda f, d=0.07, lv=0.4: beep(f, d, lv, square=0.5, lp=0.25)
        U["hover"] = finish(click(0.01, 2600, 0.35, 0.05), -38, rev=False)
        U["select"] = finish(crt(1600, 0.025, 0.3), -33, rev=False)
        U["type"] = finish(click(0.012, 3400, 0.4, 0.1), -36, rev=False)
        U["press"] = finish(seq([(0, click(0.03, 900, 0.9, 1.0)), (0.012, click(0.02, 1400, 0.4, 0.2))], 0.06), -24, rev_len=0.25, rev_mix=0.08)
        U["toggle"] = finish(seq([(0, click(0.025, 1000, 0.8, 0.9)), (0.05, crt(1200, 0.03, 0.3))], 0.1), -26, rev=False)
        U["open"] = finish(seq([(0, click(0.03, 900, 0.8, 0.9)), (0.04, crt(880, 0.05)), (0.10, crt(1320, 0.07))], 0.22), -24, rev_len=0.3, rev_mix=0.1)
        U["close"] = finish(seq([(0, crt(1320, 0.04)), (0.05, crt(880, 0.05)), (0.11, click(0.03, 900, 0.8, 0.9))], 0.2), -27, rev_len=0.3, rev_mix=0.1)
        tele = seq([(i * 0.028, click(0.012, 2200 + (i % 3) * 500, 0.5, 0.1)) for i in range(7)], 0.25)
        U["launch"] = finish(seq([(0, click(0.03, 900, 0.9, 1.0)), (0.03, tele), (0.12, crt(1760, 0.08))], 0.3), -23, rev_len=0.3, rev_mix=0.08)
        U["ask"] = finish(seq([(0, crt(660, 0.07)), (0.09, crt(990, 0.07)), (0.18, crt(1320, 0.10))], 0.35), -22, rev_len=0.3, rev_mix=0.1)
        U["window-open"] = finish(seq([(0, click(0.02, 1100, 0.6, 0.6)), (0.03, crt(1100, 0.03, 0.25))], 0.08), -30, rev=False)
        U["window-close"] = finish(seq([(0, crt(900, 0.03, 0.25)), (0.035, click(0.02, 1100, 0.6, 0.6))], 0.08), -31, rev=False)
        U["focus"] = finish(crt(1400, 0.02, 0.25), -33, rev=False)
    return U


def build(theme):
    d = out_dir(theme, "sounds", "ui")
    for name, data in ui_set(theme["sound"]).items():
        ms.write_wav(d / f"{name}.wav", data)
    return d
