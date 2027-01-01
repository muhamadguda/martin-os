"""martin calibrate - tune MARTIN's ears to *your* room, mic, voice and claps.

Three short recordings (quiet room, "Hey Martin" x3, claps), then:
  * an input gain so your voice reaches a healthy level without raising the
    hardware mic slider (which on this laptop mostly adds hiss)
  * wake-word checking strict/lenient, depending on how well it catches you
  * clap thresholds from your actual claps, re-tested against your speech
Saved to ~/.config/martin/calibration.json; MARTIN restarts to apply it.
"""

import asyncio
import collections
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

RATE = 16000
CAL = Path.home() / ".config/martin/calibration.json"
DATA = Path.home() / ".local/share/martin"

B, DIM, CY, GR, YE, RE, RS = "\033[1m", "\033[2m", "\033[36m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"


def say(msg=""):
    print(msg, flush=True)


REC_DIR = DATA / "calibration"


def save_wav(name, x):
    import wave
    REC_DIR.mkdir(parents=True, exist_ok=True)
    with wave.open(str(REC_DIR / f"{name}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def load_wav(name):
    import wave
    with wave.open(str(REC_DIR / f"{name}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def record(seconds, prompt, name=None):
    if REPLAY:
        say(f"\n{B}{CY}▸ {prompt}{RS} {DIM}(replaying saved recording){RS}")
        return load_wav(name)
    say(f"\n{B}{CY}▸ {prompt}{RS}")
    for n in (3, 2, 1):
        print(f"  {DIM}starting in {n}…{RS}", end="\r", flush=True)
        time.sleep(0.8)
    print(" " * 30, end="\r")
    from martin.host import audio
    p = audio.record_stream(RATE)
    chunks, t0 = [], time.time()
    while time.time() - t0 < seconds:
        d = p.stdout.read(1024)
        if not d:
            break
        chunks.append(d)
        left = seconds - (time.time() - t0)
        x = np.frombuffer(d, dtype=np.int16).astype(np.float32) / 32768
        lvl = min(1.0, float(np.sqrt(np.mean(x * x))) * 12)
        bar = "█" * int(lvl * 30)
        print(f"  {GR}● REC{RS} {left:4.1f}s  {bar:<30}", end="\r", flush=True)
    p.kill()
    print(" " * 60, end="\r")
    x = np.frombuffer(b"".join(chunks), dtype=np.int16).astype(np.float32) / 32768
    if name:
        save_wav(name, x)          # kept so the tuning can be replayed and improved later
    return x


def rms_blocks(x, n):
    return np.array([np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(0, len(x) - n, n)])


async def martin_cmd(msg):
    import websockets
    try:
        async with websockets.connect("ws://127.0.0.1:47800", open_timeout=2) as ws:
            state = json.loads(await ws.recv())
            if msg:
                await ws.send(json.dumps(msg))
            return state
    except OSError:
        return None


def wake_hits(audio, strict):
    """Run MARTIN's wake pipeline over a recording; count wakes."""
    from vosk import Model, KaldiRecognizer, SetLogLevel
    SetLogLevel(-1)
    sys.path.insert(0, str(Path.home() / "src/martin"))
    from martin.daemon import load_config
    from martin import persona as P
    model = Model(str(DATA / "models/vosk-model-small-en-us-0.15"))
    cfg = load_config()
    p = P.find(cfg.get("persona", "martin")) or {"name": "Martin"}
    word = p["name"].lower()
    phrases = sorted({ph.format(name=word) for ph in cfg["wake_phrases"]})
    rec = KaldiRecognizer(model, RATE, json.dumps(phrases + ["[unk]"]))
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    ring, pending, hits, heard = collections.deque(maxlen=int(2.0 * RATE / 512)), -1, 0, []
    for i in range(0, len(pcm), 512):
        d = pcm[i:i + 512].tobytes()
        ring.append(d)
        if pending > 0:
            pending -= 1
            if pending == 0:
                pending = -1
                if not strict:
                    hits += 1
                else:
                    r = KaldiRecognizer(model, RATE)
                    r.AcceptWaveform(b"".join(ring))
                    t = json.loads(r.FinalResult()).get("text", "")
                    heard.append(t)
                    hits += word in t.split()
                ring.clear()
            continue
        t = json.loads(rec.Result())["text"] if rec.AcceptWaveform(d) else json.loads(rec.PartialResult())["partial"]
        if word in t.split():
            rec.Reset()
            pending = int(0.35 * RATE / 512)
    return hits, heard


def clap_events(x, floor):
    """Find sharp transients: (time, peak, brightness, decay seconds)."""
    e = rms_blocks(x, 128)
    out, i = [], 1
    while i < len(e):
        if e[i] > max(floor * 5, 0.004) and e[i] > e[i - 1] * 2.5:
            seg = x[i * 128:(i + 2) * 128]
            hf = float(np.sqrt(np.mean(np.diff(seg) ** 2)) / (np.sqrt(np.mean(seg ** 2)) + 1e-9))
            peak_i = i + int(np.argmax(e[i:i + 4]))
            peak = e[peak_i]
            j = peak_i
            while j < len(e) and e[j] > peak * 0.25 and j - peak_i < 40:
                j += 1
            out.append((i * 128 / RATE, float(peak), hf, (j - peak_i) * 128 / RATE))
            i = j + 8
        else:
            i += 1
    return out


REPLAY = False


def main(argv=None):
    global REPLAY
    REPLAY = "--replay" in (argv if argv is not None else sys.argv[1:])
    sys.path.insert(0, str(Path.home() / "src/martin"))
    from martin.claps import ClapDetector
    from martin.daemon import load_config
    from martin import persona as P
    persona_name = (P.find(load_config().get("persona", "martin")) or {"name": "Martin"})["name"]

    say(f"\n{B}MARTIN · microphone calibration{RS}  {DIM}(about 30 seconds){RS}")
    say(f"{DIM}Turn music off for this. MARTIN's wake detectors pause while we calibrate.{RS}")
    before = asyncio.run(martin_cmd(None)) or {}
    asyncio.run(martin_cmd({"cmd": "set", "key": "wake_word", "value": False}))
    asyncio.run(martin_cmd({"cmd": "set", "key": "clap_wake", "value": False}))

    try:
        quiet = record(3, "Stay quiet for a moment…", "quiet")
        floor = float(np.median(rms_blocks(quiet, 512)))
        say(f"  room noise: {floor:.4f}")

        speech = record(9, f"Say “Hey {persona_name}” three times, in your normal voice, with a pause between", "speech")
        r = rms_blocks(speech, 512)
        voiced = r[r > floor * 4]
        if len(voiced) < 5:
            say(f"  {RE}I barely heard you. Is the right microphone selected and unmuted?{RS}")
            return 1
        speech_lvl = float(np.percentile(voiced, 90))
        gain = float(np.clip(0.12 / speech_lvl, 1.0, 6.0))
        if floor * gain > 0.012:                      # don't amplify hiss into "speech"
            gain = max(1.0, 0.012 / floor)
        say(f"  your voice: {speech_lvl:.3f}  →  input gain ×{gain:.1f}")
        g_speech = np.clip(speech * gain, -1, 1)
        strict_hits, heard = wake_hits(g_speech, strict=True)
        loose_hits, _ = wake_hits(g_speech, strict=False)
        say(f"  wake word caught: {strict_hits}/3 (strict check)  {loose_hits}/3 (lenient)")
        if heard:
            say(f"  {DIM}second check heard: {' | '.join(h or '…' for h in heard)}{RS}")
        from martin.asr import parakeet_ready
        # The lenient setting is for the small recogniser; with Parakeet as the judge it would only let the television in.
        wake_verify = parakeet_ready() or strict_hits >= 2 or loose_hits <= strict_hits
        if not wake_verify:
            say(f"  {YE}The strict check rejects your pronunciation; switching to lenient.{RS}")

        claps = record(9, "Clap three times… pause… then clap three times again", "claps")
        ev = clap_events(np.clip(claps * gain, -1, 1), floor * gain)
        say(f"  transients found: {len(ev)}")
        for t, pk, hf, dec in ev[:8]:
            say(f"   {DIM}t={t:4.2f}s level {pk:.3f}  brightness {hf:.2f}  decay {dec*1000:.0f} ms{RS}")
        params = {"onset_abs": 0.012, "onset_ratio": 6.0, "hf_min": 0.40, "decay_ratio": 0.3, "decay_max": 0.35}
        if len(ev) >= 3:
            peaks = sorted(p for _, p, _, _ in ev)[-6:]
            hfs = sorted(h for _, _, h, _ in ev)[-6:]
            decs = [d for *_, d in ev]
            # Room-relative, not "as loud as your nearest clap": claps from across the room
            # are 5-10x quieter and echo longer (see tests/clapsim.py).
            params["onset_abs"] = round(max(floor * gain * 4, 0.008), 4)
            params["onset_ratio"] = 6.0
            params["hf_min"] = round(float(np.clip(min(hfs) * 0.6, 0.25, 0.40)), 3)
            params["decay_ratio"] = 0.3
            params["decay_max"] = round(float(np.clip(max(decs) * 2.0, 0.25, 0.40)), 3)

        def fires(audio, p):
            d = ClapDetector(**p)
            pcm = (np.clip(audio * gain, -1, 1) * 32767).astype(np.int16)
            return sum(d.feed(pcm[i:i + 512]) for i in range(0, len(pcm), 512))

        got, false_pos = fires(claps, params), fires(speech, params)
        say(f"  claps recognised: {got}/2 sets   false triggers on your speech: {false_pos}")
        if false_pos:
            params["hf_min"] = round(params["hf_min"] + 0.1, 3)
            params["onset_abs"] = round(params["onset_abs"] * 1.3, 4)
            got, false_pos = fires(claps, params), fires(speech, params)
            say(f"  tightened → claps {got}/2, false triggers {false_pos}")

        CAL.parent.mkdir(parents=True, exist_ok=True)
        CAL.write_text(json.dumps({"input_gain": round(gain, 2), "noise_floor": round(floor, 5),
                                   "wake_verify": wake_verify, "claps": params,
                                   "calibrated": time.strftime("%Y-%m-%d %H:%M")}, indent=2))
        verdict = GR + "ready" if got >= 1 and max(strict_hits, loose_hits) >= 2 else YE + "saved (try again somewhere quieter for better results)"
        say(f"\n{B}Calibration {verdict}{RS}. Restarting MARTIN…")
    finally:
        asyncio.run(martin_cmd({"cmd": "set", "key": "wake_word", "value": before.get("wake", True)}))
        asyncio.run(martin_cmd({"cmd": "set", "key": "clap_wake", "value": before.get("claps", False)}))
    from martin.host import WINDOWS
    subprocess.run([sys.executable, "-X", "utf8", "-m", "martin.cli", "restart"] if WINDOWS else ["systemctl", "--user", "restart", "martin"])
    say(f"{DIM}Done. Say “Hey Martin” or clap three times.{RS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
