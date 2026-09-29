#!/usr/bin/env python3
"""MARTIN OS sound theme: every sound synthesised here (numpy), nothing sampled.

Language: soft "glass" tones (sine + a few inharmonic partials that shimmer), a
pentatonic scale on A, a short airy reverb. Rising = good, falling = bad, a single
soft tick for small UI feedback, and a longer "ignition" sweep for login.
Output: freedesktop sound theme (index.theme + stereo/*.oga), all names Plasma uses.
"""
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000
OUT = Path(__file__).resolve().parent.parent / "sounds" / "MartinOS"
rng = np.random.default_rng(7)

# A-major pentatonic, A3..A6
def note(n):
    names = {"A3": 220.0, "C#4": 277.18, "E4": 329.63, "F#4": 369.99, "A4": 440.0, "B4": 493.88,
             "C#5": 554.37, "E5": 659.25, "F#5": 739.99, "A5": 880.0, "B5": 987.77, "C#6": 1108.73,
             "E6": 1318.51, "A6": 1760.0, "D4": 293.66, "G#4": 415.30, "D5": 587.33, "F5": 698.46}
    return names[n]


def t(dur):
    return np.arange(int(SR * dur)) / SR


def env(n, attack=0.004, release=0.25, hold=0.0):
    x = np.arange(n) / SR
    a = np.clip(x / max(attack, 1e-4), 0, 1)
    d = np.exp(-np.clip(x - attack - hold, 0, None) / max(release, 1e-4))
    return a * d


def glass(freq, dur=0.6, attack=0.004, release=0.22, bright=1.0, detune=0.0):
    """One glassy strike: fundamental + inharmonic partials, each decaying faster."""
    x = t(dur)
    s = np.zeros_like(x)
    partials = [(1.0, 1.0, 1.0), (2.0, 0.28 * bright, 0.6), (2.76, 0.16 * bright, 0.45),
                (5.40, 0.07 * bright, 0.28), (8.93, 0.03 * bright, 0.18)]
    for ratio, amp, rel in partials:
        f = freq * ratio * (1 + detune * rng.uniform(-1, 1) * 0.002)
        s += amp * np.sin(2 * np.pi * f * x + rng.uniform(0, 6.28)) * env(len(x), attack, release * rel)
    return s


def tick(dur=0.05, freq=2400.0, level=0.35):
    x = t(dur)
    return level * np.sin(2 * np.pi * freq * x) * env(len(x), 0.0008, 0.012)


def noise_sweep(dur, f0, f1, level=0.12):
    """Airy whoosh: noise through a moving resonant band (done in the frequency domain per block)."""
    n = int(SR * dur)
    out = np.zeros(n)
    block = 2048
    for i in range(0, n, block // 2):
        seg = rng.standard_normal(block)
        spec = np.fft.rfft(seg * np.hanning(block))
        freqs = np.fft.rfftfreq(block, 1 / SR)
        p = i / n
        fc = f0 * (f1 / f0) ** p
        spec *= np.exp(-((np.log(freqs + 1) - np.log(fc)) ** 2) / 0.08)
        y = np.fft.irfft(spec)
        j = min(block, n - i)
        out[i:i + j] += y[:j]
    out /= (np.abs(out).max() + 1e-9)
    return level * out * env(n, dur * 0.55, dur * 0.25)


def reverb(x, length=1.1, mix=0.22, damp=5.0):
    """Cheap, smooth convolution reverb: exponentially decaying filtered noise."""
    n = int(SR * length)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / SR * damp)
    # soften highs in the tail
    k = 12
    ir = np.convolve(ir, np.ones(k) / k, mode="same")
    ir /= np.sqrt((ir ** 2).sum())
    wet = np.fft.irfft(np.fft.rfft(x, len(x) + n) * np.fft.rfft(ir, len(x) + n))[: len(x) + n]
    dry = np.concatenate([x, np.zeros(n)])
    return (1 - mix) * dry + mix * wet * 3.0


def seq(events, total):
    """events: [(start_s, signal)] mixed into a buffer of `total` seconds."""
    out = np.zeros(int(SR * total))
    for start, s in events:
        i = int(SR * start)
        j = min(len(out), i + len(s))
        out[i:j] += s[: j - i]
    return out


def stereo(x, width=0.0006):
    """Tiny inter-channel delay for width; mono-compatible."""
    d = int(SR * width)
    left = x
    right = np.concatenate([np.zeros(d), x[:-d]]) if d else x
    return np.stack([left, right], axis=1)


