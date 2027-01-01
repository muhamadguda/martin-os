"""Music: FL Studio projects, samples and mixes.

  martin music find "<words>" [--bpm 120] [--key Am]      samples and projects by name, speed and key
  martin music projects                                   FL Studio projects, newest first, with tempo and what is in them (without the autosaves)
  martin music copy "<project>" ["<better name>"]         a dated copy before a big change, or the same project under a name that says something
  martin music mix "<file.wav|flac|mp3>" ["<reference>"]  how loud, how wide, what is too much: numbers and what to do about them
  martin music folder "<folder>"                          another place where your samples are
  martin music scan                                       listen to new samples (a part each time; it goes on by itself when you are away)

Projects are only read, never changed: a new name is a copy. In FL Studio itself he works with martin-ui; it draws its own controls, so go by
picture and by its keys: Space play or stop, F5 playlist, F6 channel rack, F7 piano roll, F9 mixer, Ctrl+S save (ask first), Ctrl+R export.
"""
from __future__ import annotations

import os
import re
import shutil
import struct
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from martin import host, store

HOME = Path.home()
FILE = HOME / ".local/share/martin/music.json"
FL = Path(os.environ.get("ProgramFiles", "/opt")) / "Image-Line"            # the samples FL Studio brings along are in there
SOUND = {".wav", ".flac", ".mp3", ".ogg", ".aif", ".aiff"}
KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def load() -> dict:
    return {"folders": [], "heard": {}, **store.load(FILE, {})}


def folders() -> list[Path]:
    own = [Path(f) for f in load()["folders"]]
    usual = [HOME / "Documents/Image-Line/FL Studio/Projects", HOME / "Documents/Image-Line/Data/FL Studio/Projects", HOME / "Music", HOME / "Documents/Image-Line/FL Studio/Audio", HOME / "Documents/Image-Line/Audio"]
    return [p for p in dict.fromkeys(own + usual + sorted(FL.glob("FL Studio */Data/Patches/Packs"))) if p.is_dir()]


def files(kinds) -> list[Path]:
    from martin.tidy import walk
    seen = {}
    for root in folders():
        for p, st in walk(root, 15):
            if p.suffix.lower() in kinds:
                seen[p] = st.st_mtime
    return sorted(seen, key=lambda p: -seen[p])


# ---- FL Studio's own files -----------------------------------------------------------------------------------------------
def _events(b: bytes, i: int, short: bool) -> tuple[list, bool]:
    """([(number, data)], read cleanly to the end). In FL Studio 26 event 172 has three bytes where its range says four."""
    out = []
    while i < len(b):
        ev = b[i]
        i += 1
        n = 1 if ev < 64 else 2 if ev < 128 else (3 if short and ev == 172 else 4) if ev < 192 else 0
        if not n:
            shift = 0
            while i < len(b):
                c = b[i]
                i += 1
                n |= (c & 127) << shift
                shift += 7
                if c < 128:
                    break
        if i + n > len(b):
            return out, False
        out.append((ev, b[i:i + n]))
        i += n
    return out, True


def flp(p: Path) -> dict:
    """Tempo, title, version, instruments and sounds from an .flp: a list of events, each a number and its data."""
    b = p.read_bytes()
    if b[:4] != b"FLhd" or len(b) < 22:
        raise ValueError(f"{p.name} isn't an FL Studio project.")
    start = 8 + struct.unpack_from("<I", b, 4)[0] + 8
    reads = [_events(b, start, short) for short in (False, True)]
    ev = next((e for e, ok in reads if ok and any(n in (66, 156) for n, _ in e)), reads[0][0])

    def words(d):
        return d.decode("utf-16-le" if len(d) > 1 and d[1] == 0 else "latin-1", "ignore").rstrip("\0")

    def all_(n):
        return list(dict.fromkeys(w for e, d in ev if e == n and (w := words(d))))
    bpm = next((struct.unpack("<I", d)[0] / 1000 for n, d in ev if n == 156), None) or next((float(struct.unpack("<H", d)[0]) for n, d in ev if n == 66), None)      # 66: before version 3.4
    return {"channels": struct.unpack_from("<H", b, 10)[0], "bpm": bpm, "title": next(iter(all_(194)), ""), "version": next((d.decode("latin-1", "ignore").rstrip("\0") for n, d in ev if n == 199), ""), "plugins": all_(201), "sounds": all_(203)[:40]}


