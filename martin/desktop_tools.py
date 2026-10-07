"""Local Wayland clipboard events and screenshot capture for realm tools.

Clipboard history stays in the shell's memory. Reuse ClipWatch's secret filter;
never send copied text to the brain or write history to disk.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from martin.clipwatch import MAX, looks_secret


def clipboard_event(data, types, state="data"):
    if state != "data" or "x-kde-passwordManagerHint" in types:
        return None
    if not any(t.startswith("text/plain") for t in types.splitlines()):
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if len(text) > MAX or not text.strip() or looks_secret(text):
        return None
    return {"text": text, "ts": time.time()}


def capture(mode, directory=None):
    geometry = None
    if mode == "region":
        # slurp reads optional rectangle suggestions from stdin before opening.
        # A GUI process may keep its input pipe open forever; give it EOF explicitly.
        selection = subprocess.run(["slurp"], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True, timeout=90)
        if selection.returncode or not selection.stdout.strip():
            return {"cancelled": True}
        geometry = selection.stdout.strip()
        # Wait for the selector's layer to leave the compositor before capture.
        time.sleep(0.2)
    if directory is None:
        pictures = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True,
                                  text=True, timeout=5)
        base = Path(pictures.stdout.strip() or str(Path.home() / "Pictures"))
        if base == Path.home():
            base = Path.home() / "Pictures"
        directory = base / "Screenshots"
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (time.strftime("MARTIN-%Y%m%d-%H%M%S-") + str(time.time_ns() % 1000000000) + ".png")
    command = ["grim"] + (["-g", geometry] if geometry else []) + [str(target)]
    try:
        subprocess.run(command, capture_output=True, check=True, timeout=15)
    except subprocess.CalledProcessError:
        target.unlink(missing_ok=True)
        raise RuntimeError("Screenshot failed. Try again.") from None
    return {"path": str(target)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["watch", "emit", "fullscreen", "region"])
    parser.add_argument("--directory")
    args = parser.parse_args()
    try:
        if args.action == "watch":
            # wl-paste feeds each event to the same filter used by clipboard awareness.
            os.execvp("wl-paste", ["wl-paste", "--watch", sys.executable, "-m", "martin.desktop_tools", "emit"])
        if args.action == "emit":
            types = subprocess.run(["wl-paste", "--list-types"], capture_output=True,
                                   text=True, timeout=2).stdout
            event = clipboard_event(sys.stdin.buffer.read(MAX * 4 + 1), types,
                                    os.environ.get("CLIPBOARD_STATE", "data"))
            if event:
                print(json.dumps(event), flush=True)
            return 0
        print(json.dumps(capture(args.action, args.directory)), flush=True)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error)}), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
