"""Read the OS palette for standalone QML clients, without rebuilding a theme."""
from functools import lru_cache
import json
import os
from pathlib import Path
import re


@lru_cache(maxsize=8)
def _read(path, stamp, size):
    colors = json.loads(Path(path).read_text()).get("c", {})
    return {key: value for key, value in colors.items()
            if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)}


def palette(path=None):
    path = Path(path) if path else Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home()/".config"))) / "martin/os/theme.json"
    try:
        stat = path.stat()
        return _read(str(path), stat.st_mtime_ns, stat.st_size)
    except (OSError, ValueError, AttributeError, TypeError):
        return {}
