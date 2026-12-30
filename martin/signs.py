"""Who is using the microphone, camera, screen or location; what happened to this PC; and Windows' help for seeing and hearing.

  martin signs                                     in use now, and lately
  martin timeline [7]                               the last days: undo points, restore points, updates, crashes, programs added
  martin access list | magnifier|narrator|keyboard|captions|voice on|off     Windows' own accessibility tools
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

STORE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"
WATCHED = {"microphone": ("Microphone", "mic"), "webcam": ("Camera", "camera"), "graphicsCaptureProgrammatic": ("Screen", "screen"), "graphicsCaptureWithoutBorder": ("Screen", "screen"), "location": ("Location", "place")}
TOOLS = {"magnifier": ("Magnifier", "Magnify.exe", "Makes a part of the screen bigger"), "narrator": ("Narrator", "Narrator.exe", "Reads the screen aloud"), "keyboard": ("On-screen keyboard", "osk.exe", "Type with the pointer"),
         "captions": ("Live captions", "LiveCaptions.exe", "Words for everything this PC plays"), "voice": ("Voice access", "VoiceAccess.exe", "Control Windows by speaking")}


# ---- in use ----------------------------------------------------------------------------------------------------------
def users() -> list[dict]:
    """{"what", "glyph", "app", "from", "to"}; "to" is 0 while it goes on. From Windows' own record."""
    import winreg

    import psutil
    boot, out = psutil.boot_time(), []

    def keys(path):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError:
            return []

    def when(k, name):
        try:
            v = winreg.QueryValueEx(k, name)[0]
            return v / 1e7 - 11644473600 if v else 0
        except OSError:
            return None
    for cap, (what, glyph) in WATCHED.items():
        base = f"{STORE}\\{cap}"
        for path in [f"{base}\\{k}" for k in keys(base) if k != "NonPackaged"] + [f"{base}\\NonPackaged\\{k}" for k in keys(base + "\\NonPackaged")]:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                a, b = when(k, "LastUsedTimeStart"), when(k, "LastUsedTimeStop")
            if not a:
                continue
            name = path.rsplit("\\", 1)[-1]
            # Windows only knows the interpreter, and another Python program would look the same: so its name stays there
            own = name.replace("#", "\\").lower() in (sys.executable.lower(), str(getattr(sys, "_base_executable", "")).lower())
            name = "MARTIN (python)" if own else Path(name.replace("#", "\\")).stem if "#" in name else name.split("_")[0].split(".")[-1]
            out.append({"what": what, "glyph": glyph, "app": name, "from": a, "to": b or (0 if a > boot else a)})
    return sorted(out, key=lambda x: (x["to"] != 0, -max(x["from"], x["to"])))


# ---- what happened --------------------------------------------------------------------------------------------------------
def _ps(cmd: str, timeout=40) -> list[list[str]]:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=0x08000000)
    return [line.split("\t") for line in r.stdout.splitlines() if "\t" in line]


def _when(iso: str) -> float:
    try:
        return datetime.fromisoformat(iso[:19]).timestamp()
    except ValueError:
        return 0


_cache = {"at": 0.0, "days": 0, "rows": []}


def happened(days: int = 7) -> list[dict]:
    """{"at", "glyph", "title", "text", "undo"?}, newest first. Reading only."""
    if _cache["rows"] and _cache["days"] == days and time.time() - _cache["at"] < 600:
        rows = list(_cache["rows"])
    else:
        rows = _windows(days)
        _cache.update(at=time.time(), days=days, rows=rows)
        rows = list(rows)
    from martin import mission
    for c in mission._changes(None):
        rows.append({"at": c["at"], "glyph": "file", "title": f"MARTIN changed {c['count']} file{'s' if c['count'] != 1 else ''}", "text": ", ".join(c["files"][:3]), "undo": c["id"] if c["can_undo"] else ""})
    since = time.time() - days * 86400
    return sorted((r for r in rows if r["at"] > since), key=lambda r: -r["at"])


