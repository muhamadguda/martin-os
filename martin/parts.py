"""Parts that are downloaded once, each with its source, size and checksum. Nothing here is fetched on its own.

  martin parts                 what there is, what each is for, and what is here
  martin parts get <name>|all  download it; MARTIN asks you first when he is the one who wants it (gate.py)

Files come from the address below over HTTPS, are checked against the SHA-256 written here before they are put in place, and
go on where they stopped after a broken connection. Programs come through winget, which checks its own.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SHARE = Path.home() / ".local/share/martin"
HF = "https://huggingface.co/{}/resolve/{}/{}"
_EGY = ("moeshawky/faster-whisper-small-egyptian-arabic", "2e9e3b121068c1c6326aabb762b2e89092f62bbc")
_TINY = ("Systran/faster-whisper-tiny", "d90ca5fe260221311c53c58e660288d3deb8d356")
_QWEN = ("unsloth/Qwen3-1.7B-GGUF", "d7f544eead698dbd1f15126ef60b45a1e1933222")


def _hf(repo, folder, *files):
    """(where it goes, address, size, sha256); no checksum for small text files, whose size is checked."""
    return [(SHARE / folder / name, HF.format(repo[0], repo[1], name), size, sha) for name, size, sha in files]


PARTS = {
    "obsidian": {"for": "reading and writing MARTIN's memory yourself, with links and a map", "from": "obsidian.md, through winget",
                 "winget": "Obsidian.Obsidian", "mb": 110},
    "recall": {"for": "search by meaning in notes, conversations and files", "from": "Hugging Face, sentence-transformers", "mb": 487},
    "local": {"for": "a small brain for when you are offline or the limit is used up", "from": "llama.cpp through winget; Qwen3 1.7B from Hugging Face, unsloth",
              "winget": "ggml.llamacpp", "mb": 1150,
              "files": _hf(_QWEN, "local/models", ("Qwen3-1.7B-Q4_K_M.gguf", 1107409472, "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"))},
    "arabic": {"for": "understanding spoken Egyptian Arabic, and an Arabic voice", "from": "Hugging Face: moeshawky, Systran, rhasspy (Piper)", "mb": 632, "pip": ["faster-whisper"],
               "files": _hf(_EGY, "asr/whisper-egyptian", ("model.bin", 483546977, "eef2cbde70d256f29b6e3432c85b92becd26f804650e855cc4ff7e66f12122b0"),
                            ("config.json", 2348, ""), ("preprocessor_config.json", 315, ""), ("tokenizer.json", 3930494, ""), ("vocabulary.json", 1068103, "")) +
               _hf(_TINY, "asr/whisper-tiny", ("model.bin", 75538270, "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1"),
                   ("config.json", 2249, ""), ("tokenizer.json", 2203239, ""), ("vocabulary.txt", 459861, "")) +
               [(SHARE / "voices" / f"ar_JO-kareem-medium.onnx{x}", "https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx" + x, n, sha)
                for x, n, sha in (("", 63221984, "4b8adef5312e5fce20abb2b10a2426f423b83a662e1dbb32aa12127a4af38bca"), (".json", 6084, ""))]},
    "voice": {"for": "telling your voice from someone else's", "from": "Hugging Face, welcomyou (3D-Speaker CAM++)", "mb": 28,
              "files": _hf(("welcomyou/campplus-3dspeaker-200k-onnx", "6265ff7af2a104d745b4389026ed9815c6c1c6ff"), "voice-id",
                           ("campplus_cn_en_common_200k.onnx", 28283928, "dd1740aa1e1ffa3895f96aef2166b8af2bb2ad09c00769dd275ee36aef6a2a7f"))},
}


def here(name: str) -> bool:
    p = PARTS[name]
    if name == "recall":
        from martin import recall
        return all((SHARE / "models" / recall.MODEL / f).exists() for f in recall.CHECKSUMS)
    if name == "obsidian":
        from martin import notes
        return bool(notes.program())
    ok = all(f.exists() and f.stat().st_size == size for f, _, size, _ in p.get("files", ()))
    if name == "local":
        from martin import local
        return ok and bool(local.server())
    return ok


def get(name: str) -> str:
    p = PARTS[name]
    if here(name):
        if name == "obsidian":
            from martin import notes
            notes.ensure()
            return "obsidian: already here" + ("" if notes.introduce() else "; close it and run this again, so that it learns where my memory is")
        return f"{name}: already here"
    if p.get("winget"):
        r = subprocess.run(["winget", "install", "--id", p["winget"], "-e", "--silent", "--accept-package-agreements", "--accept-source-agreements"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode and "already installed" not in r.stdout:
            raise OSError(f"winget couldn't install {p['winget']}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.returncode}")
    if p.get("pip"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *p["pip"]], check=True)
    from martin.recall_download import download
    for path, url, size, sha in p.get("files", ()):
        if path.exists() and path.stat().st_size == size:
            continue
        print(f"  {path.name} ({size / 1e6:.0f} MB)…", flush=True)
        download(path, url, size, sha or None)
    if name == "recall":
        from martin import recall
        from martin.daemon import save_setting
        save_setting("recall_model", recall.MODEL)
        recall.index("all")
    if name == "obsidian":
        from martin import notes
        notes.ensure()
        notes.introduce()                            # before its first start, so that it opens on his memory and not on an empty vault
    return f"{name}: ready"


def cli(rest):
    if rest[:1] == ["get"] and len(rest) == 2:
        names = list(PARTS) if rest[1] == "all" else [rest[1]]
        if any(n not in PARTS for n in names):
            print("There is " + ", ".join(PARTS) + ".")
            return 2
        bad = 0
        for n in names:
            try:
                print(get(n), flush=True)
            except (OSError, ValueError, subprocess.CalledProcessError) as e:
                bad = 1
                print(f"{n}: {e}", file=sys.stderr)
        return bad
    free = shutil.disk_usage(Path.home()).free // 10**9
    for n, p in PARTS.items():
        print(f"{'✓' if here(n) else ' '} {n:<9} {p['mb']:>5} MB  {p['for']}\n{'':19}from {p['from']}")
    print(f"\n{free} GB free. Get one with: martin parts get <name>")
    return 0