def finish(x, peak_db=-12.0, rev=True, rev_len=1.1, rev_mix=0.22):
    if rev:
        x = reverb(x, rev_len, rev_mix)
    # trim trailing silence, short fade out
    thresh = 10 ** (-70 / 20) * np.abs(x).max()
    nz = np.nonzero(np.abs(x) > thresh)[0]
    x = x[: (nz[-1] + 1) if len(nz) else len(x)]
    fade = min(len(x), int(SR * 0.03))
    x[-fade:] *= np.linspace(1, 0, fade)
    x = x / (np.abs(x).max() + 1e-9) * 10 ** (peak_db / 20)
    return stereo(x)


def write(name, data):
    OUT.joinpath("stereo").mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        with wave.open(tmp.name, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", tmp.name, "-c:a", "libvorbis", "-q:a", "5",
                        str(OUT / "stereo" / f"{name}.oga")], check=True)


def chord(names, spread=0.06, dur=0.9, **kw):
    return seq([(i * spread, glass(note(n), dur, **kw)) for i, n in enumerate(names)], dur + spread * len(names))


def build():
    S = {}
    # --- session ---
    ign = seq([(0.0, noise_sweep(1.6, 300, 6000, 0.10)),
               (0.95, glass(note("A3"), 2.2, attack=0.02, release=0.9, bright=0.6)),
               (1.05, glass(note("E4"), 2.0, attack=0.01, release=0.8)),
               (1.15, glass(note("A4"), 1.9, attack=0.008, release=0.7)),
               (1.27, glass(note("C#5"), 1.8, attack=0.006, release=0.6)),
               (1.40, glass(note("E5"), 1.7, attack=0.005, release=0.55)),
               (1.55, glass(note("A5"), 1.6, attack=0.004, release=0.5, bright=0.7))], 3.4)
    S["desktop-login"] = finish(ign, -10, rev_len=1.8, rev_mix=0.3)
    S["service-login"] = finish(chord(["E4", "A4", "C#5"], 0.07, 1.0), -14)
    S["desktop-logout"] = finish(seq([(0.0, glass(note("A5"), 1.2, release=0.45)),
                                      (0.14, glass(note("E5"), 1.2, release=0.5)),
                                      (0.30, glass(note("C#5"), 1.3, release=0.55)),
                                      (0.48, glass(note("A4"), 1.6, release=0.8, bright=0.6)),
                                      (0.1, noise_sweep(1.1, 5000, 400, 0.06))], 2.4), -12, rev_len=1.6, rev_mix=0.28)
    S["service-logout"] = finish(chord(["C#5", "A4", "E4"], 0.07, 1.0), -14)

    # --- notifications / messages ---
    S["dialog-information"] = finish(seq([(0, glass(note("E5"), 0.7)), (0.09, glass(note("A5"), 0.8))], 1.0), -13)
    S["message-new-instant"] = finish(seq([(0, glass(note("C#6"), 0.5, bright=0.8)), (0.08, glass(note("E6"), 0.6, bright=0.7))], 0.8), -14)
    S["message-new-email"] = finish(seq([(0, glass(note("A5"), 0.6)), (0.1, glass(note("E5"), 0.6)), (0.2, glass(note("A5"), 0.8))], 1.0), -14)
    S["message-highlight"] = finish(seq([(0, glass(note("F#5"), 0.6)), (0.07, glass(note("B5"), 0.8))], 0.9), -13)
    S["message-attention"] = finish(seq([(0, glass(note("B5"), 0.4)), (0.12, glass(note("B5"), 0.5))], 0.8), -13)
    S["message-contact-in"] = finish(seq([(0, glass(note("C#5"), 0.5)), (0.08, glass(note("F#5"), 0.6))], 0.8), -15)
    S["message-contact-out"] = finish(seq([(0, glass(note("F#5"), 0.5)), (0.08, glass(note("C#5"), 0.6))], 0.8), -15)
    S["message-sent-instant"] = finish(glass(note("A5"), 0.35, release=0.12, bright=0.5), -17, rev_mix=0.12)
    S["dialog-question"] = finish(seq([(0, glass(note("A4"), 0.6)), (0.12, glass(note("B4"), 0.8))], 1.0), -13)

    # --- outcomes ---
    S["outcome-success"] = finish(chord(["A4", "C#5", "E5", "A5"], 0.055, 0.9), -12)
    S["completion-success"] = S["outcome-success"]
    S["complete-media-burn"] = S["outcome-success"]
    S["completion-partial"] = finish(chord(["A4", "C#5", "E5"], 0.07, 0.8), -13)
    S["completion-rotation"] = finish(tick(0.06, 1800, 0.4), -18, rev_mix=0.1)
    S["outcome-failure"] = finish(seq([(0, glass(note("E4"), 0.7, bright=0.5)), (0.12, glass(note("D4"), 0.9, bright=0.4))], 1.2), -12)
    S["completion-fail"] = S["outcome-failure"]
    S["complete-media-error"] = S["outcome-failure"]

    # --- warnings / errors ---
    S["dialog-warning"] = finish(seq([(0, glass(note("G#4"), 0.6, bright=0.6)), (0.14, glass(note("G#4"), 0.7, bright=0.6))], 1.0), -12)
    S["dialog-warning-auth"] = finish(seq([(0, glass(note("A4"), 0.5)), (0.12, glass(note("G#4"), 0.8, bright=0.5))], 1.0), -12)
    S["dialog-error"] = finish(seq([(0, glass(note("F5"), 0.5, bright=0.5)), (0.11, glass(note("A4"), 0.9, bright=0.4))], 1.1), -11)
    S["dialog-error-serious"] = finish(seq([(0, glass(note("F5"), 0.5)), (0.11, glass(note("A4"), 0.6)), (0.22, glass(note("D4"), 1.0, bright=0.4))], 1.3), -10)
    S["dialog-error-critical"] = finish(seq([(i * 0.16, glass(note("D5"), 0.4, bright=0.7)) for i in range(3)] +
                                            [(0.5, glass(note("A3"), 1.2, bright=0.4))], 1.8), -9)
    S["bell"] = finish(glass(note("E5"), 0.6, bright=0.6), -14)
    S["bell-window-system"] = S["bell"]

    # --- hardware / power ---
    S["device-added"] = finish(seq([(0, glass(note("E5"), 0.5)), (0.07, glass(note("A5"), 0.6))], 0.8), -14)
    S["device-removed"] = finish(seq([(0, glass(note("A5"), 0.5)), (0.07, glass(note("E5"), 0.6))], 0.8), -14)
    S["power-plug"] = finish(seq([(0.0, noise_sweep(0.35, 600, 4000, 0.05)), (0.18, glass(note("A5"), 0.7))], 1.0), -14)
    S["power-unplug"] = finish(seq([(0.0, glass(note("E5"), 0.6)), (0.05, noise_sweep(0.35, 4000, 600, 0.05))], 0.9), -15)
    S["battery-low"] = finish(seq([(0, glass(note("C#5"), 0.4)), (0.16, glass(note("A4"), 0.7, bright=0.5))], 1.0), -12)
    S["battery-caution"] = finish(seq([(i * 0.18, glass(note("A4"), 0.4, bright=0.5)) for i in range(3)], 1.2), -11)
    S["battery-full"] = finish(chord(["E5", "A5", "C#6"], 0.06, 0.8), -14)
    S["media-insert-request"] = S["dialog-question"]

    # --- tiny UI feedback ---
    S["audio-volume-change"] = finish(glass(note("A5"), 0.12, attack=0.001, release=0.05, bright=0.3), -16, rev_mix=0.08)
    S["button-pressed"] = finish(tick(0.04, 2600, 0.4), -20, rev=False)
    S["button-pressed-modifier"] = finish(tick(0.04, 1900, 0.4), -20, rev=False)
    S["trash-empty"] = finish(noise_sweep(0.6, 3000, 300, 0.2), -14, rev_mix=0.15)
    S["screen-capture"] = finish(seq([(0, tick(0.03, 3200, 0.5)), (0.06, noise_sweep(0.18, 5000, 1500, 0.15))], 0.3), -15, rev_mix=0.1)
    S["camera-shutter"] = S["screen-capture"]

    # --- time / calls / games ---
    S["alarm-clock-elapsed"] = finish(seq([(i * 0.5 + j * 0.09, glass(note(n), 0.6))
                                           for i in range(3) for j, n in enumerate(["E5", "A5", "C#6"])], 2.0), -9)
    S["phone-incoming-call"] = finish(seq([(i * 0.9 + j * 0.1, glass(note(n), 0.5))
                                           for i in range(2) for j, n in enumerate(["A5", "E5", "A5", "C#6"])], 2.2), -10)
    S["game-over-winner"] = finish(chord(["A4", "C#5", "E5", "A5", "C#6", "E6"], 0.07, 1.2), -10)
    S["game-over-loser"] = finish(chord(["E5", "C#5", "A4", "E4"], 0.12, 1.2, bright=0.5), -11)
    S["theme-demo"] = S["desktop-login"]

    for name, data in S.items():
        write(name, data)
    (OUT / "index.theme").write_text(
        "[Sound Theme]\nName=MARTIN OS\nComment=Glass tones for the agentic OS (synthesised)\n"
        "Inherits=freedesktop\nDirectories=stereo\nExample=theme-demo\n\n[stereo]\nOutputProfile=stereo\n")
    print(f"sounds ok -> {OUT} ({len(S)} events)")


