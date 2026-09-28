"""Render every showcase artifact with the old and the new ArtifactView, off-screen.

  python docs/showcase/make.py [old-git-ref]     (default ref: 189f429, pre-redesign)
Outputs docs/showcase/out/<name>-before.png, -after.png and a side-by-side -compare.png.
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = HERE / "out"
QML = "/usr/lib/qt6/bin/qml"
FONT = str(Path.home() / ".local/share/fonts/inter/InterVariable.ttf")
OLD_REF = next((a[6:] for a in sys.argv[1:] if a.startswith("--ref=")), "189f429")

coffee = sorted(glob.glob(str(Path.home() / "Martin/artifacts/*turkish-coffee*/*.jpg")))
bgs = sorted(glob.glob("/usr/share/omarchy/themes/*/backgrounds/*.jpg"))
IMAGES = {"@coffee1": coffee[0] if coffee else "", "@coffee2": coffee[1] if len(coffee) > 1 else "",
          "@bg1": bgs[0] if bgs else "", "@bg2": bgs[len(bgs) // 3] if bgs else "", "@bg3": bgs[2 * len(bgs) // 3] if bgs else ""}


def resolve(obj):
    if isinstance(obj, dict):
        return {k: resolve(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve(v) for v in obj]
    if isinstance(obj, str) and obj in IMAGES:
        return Path(IMAGES[obj]).as_uri() if IMAGES[obj] else ""
    return obj


def stage(which: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix=f"martin-showcase-{which}-"))
    shutil.copy(HERE / "render.qml", d / "render.qml")
    if which == "after":
        shutil.copy(REPO / "qml/ArtifactView.qml", d / "ArtifactView.qml")
    else:
        old = subprocess.run(["git", "-C", str(REPO), "show", f"{OLD_REF}:qml/ArtifactView.qml"],
                             capture_output=True, text=True, check=True).stdout
        (d / "ArtifactView.qml").write_text(old)
    return d


def render(d: Path, art_file: Path, out: Path):
    env = dict(os.environ, QML_XHR_ALLOW_FILE_READ="1", QT_QPA_PLATFORM=os.environ.get("SHOWCASE_QPA", "wayland"))
    r = subprocess.run([QML, str(d / "render.qml"), "--", str(art_file), str(out)], env=env,
                       capture_output=True, text=True, timeout=60)
    errs = [l for l in r.stderr.splitlines() if "Error" in l or "unavailable" in l or "TypeError" in l]
    if errs:
        print("   ", out.name, "->", errs[:3])
    # trim the empty backdrop below the panel
    subprocess.run(["magick", str(out), "-background", "#07090f", "-flatten", "-bordercolor", "#07090f",
                    "-border", "28", str(out)], check=False)


def main():
    OUT.mkdir(exist_ok=True)
    samples = json.loads((HERE / "samples.json").read_text())
    only = [a for a in sys.argv[1:] if not a.startswith("-") and a in samples]
    if only:
        samples = {k: samples[k] for k in only}
    dirs = {w: stage(w) for w in ("before", "after")}
    tmp = Path(tempfile.mkdtemp(prefix="martin-showcase-json-"))
    for name, art in samples.items():
        art = resolve(art)
        art.setdefault("created", "2026-09-28 09:41")
        f = tmp / f"{name}.json"
        f.write_text(json.dumps(art))
        print(name)
        for w in ("before", "after"):
            render(dirs[w], f, OUT / f"{name}-{w}.png")
        b, a = OUT / f"{name}-before.png", OUT / f"{name}-after.png"
        lab = lambda t, c: ["(", "-size", "1100x56", "xc:#07090f", "-fill", c, "-font", FONT, "-pointsize", "26",
                            "-gravity", "center", "-annotate", "0", t, ")"]
        subprocess.run(["magick", "(", str(b), "-resize", "1100x", ")", *lab("BEFORE", "#8f99b3"), "+swap", "-append", str(OUT / "_b.png")])
        subprocess.run(["magick", "(", str(a), "-resize", "1100x", ")", *lab("AFTER", "#60a5fa"), "+swap", "-append", str(OUT / "_a.png")])
        subprocess.run(["magick", str(OUT / "_b.png"), "(", "-size", "24x10", "xc:#07090f", ")", str(OUT / "_a.png"),
                        "-background", "#07090f", "-gravity", "north", "+append", "-resize", "50%",
                        str(OUT / f"{name}-compare.png")])
    for p in (OUT / "_b.png", OUT / "_a.png"):
        p.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
