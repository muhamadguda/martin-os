#!/usr/bin/env python3
"""MARTIN OS Konsole scheme + profile: orb palette, semi-transparent blurred glass."""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "konsole"
OUT.mkdir(exist_ok=True)

# (normal, intense, faint)
PAL = {
    "Background": ("#070912", "#0a0d18", "#070912"),
    "Foreground": ("#e6ecff", "#ffffff", "#8f9ab4"),
    "Color0": ("#111626", "#2a3350", "#0b0f1c"),
    "Color1": ("#fb7185", "#fda4af", "#9f4a58"),
    "Color2": ("#34d399", "#6ee7b7", "#23876a"),
    "Color3": ("#fbbf24", "#fcd34d", "#9e7a1c"),
    "Color4": ("#60a5fa", "#93c5fd", "#3d6aa0"),
    "Color5": ("#a78bfa", "#c4b5fd", "#6b59a0"),
    "Color6": ("#22d3ee", "#67e8f9", "#168797"),
    "Color7": ("#c7cfe4", "#ffffff", "#7f86a0"),
}


def rgb(h):
    h = h.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


lines = ["[General]", "Description=MARTIN OS", "Opacity=0.82", "Blur=true", "Wallpaper=", ""]
for key, (n, i, f) in PAL.items():
    lines += [f"[{key}]", f"Color={rgb(n)}", ""]
    lines += [f"[{key}Intense]", f"Color={rgb(i)}", ""]
    lines += [f"[{key}Faint]", f"Color={rgb(f)}", ""]
(OUT / "MartinOS.colorscheme").write_text("\n".join(lines))

(OUT / "MartinOS.profile").write_text("""[Appearance]
ColorScheme=MartinOS
Font=JetBrainsMono Nerd Font,11
LineSpacing=1
UseFontLineChararacters=true

[Cursor Options]
CursorShape=1
UseCustomCursorColor=true
CustomCursorColor=34,211,238

[General]
Name=MARTIN OS
Parent=FALLBACK/
TerminalMargin=14
TerminalCenter=false

[Scrolling]
ScrollBarPosition=2

[Terminal Features]
BlinkingCursorEnabled=true
""")
print("konsole ok ->", OUT)