def copy(name: str, new: str = "") -> Path:
    all_ = [{"id": str(p), "title": p.stem} for p in files({".flp"})]
    src = Path(name).expanduser() if name.lower().endswith(".flp") and Path(name).expanduser().is_file() else Path(store.pick(all_, name)["id"])
    flp(src)                                         # a damaged one is worth knowing about before it is copied
    to = src.with_name(re.sub(r'[<>:"/\\|?*]', "", new).strip() + ".flp") if new else src.parent / "Backup" / f"{src.stem} {datetime.now():%Y-%m-%d %H.%M.%S}.flp"
    if to.exists():
        raise ValueError(f"There is a {to.stem} already.")
    to.parent.mkdir(exist_ok=True)
    shutil.copy2(src, to)
    return to


# ---- listening -----------------------------------------------------------------------------------------------------------------
def sound(p: Path, seconds: float = 0) -> tuple[np.ndarray, int]:
    """(samples x 2, rate)"""
    import soundfile as sf
    with sf.SoundFile(str(p)) as f:
        x = f.read(int(seconds * f.samplerate) if seconds else -1, dtype="float32", always_2d=True)
        return (np.repeat(x, 2, 1) if x.shape[1] == 1 else x[:, :2]), f.samplerate


def tempo(mono: np.ndarray, rate: int) -> float | None:
    """From how the attacks repeat; None for a single hit."""
    hop = rate // 100
    n = len(mono) // hop
    if n < 300:
        return None
    w = np.hanning(hop * 2)
    spec = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(mono[:n * hop], hop * 2)[::hop] * w))
    e = np.maximum(0, np.diff(np.log1p(20 * spec), axis=0)).sum(1)
    e -= np.convolve(e, np.ones(50) / 50, "same")
    ac = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * len(e))) ** 2)[:len(e)]
    if ac[0] <= 0:
        return None
    best, score = None, 0.0
    for bpm in np.arange(70, 180, 0.5):
        lag = 6000 / bpm
        s = sum(np.interp(lag * k, np.arange(len(ac)), ac) / k ** 0.5 for k in (1, 2, 4) if lag * k < len(ac)) * np.exp(-0.5 * (np.log2(bpm / 122) / 0.9) ** 2)
        if s > score:
            best, score = float(bpm), s
    return best if best and np.interp(6000 / best, np.arange(len(ac)), ac) > 0.12 * ac[0] else None


def key(mono: np.ndarray, rate: int) -> str | None:
    n = 8192
    if len(mono) < n * 2:
        return None
    f = np.lib.stride_tricks.sliding_window_view(mono, n)[::n // 2][:400] * np.hanning(n)
    s = np.abs(np.fft.rfft(f)).sum(0)
    hz = np.fft.rfftfreq(n, 1 / rate)
    ok = (hz > 60) & (hz < 2000)
    chroma = np.bincount((np.round(12 * np.log2(hz[ok] / 440)) + 9).astype(int) % 12, s[ok] ** 1.5 / hz[ok] ** 0.5, 12)
    if chroma.max() <= 0:
        return None
    r = [(np.corrcoef(np.roll(t, i), chroma)[0, 1], KEYS[i] + end) for i in range(12) for t, end in ((MAJOR, ""), (MINOR, "m"))]
    top = max(r)
    return top[1] if top[0] > 0.6 else None


def loudness(x: np.ndarray, rate: int) -> tuple[float, float]:
    """(LUFS over all, range in LU) after ITU-R BS.1770: its two filters laid over the spectrum, then the gates."""
    f = np.fft.rfftfreq(len(x), 1 / rate)
    z = np.exp(-2j * np.pi * f / rate)

    def shelf():
        k, vh = np.tan(np.pi * 1681.974450955533 / rate), 10 ** (3.999843853973347 / 20)
        q, vb = 0.7071752369554196, vh ** 0.4996667741545416
        a0 = 1 + k / q + k * k
        return ((vh + vb * k / q + k * k) + 2 * (k * k - vh) * z + (vh - vb * k / q + k * k) * z ** 2) / (a0 + 2 * (k * k - 1) * z + (1 - k / q + k * k) * z ** 2)

    def low():
        k, q = np.tan(np.pi * 38.13547087602444 / rate), 0.5003270373238773
        a0 = 1 + k / q + k * k
        return (1 - 2 * z + z ** 2) / (1 + (2 * (k * k - 1) / a0) * z + ((1 - k / q + k * k) / a0) * z ** 2)
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * (shelf() * low())[:, None], len(x), axis=0)
    c = np.concatenate([[0.0], np.cumsum((y ** 2).sum(1), dtype=np.float64)])

    def blocks(sec, hop):
        n, h = int(sec * rate), int(hop * rate)
        i = np.arange(0, max(1, len(x) - n + 1), h)
        return (c[np.minimum(i + n, len(x))] - c[i]) / n
    db = lambda p: -0.691 + 10 * np.log10(np.maximum(p, 1e-12))
    p = blocks(0.4, 0.1)
    p = p[db(p) > -70]
    if not len(p):
        return -70.0, 0.0
    total = float(db(p[db(p) > db(p.mean()) - 10].mean()))
    s = blocks(3, 1)
    s = s[db(s) > -70]
    s = db(s[db(s) > db(s.mean()) - 20]) if len(s) else np.array([total])
    return total, float(np.percentile(s, 95) - np.percentile(s, 10))


