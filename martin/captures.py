"""Pictures and films of the screen, with their history.

  martin capture screen|window [--in 5]     a picture, on the clipboard and in Pictures/Screenshots
  martin capture area                        choose a part yourself
  martin capture film                        record a part of the screen (Windows' own recorder; you start and stop it)
  martin capture text                        the words on the window in front, on the clipboard
  martin capture list

Pictures keep out apps your limits close to him and password managers. Nothing leaves this PC.
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime
from pathlib import Path

PICTURES = Path.home() / "Pictures/Screenshots"
FILMS = (Path.home() / "Videos/Screen Recordings", Path.home() / "Videos/Captures")


def take(what: str, delay: float = 0) -> str:
    from PIL import ImageGrab
    from martin import guardrails, uia
    from martin.windowing import pixels
    time.sleep(min(60, max(0, delay)))
    with pixels():
        ws = [w for w in uia.windows() if not w["min"]]
        w = uia.front() if what == "window" else None
        if what == "window" and not w:
            raise ValueError("No window is in front.")
        for x in [w] if w else ws:
            if uia.SECRET_APPS.search(f"{x['exe']} {x['app']}"):
                raise ValueError(f"{x['app']} keeps passwords and is open, so I take no picture.")
            try:
                guardrails.app(x["exe"], f"{x['app']} {x['title']}", changes=False)
            except PermissionError as e:
                raise ValueError(str(e))
        im = ImageGrab.grab(uia.bounds(w) if w else None, all_screens=True)
    PICTURES.mkdir(parents=True, exist_ok=True)
    f = PICTURES / f"{(w['app'] if w else 'Screen')} {datetime.now():%Y-%m-%d %H.%M.%S}.png"
    im.save(f)
    _to_clipboard(im)
    return f"Saved as {f.name}, and on the clipboard."


def _to_clipboard(im):
    import io

    import win32clipboard as C
    b = io.BytesIO()
    im.convert("RGB").save(b, "BMP")
    for _ in range(10):
        try:
            C.OpenClipboard()
            break
        except Exception:                            # another program has it right now
            time.sleep(0.05)
    else:
        return
    try:
        C.EmptyClipboard()
        C.SetClipboardData(C.CF_DIB, b.getvalue()[14:])
    finally:
        C.CloseClipboard()


def words() -> str:
    from martin import host, uia
    w = uia.front()
    if not w or uia.SECRET_APPS.search(f"{w['exe']} {w['app']}") or w["hidden"]:
        raise ValueError("There is nothing here I may read.")
    uia.limited(w)
    text = uia.read(w, None)
    host.copy_text(text)
    return f"{len(text.split())} words from {w['app']} are on the clipboard."


def history(n: int = 40) -> list[dict]:
    out = []
    for d in (PICTURES, *FILMS):
        if d.is_dir():
            out += [{"path": str(f), "name": f.stem, "at": f.stat().st_mtime, "film": f.suffix.lower() in (".mp4", ".mkv")} for f in d.iterdir() if f.suffix.lower() in (".png", ".jpg", ".mp4", ".mkv")]
    return sorted(out, key=lambda x: -x["at"])[:n]


def page(m):
    rows = [{"id": "do:" + k, "group": "New", "glyph": g, "title": t, "text": s, "actions": [{"id": "go", "label": "Go"}]} for k, g, t, s in
            (("screen", "screen", "The whole screen", "In three seconds, so that this panel can go away"), ("window", "window", "One window", "The one in front in three seconds"),
             ("area", "camera", "A part of it", "You draw the frame"), ("film", "play", "Record", "Windows' own recorder"), ("text", "text", "The words in a window", "To the clipboard"))]
    rows += [{"id": "f:" + h["path"], "group": "Before", "glyph": "play" if h["film"] else "camera", "title": h["name"], "text": "Film" if h["film"] else "Picture", "at": h["at"],
              "actions": [{"id": "open", "label": "Open"}, {"id": "folder", "label": "Folder"}]} for h in history()]
    return {"title": "Pictures and films", "glyph": "camera", "text": f"{len(history(999))} so far" if history(1) else "", "rows": rows}


def do(what: str, delay: float = 0) -> str:
    if what in ("screen", "window"):
        return take(what, delay)
    if what == "text":
        time.sleep(delay)
        return words()
    if what in ("area", "film"):
        os.startfile("ms-screenclip:?source=MARTIN" + ("&type=recording" if what == "film" else ""))
        return ""
    raise ValueError("There is screen, window, area, film and text.")


def press(m, row, action):
    kind, _, key = row.partition(":")
    if kind == "do":
        if key in ("area", "film"):
            return do(key)
        import threading

        def later():
            try:
                said = do(key, 3)
            except (ValueError, SystemExit, OSError) as e:
                said = str(e)
            m.notice("capture", "Picture" if key != "text" else "Words", said, ttl=5)
        threading.Thread(target=later, daemon=True).start()
        return "In three seconds."
    p = Path(key)
    if not p.exists():
        raise ValueError("That file is gone.")
    from martin import host
    host.open_target(str(p if action == "open" else p.parent))
    return ""


def cli(rest):
    from martin.notes import _opt
    rest = list(rest)
    delay = float(_opt(rest, "--in") or 0)
    if not rest:
        print(__doc__.strip())
        return 2
    try:
        print("\n".join(f"{datetime.fromtimestamp(h['at']):%Y-%m-%d %H:%M}  {h['path']}" for h in history()) or "None yet." if rest[0] == "list" else do(rest[0], delay))
    except (ValueError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
