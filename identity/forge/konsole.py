"""Konsole colour scheme + profile per theme (ANSI palette tuned to each theme's light)."""
from .util import csv, mix, out_dir

PAL = {   # Color0..7 normal; intense/faint derived
    "halo": ["#1b1f33", "#ff7d8c", "#5fe0a6", "#ffc56b", "#8ea2ff", "#d3a8ff", "#7fd8f0", "#c4c9de"],
    "monolith": ["#1a1a1a", "#ff3b30", "#a6e3a1", "#ffd166", "#bdbdbd", "#e0e0e0", "#9a9a9a", "#d6d6d6"],
    "solace": ["#3b302a", "#c2402f", "#3f8a5c", "#b57a12", "#3d6f9e", "#87559c", "#2f8a86", "#e8ddd0"],
    "vanguard": ["#2a241b", "#ff4d2e", "#9bd46a", "#ffb000", "#6fb6c9", "#ff8a5c", "#4fd1c5", "#e0d2b8"],
}
OPACITY = {"halo": 0.78, "monolith": 1.0, "solace": 0.96, "vanguard": 0.9, "atlas": 0.92, "tide": 0.98, "observatory": 0.90}
PAL.update(atlas=["#17323b", "#ff8d9a", "#66e3c4", "#eac184", "#89baff", "#c8a0ed", "#84d4d9", "#c0d7d0"],
           tide=["#153b34", "#b33f39", "#176754", "#8b5828", "#365d8d", "#68517c", "#286b73", "#dce8e0"],
           observatory=["#22223a", "#ff8f9f", "#91d7b4", "#efca8f", "#97b9fa", "#d7adff", "#95d9ed", "#d2c6e4"])


def build(t):
    c = t["c"]
    tid = t["id"]
    dark = t["dark"]
    bg = c["view"] if tid != "solace" else "#fbf6ef"
    fg = c["ink"]
    lines = ["[General]", f"Description=MARTIN OS · {t['name']}", f"Opacity={OPACITY[tid]}",
             f"Blur={'true' if OPACITY[tid] < 1 else 'false'}", "Wallpaper=", ""]
    entries = {"Background": (bg, mix(bg, c["ink"], 0.04), bg),
               "Foreground": (fg, "#ffffff" if dark else "#000000", c["dim"])}
    for i, col in enumerate(PAL[tid]):
        if dark:
            entries[f"Color{i}"] = (col, mix(col, "#ffffff", 0.3), mix(col, bg, 0.45))
        else:
            entries[f"Color{i}"] = (col, mix(col, "#000000", 0.2), mix(col, bg, 0.45))
    for key, (n, i, f) in entries.items():
        lines += [f"[{key}]", f"Color={csv(n)}", "", f"[{key}Intense]", f"Color={csv(i)}", "",
                  f"[{key}Faint]", f"Color={csv(f)}", ""]
    d = out_dir(t, "konsole")
    (d / f"{t['kname']}.colorscheme").write_text("\n".join(lines))
    cursor = c["accent"] if tid != "monolith" else c["accent"]
    (d / f"{t['kname']}.profile").write_text(f"""[Appearance]
ColorScheme={t['kname']}
Font={t['type']['mono']},{t['type']['termSize']}
LineSpacing={2 if tid == 'solace' else 1}
UseFontLineChararacters=true

[Cursor Options]
CursorShape={0 if tid in ('monolith', 'vanguard') else 1}
UseCustomCursorColor=true
CustomCursorColor={csv(cursor)}

[General]
Name=MARTIN OS {t['name']}
Parent=FALLBACK/
TerminalMargin={18 if tid == 'solace' else 14}
TerminalCenter=false

[Scrolling]
ScrollBarPosition=2

[Terminal Features]
BlinkingCursorEnabled=true
""")
    return d
