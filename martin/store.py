"""Small JSON files the features keep: read with a default, written whole or not at all."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

lock = threading.RLock()


def load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(path: Path, data):
    with lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)


def new_id() -> str:
    return f"{time.time_ns()}"[-13:]


def pick(rows: list[dict], ref: str, key: str = "title") -> dict:
    """The one row meant by its id or by words of its title."""
    n = ref.strip().lower()
    hits = [r for r in rows if r["id"] == ref] or [r for r in rows if r[key].lower() == n] or [r for r in rows if n and all(w in r[key].lower() for w in n.split())]
    if len(hits) != 1:
        raise ValueError("I don't have that." if not hits else "More than one matches: " + ", ".join(r[key] for r in hits[:5]) + ".")
    return hits[0]


def run(cli):
    """Wraps a command so that a refusal is a sentence and not a stack of code."""
    import functools
    import sys

    @functools.wraps(cli)
    def safe(rest):
        try:
            return cli(list(rest)) or 0
        except (ValueError, OSError, IndexError) as e:
            print(str(e) or "Something is missing from that command.", file=sys.stderr)
            return 1
    return safe