UI = Path(__file__).resolve().parent.parent / "sounds" / "ui"


def write_wav(path, data):
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def build_ui():
    """Interaction sounds for the deck and command center: short WAVs (no decode latency)
    played by QtMultimedia SoundEffect. Deliberately quiet; hover is barely there."""
    U = {}
    U["hover"] = finish(tick(0.018, 4200, 0.3), -34, rev=False)
    U["select"] = finish(tick(0.025, 3300, 0.35), -29, rev=False)
    U["type"] = finish(tick(0.014, 5200, 0.25) + 0.3 * tick(0.014, 2600, 0.25), -37, rev=False)
    U["press"] = finish(seq([(0, tick(0.03, 2200, 0.5)), (0.004, 0.4 * glass(note("A4"), 0.06, attack=0.001, release=0.02, bright=0.2))], 0.08), -24, rev=False)
    U["toggle"] = finish(seq([(0, tick(0.02, 2800, 0.4)), (0.045, tick(0.02, 3700, 0.4))], 0.09), -27, rev=False)
    U["open"] = finish(seq([(0.0, noise_sweep(0.22, 900, 7000, 0.10)),
                            (0.10, glass(note("E6"), 0.35, attack=0.002, release=0.10, bright=0.4)),
                            (0.13, 0.6 * glass(note("A5"), 0.35, attack=0.002, release=0.12, bright=0.3))], 0.5), -21, rev_len=0.5, rev_mix=0.16)
    U["close"] = finish(seq([(0.0, noise_sweep(0.16, 6000, 900, 0.08)),
                             (0.0, 0.5 * glass(note("E5"), 0.22, attack=0.002, release=0.06, bright=0.3))], 0.3), -26, rev_len=0.4, rev_mix=0.12)
    U["launch"] = finish(seq([(0.0, noise_sweep(0.28, 500, 8000, 0.09)),
                              (0.05, glass(note("A5"), 0.5, attack=0.002, release=0.14, bright=0.6)),
                              (0.10, glass(note("E6"), 0.5, attack=0.002, release=0.14, bright=0.5)),
                              (0.15, 0.7 * glass(note("A6"), 0.45, attack=0.002, release=0.12, bright=0.4))], 0.7), -19, rev_len=0.7, rev_mix=0.2)
    U["ask"] = finish(seq([(0.0, glass(note("C#5"), 0.6, release=0.2)), (0.06, glass(note("F#5"), 0.6, release=0.2)),
                           (0.12, glass(note("B5"), 0.7, release=0.25, bright=0.7))], 0.9), -19, rev_len=0.9, rev_mix=0.25)
    U["window-open"] = finish(seq([(0, 0.8 * glass(note("E5"), 0.3, release=0.08, bright=0.4)),
                                   (0.05, 0.8 * glass(note("B5"), 0.3, release=0.08, bright=0.3))], 0.4), -27, rev_len=0.5, rev_mix=0.15)
    U["window-close"] = finish(seq([(0, 0.8 * glass(note("B5"), 0.3, release=0.07, bright=0.3)),
                                    (0.05, 0.8 * glass(note("E5"), 0.3, release=0.08, bright=0.3))], 0.4), -29, rev_len=0.5, rev_mix=0.12)
    U["focus"] = finish(0.7 * glass(note("A5"), 0.12, attack=0.001, release=0.04, bright=0.2), -31, rev=False)
    UI.mkdir(parents=True, exist_ok=True)
    for name, data in U.items():
        write_wav(UI / f"{name}.wav", data)
    print(f"ui sounds ok -> {UI} ({len(U)})")


if __name__ == "__main__":
    import sys
    if "--ui" not in sys.argv:
        build()
    build_ui()
