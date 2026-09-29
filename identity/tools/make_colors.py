#!/usr/bin/env python3
"""The colour scheme (colors/MartinOS.colors) is the source of truth; the Plasma Style
reads the same palette from its own `colors` file."""
import shutil
from pathlib import Path

ID = Path(__file__).resolve().parent.parent
shutil.copy(ID / "colors" / "MartinOS.colors", ID / "desktoptheme" / "MartinOS" / "colors")
print("colors ok")
