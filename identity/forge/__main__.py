"""python3 -m forge build|apply|apps [theme|all] | list | check

Builds every surface of a MARTIN OS theme into identity/themes/<id>/.
"""
import sys

from . import apps, aurorae, colors, hypr, icons, konsole, kvantum, plasma, tokens
from .themes import THEMES, get
from .util import contrast

STEPS = [("colors", colors.build), ("plasma style", plasma.build), ("kvantum", kvantum.build),
         ("decoration", aurorae.build), ("konsole", konsole.build), ("icons", icons.build), ("engine", hypr.build), ("shell tokens", tokens.build), ("supported apps", apps.build)]


def check(t):
    """Contrast audit: body text >= 4.5:1, secondary >= 4.5, labels >= 3, selection >= 4.5."""
    c = t["c"]
    rows = [("ink/bg", c["ink"], c["bg"], 4.5), ("ink/view", c["ink"], c["view"], 4.5),
            ("soft/bg", c["soft"], c["bg"], 4.5), ("dim/bg", c["dim"], c["bg"], 3.0),
            ("selectInk/select", c["selectInk"], c["select"], 4.5), ("ink/button", c["ink"], c["button"], 4.5),
            ("accent/bg", c["accent"], c["bg"], 4.5), ("accent/surface", c["accent"], c["surface"], 4.5),
            ("accent/hover", c["accent"], c["surface2"], 4.5), ("onAccent/accent", c["onAccent"], c["accent"], 4.5)]
    bad = 0
    for name, fg, bg, need in rows:
        r = contrast(fg, bg)
        ok = r >= need
        bad += not ok
        print(f"  {'ok ' if ok else 'LOW'} {name:18s} {r:5.2f}:1 (needs {need})")
    return bad


def main(argv):
    cmd = argv[0] if argv else "build"
    if cmd == "list":
        for t in THEMES.values():
            print(f"{t['id']:10s} {t['name']:10s} {t['tagline']}")
        return 0
    if cmd == "sounds":       # needs numpy: run with the MARTIN venv
        from . import sounds
        for tid in (list(THEMES) if len(argv) < 2 or argv[1] == "all" else [argv[1]]):
            print(tid, "sounds ->", sounds.build(get(tid)))
        return 0
    if cmd == "wallpaper":
        from . import wallpaper
        for tid in (list(THEMES) if len(argv) < 2 or argv[1] == "all" else [argv[1]]):
            print(tid, "wallpaper ->", wallpaper.build(get(tid)))
        return 0
    if cmd not in ("build", "apply", "apps", "check"):
        print("Use build, apply, apps, check, list, sounds or wallpaper", file=sys.stderr)
        return 2
    which = list(THEMES) if len(argv) < 2 or argv[1] == "all" else [argv[1]]
    if cmd == "check":
        bad = 0
        for tid in which:
            print(tid)
            bad += check(get(tid))
        return 1 if bad else 0
    for tid in which:
        t = get(tid)
        for name, fn in STEPS:
            if cmd == "apps" and name != "supported apps":
                continue
            if cmd == "apply" and name == "icons" and (icons.out_dir(t, "icons") / (t["kname"] + "-Icons") / "index.theme").exists():
                continue
            fn(t)
        print(f"{tid}: {cmd} complete")
    return 0


sys.exit(main(sys.argv[1:]))