BANDS = (("Sub", 20, 60), ("Bass", 60, 200), ("Low mids", 200, 500), ("Mids", 500, 2000), ("High mids", 2000, 6000), ("Highs", 6000, 16000))
USUAL = {"Sub": -9, "Bass": -4, "Low mids": -8, "Mids": -9, "High mids": -15, "Highs": -20}      # dB of all, finished pop and electronic music


def measure(p: Path) -> dict:
    x, rate = sound(p, 600)
    if len(x) < rate:
        raise ValueError("That is too short to say anything about it.")
    lufs, lra = loudness(x, rate)
    hot = np.argsort(-np.abs(x).max(1))[:40]          # between the samples it can be louder than on them
    peak = float(np.abs(x).max())
    for i in hot:
        a = max(0, i - 32)
        seg = x[a:a + 64]
        if len(seg) == 64:
            up = np.fft.irfft(np.pad(np.fft.rfft(seg * 1.0, axis=0), ((0, 96), (0, 0))), 256, axis=0) * 4
            peak = max(peak, float(np.abs(up[64:192]).max()))
    mid, side = x.mean(1), (x[:, 0] - x[:, 1]) / 2
    n = 1 << 15
    s = np.zeros(n // 2 + 1)
    low_side = low_mid = 1e-12
    hz = np.fft.rfftfreq(n, 1 / rate)
    for i in range(0, max(1, len(mid) - n), max(n, len(mid) // 200)):
        a = np.abs(np.fft.rfft(mid[i:i + n] * np.hanning(len(mid[i:i + n])), n)) ** 2
        b = np.abs(np.fft.rfft(side[i:i + n] * np.hanning(len(side[i:i + n])), n)) ** 2
        s += a + b
        low_mid += a[hz < 120].sum()
        low_side += b[hz < 120].sum()
    all_ = max(s[(hz >= 20) & (hz < 16000)].sum(), 1e-12)
    l, r = x[:, 0], x[:, 1]
    corr = float((l * r).sum() / max(np.sqrt((l ** 2).sum() * (r ** 2).sum()), 1e-9))
    clip = int((np.abs(x).max(1) >= 0.9999).sum())
    return {"file": p.name, "secs": round(len(x) / rate, 1), "rate": rate, "lufs": round(lufs, 1), "range": round(lra, 1), "peak": round(20 * np.log10(max(peak, 1e-6)), 1), "clipped": clip, "corr": round(corr, 2),
            "low_side": round(10 * np.log10(low_side / low_mid), 1), "bands": {b: round(10 * np.log10(max(s[(hz >= lo) & (hz < hi)].sum(), 1e-12) / all_), 1) for b, lo, hi in BANDS}, "bpm": tempo(mid[:60 * rate], rate), "key": key(mid[:60 * rate], rate)}


def advice(d: dict, ref: dict | None = None) -> list[str]:
    """What a mixing engineer would say about these numbers; nothing when they are fine."""
    out = []
    if d["clipped"] > 3:
        out.append(f"It clips: {d['clipped']} samples are at full scale. Lower the master before the limiter.")
    elif d["peak"] > -0.9:
        out.append(f"Peaks reach {d['peak']} dBTP; streaming services distort above -1. Set the limiter's ceiling to -1.")
    if d["lufs"] > -8:
        out.append(f"At {d['lufs']} LUFS it is very loud: services turn it down to about -14, and the punch is gone. Ease the limiter.")
    elif d["lufs"] < -16:
        out.append(f"At {d['lufs']} LUFS it is quiet; about {-14 - d['lufs']:.0f} dB more would match other songs.")
    if d["range"] < 3:
        out.append(f"Hardly any dynamics ({d['range']} LU): verse and chorus are equally loud.")
    if d["corr"] < 0:
        out.append("Left and right work against each other: parts vanish on a phone. Check the stereo wideners in mono.")
    if d["low_side"] > -12:
        out.append("The lowest notes are spread wide; keep everything below 120 Hz in the middle.")
    for b, v in d["bands"].items():
        want = ref["bands"][b] if ref else USUAL[b]
        if v - want > (4 if ref else 6):
            out.append(f"{b}: {v - want:.0f} dB more than {'in the reference' if ref else 'usual'}. Cut there, or see which track fills it.")
        elif want - v > (4 if ref else 8):
            out.append(f"{b}: {want - v:.0f} dB less than {'in the reference' if ref else 'usual'}.")
    return out


# ---- the library --------------------------------------------------------------------------------------------------------------------
def guess(name: str) -> dict:
    """What the file's name says already: 'Loop_128bpm_F#m'"""
    b = re.search(r"(?<!\d)(\d{2,3})\s*_?bpm", name, re.I) or re.search(r"(?:^|[_ -])(\d{2,3})(?=[_ -])", name)
    k = re.search(r"(?:^|[_ -])([A-G])(#|b|sharp|flat)?\s*(m|min|minor|maj|major)?(?=[_ .-]|$)", name)
    out = {}
    if b and 60 <= int(b[1]) <= 200:
        out["bpm"] = float(b[1])
    if k:
        i = KEYS.index(k[1]) + (1 if (k[2] or "") in ("#", "sharp") else -1 if k[2] else 0)
        out["key"] = KEYS[i % 12] + ("m" if (k[3] or "").startswith("m") and not (k[3] or "").startswith("maj") else "")
    return out


def scan(most: float = 20) -> str:
    d, end, n = load(), time.time() + most, 0
    for p in files(SOUND):
        k = str(p)
        if k in d["heard"]:
            continue
        if time.time() > end:
            break
        try:
            x, rate = sound(p, 20)
            g = guess(p.stem)
            d["heard"][k] = {"s": round(len(x) / rate, 1), "bpm": g.get("bpm") or tempo(x.mean(1), rate), "key": g.get("key") or key(x.mean(1), rate)}
        except Exception:
            d["heard"][k] = {"s": 0, "bpm": None, "key": None}
        n += 1
    store.save(FILE, d)
    left = sum(str(p) not in d["heard"] for p in files(SOUND))
    return f"Listened to {n}, {left} to go." if left else f"All {len(d['heard'])} samples are known."


def find(words: str, bpm: float = 0, k: str = "") -> list[tuple[str, dict]]:
    q, out, heard = words.lower().split(), [], load()["heard"]
    for p in files(SOUND | {".flp", ".wv"}):           # .wv: FL Studio plays it, he can only go by its name
        h = heard.get(str(p)) or guess(p.stem)
        if all(w in str(p).lower() for w in q) and (not bpm or h.get("bpm") and min(abs(h["bpm"] * f - bpm) for f in (0.5, 1, 2)) <= 2) and (not k or (h.get("key") or "").lower() == k.lower()):
            out.append((str(p), h))
    return out[:30]


def tick(m):
    from martin import modes
    if host.idle() > 300 and not modes.saving() and folders() and (FILE.exists() or any(HOME.glob("Documents/Image-Line"))):
        if any(str(p) not in load()["heard"] for p in files(SOUND)[:4000]):
            scan(20)


def page(m):
    rows = []
    for p in [p for p in files({".flp"}) if p.parent.name != "Backup"][:15]:
        try:
            d = flp(p)
        except (ValueError, OSError, struct.error):
            continue
        rows.append({"id": str(p), "group": "FL Studio projects", "glyph": "play", "title": d["title"] or p.stem, "text": (f"{d['bpm']:g} BPM · " if d["bpm"] else "") + f"{d['channels']} channels", "at": p.stat().st_mtime, "actions": [{"id": "open", "label": "Open"}]})
    for p in [p for p in files({".wav", ".flac", ".mp3"}) if FL not in p.parents and p.stat().st_size > 5e6][:8]:
        rows.append({"id": str(p), "group": "Mixes", "glyph": "sound", "title": p.stem, "text": f"{p.stat().st_size / 1e6:.0f} MB", "at": p.stat().st_mtime, "actions": [{"id": "mix", "label": "Check"}, {"id": "open", "label": "Play"}]})
    return {"title": "Music", "glyph": "sound", "text": f"{len(load()['heard'])} samples known" if load()["heard"] else "", "rows": rows, "ask": "Find samples: kick 128 bpm", "empty": "Name a folder with your samples: martin music folder"}


def show(m, p: Path, ref: Path | None = None) -> str:
    from martin import artifacts
    d, r = measure(p), measure(ref) if ref else None
    a = artifacts.new(p.stem, "Mix check" + (f" against {ref.stem}" if ref else ""))
    say = advice(d, r)
    stats = [["Loudness", f"{d['lufs']} LUFS"], ["True peak", f"{d['peak']} dBTP"], ["Dynamics", f"{d['range']} LU"], ["Stereo", f"{d['corr']:+}"], ["Tempo", f"{d['bpm']:g} BPM" if d["bpm"] else "?"], ["Key", d["key"] or "?"]]
    series = [{"name": p.stem[:30], "values": list(d["bands"].values())}, {"name": ref.stem[:30] if ref else "Usual", "values": list((r["bands"] if r else USUAL).values())}]
    a["blocks"] = [{"type": "stats", "items": stats}, {"type": "text", "text": "\n".join(f"- {s}" for s in say) or "Nothing stands out. It is ready to be judged by ear."}, {"type": "table", "title": "Balance, dB of the whole", "columns": ["", *[s["name"] for s in series]], "rows": [[b, *[s["values"][i] for s in series]] for i, b in enumerate(d["bands"])]}]
    m.show_artifact(artifacts.prepare(a) if hasattr(artifacts, "prepare") else a)
    return say[0] if say else "Nothing stands out in the numbers."


def press(m, row, action):
    if action == "mix":
        from martin import care
        return care._behind(m, "Listening to the mix", lambda: show(m, Path(row)))
    host.open_target(row)
    return ""


def say(m, text):
    x = re.search(r"(\d{2,3})\s*bpm", text, re.I)
    hits = find(re.sub(r"\d{2,3}\s*bpm", "", text, flags=re.I), float(x[1]) if x else 0)
    if not hits:
        return "Nothing like that."
    from martin import artifacts
    a = artifacts.new(f"Samples: {text}"[:60])
    a["blocks"] = [{"type": "table", "columns": ["Name", "BPM", "Key", "Folder"], "rows": [[Path(p).stem, h.get("bpm") or "", h.get("key") or "", Path(p).parent.name] for p, h in hits]}]
    m.show_artifact(a)
    return ""


def call(m, cmd):
    return {"text": show(m, Path(str(cmd["text"])), Path(str(cmd["ref"])) if cmd.get("ref") else None)}


@store.run
def cli(rest):
    from martin import abilities
    from martin.notes import _opt
    bpm, k = float(_opt(rest, "--bpm") or 0), _opt(rest, "--key")
    a = rest[0] if rest else ""
    if a == "find":
        return print("\n".join(f"{p}" + (f"  {h['bpm']:g} BPM" if h.get("bpm") else "") + (f"  {h['key']}" if h.get("key") else "") for p, h in find(" ".join(rest[1:]), bpm, k)) or "Nothing like that.")
    if a == "projects":
        for p in [p for p in files({".flp"}) if p.parent.name != "Backup"][:40]:
            d = flp(p)
            print(f"{datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d} {p}  {d['bpm'] and format(d['bpm'], 'g') or '?'} BPM, {d['channels']} channels, FL {d['version']}" + (f", with {', '.join((d['plugins'] + d['sounds'])[:5])}" if d["plugins"] or d["sounds"] else ""))
        return 0
    if a == "copy" and len(rest) > 1:
        return print(f"Copied to {copy(rest[1], ' '.join(rest[2:]))}")
    if a == "mix":
        ps = [Path(x).expanduser().resolve() for x in rest[1:3]]
        if not all(p.is_file() for p in ps) or not ps:
            raise ValueError("That file isn't there.")
        return abilities.ask_cli("music", timeout=120, text=str(ps[0]), ref=str(ps[1]) if len(ps) > 1 else "")
    if a == "folder":
        p = Path(" ".join(rest[1:])).expanduser().resolve()
        if not p.is_dir():
            raise ValueError("That folder isn't there.")
        d = load()
        store.save(FILE, {**d, "folders": list(dict.fromkeys(d["folders"] + [str(p)]))})
        return print(f"I look in {p} too.")
    if a == "scan":
        return print(scan(50))
    print(__doc__.strip())
    return 2