def _windows(days: int) -> list[dict]:
    rows = []
    d = f"(Get-Date).AddDays(-{days})"
    for at, i, msg in (x[:3] for x in _ps(f"Get-WinEvent -FilterHashtable @{{LogName='System';Id=41,6008,1074,19,20;StartTime={d}}} -MaxEvents 120 -EA SilentlyContinue | % {{ \"$($_.TimeCreated.ToString('s'))`t$($_.Id)`t$(($_.Message -split \"`n\")[0])\" }}") if len(x) > 2):
        t = {"41": ("warn", "Windows stopped without shutting down"), "6008": ("warn", "The last shutdown was unexpected"), "1074": ("refresh", "Restarted or shut down"), "19": ("download", "Update installed"), "20": ("warn", "An update failed")}.get(i)
        if t:
            rows.append({"at": _when(at), "glyph": t[0], "title": t[1], "text": msg.split(": ", 1)[-1][:160]})
    for at, name in (x[:2] for x in _ps("Get-ComputerRestorePoint -EA SilentlyContinue | % { \"$($_.ConvertToDateTime($_.CreationTime).ToString('s'))`t$($_.Description)\" }")):
        rows.append({"at": _when(at), "glyph": "clock", "title": "Restore point", "text": name})
    for at, name in (x[:2] for x in _ps(f"Get-WinEvent -FilterHashtable @{{LogName='Application';ProviderName='Application Error';StartTime={d}}} -MaxEvents 40 -EA SilentlyContinue | % {{ \"$($_.TimeCreated.ToString('s'))`t$($_.Properties[0].Value)\" }}")):
        rows.append({"at": _when(at), "glyph": "warn", "title": f"{name.removesuffix('.exe')} crashed", "text": ""})
    import winreg
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"), (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            with winreg.OpenKey(root, path) as k:
                names = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError:
            continue
        for n in names:
            try:
                with winreg.OpenKey(root, path + "\\" + n) as k:
                    day = datetime.strptime(winreg.QueryValueEx(k, "InstallDate")[0], "%Y%m%d") + timedelta(hours=12)
                    rows.append({"at": day.timestamp(), "glyph": "app", "title": f"{winreg.QueryValueEx(k, 'DisplayName')[0]} installed", "text": ""})
            except (OSError, ValueError):
                continue
    return rows


# ---- help for seeing and hearing ------------------------------------------------------------------------------------------
def running(tool: str) -> list:
    import psutil
    exe = TOOLS[tool][1].lower()
    return [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == exe]


def access(tool: str, on: bool) -> str:
    if tool not in TOOLS:
        raise ValueError("There is " + ", ".join(TOOLS) + ".")
    name, exe, _ = TOOLS[tool]
    now = running(tool)
    if on and not now:
        import os
        try:
            os.startfile(exe)
        except OSError:
            raise ValueError(f"This Windows has no {name}.")
    elif not on:
        for p in now:
            p.terminate()
    return f"{name} is {'on' if on else 'off'}."


# ---- MARTIN -----------------------------------------------------------------------------------------------------------------
def page(m):
    rows = []
    for u in users()[:14]:
        rows.append({"id": f"use:{u['what']}:{u['app']}", "group": "In use now" if not u["to"] else "Used lately", "glyph": u["glyph"], "title": f"{u['what']}: {u['app']}", "text": f"Since {datetime.fromtimestamp(u['from']):%H:%M}" if not u["to"] else "", "at": 0 if not u["to"] else u["to"],
                     "actions": [{"id": "settings", "label": "Settings"}] if not u["to"] else []})
    for k, (name, _, text) in TOOLS.items():
        rows.append({"id": "t:" + k, "group": "Seeing and hearing", "glyph": "eye", "title": name, "text": text, "on": bool(running(k))})
    for i, h in enumerate((_cache["rows"] and happened(_cache["days"]) or [])[:40]):
        rows.append({"id": f"h:{i}:{h.get('undo', '')}", "group": "What happened to this PC", "glyph": h["glyph"], "title": h["title"], "text": h["text"], "at": h["at"], "actions": [{"id": "undo", "label": "Undo", "sure": True}] if h.get("undo") else []})
    now = [u for u in users() if not u["to"]]
    return {"title": "Signs and timeline", "glyph": "eye", "text": ", ".join(f"{u['what']}: {u['app']}" for u in now) or "Nobody uses the microphone, camera or screen", "rows": rows}


def tick(m):
    if sys.platform == "win32" and time.time() - _cache["at"] > 6 * 3600:
        happened(7)


def press(m, row, action):
    kind, _, key = row.partition(":")
    if kind == "t":
        return access(key, not running(key))
    if kind == "use":
        import os
        os.startfile({"Microphone": "ms-settings:privacy-microphone", "Camera": "ms-settings:privacy-webcam", "Location": "ms-settings:privacy-location"}.get(key.split(":")[0], "ms-settings:privacy"))
        return ""
    from martin import checkpoints
    return checkpoints.describe(checkpoints.undo(key.split(":", 1)[1]))


def cli(rest):
    for u in users()[:20]:
        print(f"{u['what']:<11}{u['app']:<28}" + ("in use since " + f"{datetime.fromtimestamp(u['from']):%H:%M}" if not u["to"] else f"{datetime.fromtimestamp(u['to']):%Y-%m-%d %H:%M}"))
    return 0


def cli_timeline(rest):
    for h in happened(int(rest[0]) if rest and rest[0].isdigit() else 7):
        print(f"{datetime.fromtimestamp(h['at']):%m-%d %H:%M}  {h['title']}" + (f": {h['text']}" if h["text"] else ""))
    return 0


def cli_access(rest):
    try:
        if len(rest) == 2:
            print(access(rest[0], rest[1] == "on"))
        else:
            print("\n".join(f"{k:<10}{'on' if running(k) else 'off':<5}{v[2]}" for k, v in TOOLS.items()))
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0
