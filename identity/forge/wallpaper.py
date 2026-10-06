"""Wallpapers per theme: GLSL shaders (forge/wallpapers/*.frag) rendered once to PNG and
packaged as Plasma wallpapers (identity/themes/<id>/wallpaper/<kname>/)."""
import json
import subprocess
import tempfile
from pathlib import Path

from .util import out_dir

HERE = Path(__file__).resolve().parent
QSB = "/usr/lib/qt6/bin/qsb"
QML = "/usr/lib/qt6/bin/qml"
SEEDS = {"halo": 3.0, "monolith": 2.0, "solace": 5.0, "vanguard": 7.0, "atlas": 11.0, "tide": 13.0, "observatory": 17.0}


def compile_shader(name, dest):
    src = (HERE / "wallpapers" / f"{name}.frag").read_text()
    common = (HERE / "wallpapers" / "common.glsl").read_text()
    src = src.replace('#include "common.glsl"', common)
    with tempfile.NamedTemporaryFile("w", suffix=".frag", delete=False) as f:
        f.write(src)
    subprocess.run([QSB, "--glsl", "100 es,120,150", "--hlsl", "50", "--msl", "12", "-o", str(dest), f.name], check=True)
    return dest


def render(qsb, out_png, w, h, seed, variant=0):
    subprocess.run([QML, str(HERE / "render-wallpaper.qml"), "--", str(qsb), str(out_png), str(w), str(h),
                    str(seed), str(variant)], check=True, timeout=120)


def build(t, sizes=((1920, 1080), (3840, 2160))):
    pkg = out_dir(t, "wallpaper", t["kname"])
    img = pkg / "contents" / "images"
    img.mkdir(parents=True, exist_ok=True)
    qsb = out_dir(t, "wallpaper") / f"{t['wallpaper']}.frag.qsb"
    compile_shader(t["wallpaper"], qsb)
    for w, h in sizes:
        render(qsb, img / f"{w}x{h}.png", w, h, SEEDS[t["id"]])
    render(qsb, pkg / "contents" / "screenshot.png", 480, 270, SEEDS[t["id"]])
    # Shell glass samples a static blur, so it never needs continuous GPU blur.
    subprocess.run(["magick", str(img / "1920x1080.png"), "-blur", "0x28",
                    str(out_dir(t, "wallpaper") / "frost.png")], check=True)
    (pkg / "metadata.json").write_text(json.dumps({"KPlugin": {
        "Authors": [{"Name": "MARTIN OS"}], "Id": t["kname"], "License": "CC-BY-SA-4.0",
        "Name": f"MARTIN OS · {t['name']}"}}, indent=2))
    return pkg
