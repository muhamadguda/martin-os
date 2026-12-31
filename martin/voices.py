"""Voice catalogue for MARTIN (Pocket TTS and Piper neural voices, offline).

  martin voice list            curated voices, * = current, ✓ = downloaded
  martin voice preview <id>    hear a voice (downloads it if needed)
  martin voice set <id>        make it MARTIN's voice
"""

import json
import urllib.request
from pathlib import Path

from martin import pocket

VOICES_DIR = Path.home() / ".local/share/martin/voices"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

# id -> (label, description)
CATALOGUE = {
    **{"pocket-" + v: x for v, x in pocket.VOICES.items()},
    "ar_JO-kareem-medium":               ("Kareem",    "Arabic male · Jordanian locale"),
    "en_GB-alan-medium":                  ("Alan",      "British male · calm, JARVIS-like (default)"),
    "en_GB-northern_english_male-medium": ("Northern",  "British male · northern English, warm"),
    "en_GB-cori-high":                    ("Cori",      "British female · clear, high quality"),
    "en_GB-jenny_dioco-medium":           ("Jenny",     "British female · friendly"),
    "en_GB-alba-medium":                  ("Alba",      "Scottish female · soft"),
    "en_GB-southern_english_female-low":  ("Southern",  "British female · southern English (lighter model)"),
    "en_US-ryan-high":                    ("Ryan",      "American male · confident, high quality"),
    "en_US-joe-medium":                   ("Joe",       "American male · relaxed"),
    "en_US-john-medium":                  ("John",      "American male · steady narrator"),
    "en_US-bryce-medium":                 ("Bryce",     "American male · youthful"),
    "en_US-norman-medium":                ("Norman",    "American male · deep"),
    "en_US-hfc_male-medium":              ("HFC Male",  "American male · neutral"),
    "en_US-lessac-high":                  ("Lessac",    "American female · expressive, high quality"),
    "en_US-kristin-medium":               ("Kristin",   "American female · bright"),
    "en_US-amy-medium":                   ("Amy",       "American female · neutral"),
    "en_US-hfc_female-medium":            ("HFC Female", "American female · crisp"),
}


def resolve(query: str) -> str | None:
    """Accept an id, a friendly name ("ryan") or a unique fragment."""
    q = query.strip().lower().replace(" ", "_")
    if q in CATALOGUE:
        return q
    for vid, (label, _) in CATALOGUE.items():
        if label.lower().replace(" ", "_") == q:
            return vid
    hits = [vid for vid in CATALOGUE if q in vid.lower()]
    return hits[0] if len(hits) == 1 else None


def is_downloaded(vid: str) -> bool:
    if vid.startswith("pocket-"):
        return pocket.ready(vid[7:])
    return (VOICES_DIR / f"{vid}.onnx").exists() and (VOICES_DIR / f"{vid}.onnx.json").exists()


def download(vid: str, progress=print) -> Path:
    if vid.startswith("pocket-"):
        return pocket.get(vid[7:], progress)
    lang = vid.split("-")[0]             # en_GB
    family = lang.split("_")[0]          # en
    _, name, quality = vid.split("-", 2)
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    for suffix in (".onnx.json", ".onnx"):
        dest = VOICES_DIR / f"{vid}{suffix}"
        if dest.exists() and dest.stat().st_size > 0:
            continue
        url = f"{BASE}/{family}/{lang}/{name}/{quality}/{vid}{suffix}"
        progress(f"downloading {vid}{suffix}…")
        tmp = dest.with_suffix(dest.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(dest)
    return VOICES_DIR / f"{vid}.onnx"


def listing(current: str) -> str:
    rows = []
    for vid, (label, desc) in CATALOGUE.items():
        mark = "*" if vid == current else " "
        have = "✓" if is_downloaded(vid) else " "
        rows.append(f" {mark} {have} {label:<11} {desc:<48} {vid}")
    return "\n".join(rows)


def as_json() -> str:
    return json.dumps([{"id": v, "label": l, "desc": d, "downloaded": is_downloaded(v)} for v, (l, d) in CATALOGUE.items()])
