"""Sound, USB drives and networks.

  martin sound list | use "<speakers or microphone>"            the default for everything
  martin sound app "<app>" "<speakers>"|default                 only this app plays there
  martin sound app "<app>" 40                                    its volume, in percent
  martin usb list | eject <letter or name>                       safe to pull out after it says so
  martin net list | use "<Wi-Fi name>"                           a network this PC already knows; passwords are never shown
  martin net when "<Wi-Fi name>" "<routine>"                     run a routine whenever this network is joined
"""
from __future__ import annotations

import ctypes
import json
import re
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

FILE = Path.home() / ".local/share/martin/networks.json"


# ---- sound ---------------------------------------------------------------------------------------------------------
def _audio():
    from pycaw.pycaw import AudioUtilities

    from martin import host
    host.com()
    return AudioUtilities


def sounds() -> list[dict]:
    """What is plugged in: {"id", "name", "kind": "speakers"|"microphone", "now"}"""
    A = _audio()
    now = set()
    for f in (A.GetSpeakers, A.GetMicrophone):
        try:
            d = f()
            now.add(d.id if hasattr(d, "id") else d.GetId())
        except Exception:                            # none of that kind
            pass
    return [{"id": d.id, "name": d.FriendlyName, "kind": "microphone" if d.id.startswith("{0.0.1.") else "speakers", "now": d.id in now} for d in A.GetAllDevices() if d.id and getattr(d.state, "name", "") == "Active"]


def _sound(name: str, kind: str = "") -> dict:
    n = name.lower().strip()
    hits = [d for d in sounds() if n and n in d["name"].lower() and (not kind or d["kind"] == kind)]
    hits = [d for d in hits if d["name"].lower() == n] or hits
    if len(hits) != 1:
        raise ValueError("Nothing by that name is plugged in: " + ", ".join(d["name"] for d in sounds()) + "." if not hits else "More than one matches: " + ", ".join(d["name"] for d in hits) + ".")
    return hits[0]


def use_sound(name: str) -> str:
    d = _sound(name)
    _audio().SetDefaultDevice(d["id"])
    return f"{d['name']} it is."


def app_sounds() -> list[dict]:
    out = {}
    for s in _audio().GetAllSessions():
        if s.Process:
            v = s.SimpleAudioVolume
            out.setdefault(s.Process.name().removesuffix(".exe"), {"pids": set(), "volume": round(v.GetMasterVolume() * 100), "mute": bool(v.GetMute())})["pids"].add(s.Process.pid)
    return [{"app": k, **v} for k, v in out.items()]


def _app(name: str) -> dict:
    hits = [a for a in app_sounds() if name.lower() in a["app"].lower()]
    if not hits:
        raise ValueError("That app isn't playing anything. Playing now: " + (", ".join(a["app"] for a in app_sounds()) or "nothing") + ".")
    return hits[0]


def app_volume(name: str, percent: int) -> str:
    a = _app(name)
    for s in _audio().GetAllSessions():
        if s.Process and s.Process.pid in a["pids"]:
            s.SimpleAudioVolume.SetMasterVolume(max(0, min(100, percent)) / 100, None)
    return f"{a['app']} is at {percent}%."


def _route(pid: int, device: str) -> int:
    """Windows' own per-app setting (the one in Settings > Sound > Volume mixer). It has no documented door, so this runs in a
    process of its own: if a Windows update moves the door, that process fails, not MARTIN."""
    ole = ctypes.OleDLL("combase")
    make, text = ole.WindowsCreateString, ctypes.c_void_p()
    make.argtypes = [wintypes.LPCWSTR, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p)]
    ole.RoInitialize(1)
    name = "Windows.Media.Internal.AudioPolicyConfig"
    make(name, len(name), ctypes.byref(text))
    iid = (ctypes.c_byte * 16).from_buffer_copy(bytes.fromhex("48463dab42e29f45b02f541c70306324"))
    factory = ctypes.c_void_p()
    ole.RoGetActivationFactory(text, ctypes.byref(iid), ctypes.byref(factory))
    table = ctypes.cast(ctypes.cast(factory, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    put = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(table[25])
    dev = ctypes.c_void_p()
    if device:
        full = "\\\\?\\SWD#MMDEVAPI#" + device + "#{e6327cad-dcec-4949-ae8a-991e976a79d2}"
        make(full, len(full), ctypes.byref(dev))
    for role in (0, 1):
        put(factory, pid, 0, role, dev)
    return 0


def route(name: str, speakers: str) -> str:
    a = _app(name)
    d = None if speakers.lower() in ("default", "off", "") else _sound(speakers, "speakers")
    for pid in a["pids"]:
        r = subprocess.run([sys.executable, "-m", "martin.devices", "route", str(pid), d["id"] if d else ""], capture_output=True, timeout=15, creationflags=0x08000000)
        if r.returncode:
            raise ValueError("This Windows didn't let me send one app elsewhere. It is in Settings, Sound, Volume mixer.")
    return f"{a['app']} plays on {d['name'] if d else 'the default speakers'}."


# ---- USB -----------------------------------------------------------------------------------------------------------------
def drives() -> list[dict]:
    """Removable drives and drives on USB: {"letter", "name", "size", "free", "disk"}"""
    from martin import host
    import win32com.client
    host.com()
    wmi, out = win32com.client.GetObject("winmgmts:"), []
    for disk in wmi.ExecQuery("SELECT * FROM Win32_DiskDrive WHERE InterfaceType='USB' OR MediaType LIKE 'Removable%'"):
        for part in disk.Associators_("Win32_DiskDriveToDiskPartition"):
            for v in part.Associators_("Win32_LogicalDiskToPartition"):
                out.append({"letter": v.DeviceID, "name": v.VolumeName or disk.Caption, "size": int(v.Size or 0), "free": int(v.FreeSpace or 0), "disk": disk.PNPDeviceID})
    return out


def eject(which: str) -> str:
    w = which.strip().rstrip(":\\").lower()
    hits = [d for d in drives() if d["letter"][0].lower() == w or len(w) > 1 and w in d["name"].lower()]
    if len({d["disk"] for d in hits}) != 1:
        raise ValueError("No USB drive like that is plugged in." if not hits else "More than one drive matches; say its letter.")
    cfg = ctypes.WinDLL("cfgmgr32")
    dev, up = wintypes.DWORD(), wintypes.DWORD()
    if cfg.CM_Locate_DevNodeW(ctypes.byref(dev), ctypes.c_wchar_p(hits[0]["disk"]), 0) or cfg.CM_Get_Parent(ctypes.byref(up), dev, 0):
        raise ValueError("Windows can't find this drive any more.")
    why, name = wintypes.DWORD(), ctypes.create_unicode_buffer(260)
    for _ in range(3):
        if not cfg.CM_Request_Device_EjectW(up, ctypes.byref(why), name, 260, 0) and not why.value:
            return f"{hits[0]['name']} can be pulled out."
        time.sleep(0.6)
    raise ValueError(f"{hits[0]['name']} is still in use" + (f" by {name.value}" if name.value else "") + ". Close what is open from it and try again.")


# ---- networks ---------------------------------------------------------------------------------------------------------------
def _netsh(*a) -> str:
    r = subprocess.run(["netsh", "wlan", *a], capture_output=True, text=True, encoding="oem" if sys.platform == "win32" else "utf-8", errors="replace", timeout=15, creationflags=0x08000000)
    return r.stdout


def wifi() -> str:
    """The name of the Wi-Fi this PC is on, or "". """
    m = re.search(r"^\s*(?:SSID)\s*:\s*(.+?)\s*$", _netsh("show", "interfaces"), re.M)
    return m[1] if m else ""


def known() -> list[str]:
    return list(dict.fromkeys(m.strip() for m in re.findall(r"^\s{4}\S.*?:\s(.+)$", _netsh("show", "profiles"), re.M)))


def use_net(name: str) -> str:
    hits = [k for k in known() if k.lower() == name.lower()] or [k for k in known() if name.lower() in k.lower()]
    if len(hits) != 1:
        raise ValueError("This PC doesn't know a network like that." if not hits else "More than one matches: " + ", ".join(hits) + ".")
    _netsh("connect", f"name={hits[0]}")
    for _ in range(20):
        time.sleep(0.5)
        if wifi() == hits[0]:
            return f"On {hits[0]}."
    raise ValueError(f"{hits[0]} didn't answer. It may be out of reach.")


def _rules() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def when(name: str, routine_: str) -> str:
    from martin import routine
    d = _rules()
    if routine_.lower() in ("off", "nothing", ""):
        d.pop(name, None)
    else:
        d[name] = routine.find(routine_)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return f"On {name}: {d[name]}." if name in d else f"Nothing happens on {name} any more."


_seen = {"net": None}


def tick(m):
    d = _rules()
    if not d:
        return
    now = wifi()
    before, _seen["net"] = _seen["net"], now
    if before is not None and now != before and now in d:
        from martin import routine
        routine.run(m, d[now])


# ---- MARTIN --------------------------------------------------------------------------------------------------------------------
def page(m):
    rows = []
    for d in sounds():
        rows.append({"id": "a:" + d["id"], "group": "Speakers" if d["kind"] == "speakers" else "Microphones", "glyph": "sound" if d["kind"] == "speakers" else "mic", "title": d["name"], "text": "In use" if d["now"] else "Plugged in",
                     "actions": [] if d["now"] else [{"id": "use", "label": "Use"}]})
    for a in app_sounds():
        rows.append({"id": "v:" + a["app"], "group": "Playing", "glyph": "app", "title": a["app"], "text": "Muted" if a["mute"] else f"{a['volume']}%", "meter": min(0.89, a["volume"] / 100), "actions": [{"id": "down", "label": "Less"}, {"id": "up", "label": "More"}]})
    for d in drives():
        gb = 1e9
        rows.append({"id": "u:" + d["letter"], "group": "USB drives", "glyph": "disk", "title": f"{d['name']} ({d['letter']})", "text": f"{d['free'] / gb:.1f} of {d['size'] / gb:.0f} GB free", "actions": [{"id": "eject", "label": "Eject"}]})
    now, rules = wifi(), _rules()
    for n in sorted(known(), key=lambda n: (n != now, n.lower()))[:12]:
        rows.append({"id": "n:" + n, "group": "Networks this PC knows", "glyph": "network", "title": n, "text": " · ".join(x for x in ("Connected" if n == now else "", f"runs {rules[n]}" if n in rules else "") if x) or "Known", "actions": [] if n == now else [{"id": "join", "label": "Join"}]})
    on = getattr(m, "cfg", {}).get("pause_music", True)
    rows.append({"id": "h:music", "group": "Music", "glyph": "sound", "title": "Pause music while MARTIN listens and speaks", "text": "On: it goes on when he is done" if on else "Off", "actions": [{"id": "off" if on else "on", "label": "Turn off" if on else "Turn on"}]})
    order = {"Speakers": 0, "Microphones": 1, "Playing": 2, "Music": 3, "USB drives": 4}
    rows.sort(key=lambda r: order.get(r["group"], 5))
    return {"title": "Sound, USB and networks", "glyph": "sound", "text": next((d["name"] for d in sounds() if d["now"] and d["kind"] == "speakers"), ""), "rows": rows}


def press(m, row, action):
    kind, _, key = row.partition(":")
    if kind == "h":
        from martin.daemon import save_setting
        m.cfg["pause_music"] = action == "on"
        save_setting("pause_music", action == "on")
        return "Music pauses while I listen and speak." if action == "on" else "Music keeps playing."
    if kind == "a":
        d = next((d for d in sounds() if d["id"] == key), None)
        if not d:
            raise ValueError("It isn't plugged in any more.")
        _audio().SetDefaultDevice(key)
        return f"{d['name']} it is."
    if kind == "v":
        return app_volume(key, max(0, min(100, _app(key)["volume"] + (10 if action == "up" else -10))))
    return eject(key) if kind == "u" else use_net(key)


def cli(rest):
    return _cli("sound", rest)


def cli_usb(rest):
    return _cli("usb", rest)


def cli_net(rest):
    return _cli("net", rest)


def _cli(what, rest):
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    try:
        if what == "sound" and act == "list":
            print("\n".join(f"{'*' if d['now'] else ' '} {d['kind']}: {d['name']}" for d in sounds()) + "\n" + "\n".join(f"  playing: {a['app']} at {a['volume']}%" for a in app_sounds()))
        elif what == "sound" and act == "use" and rest:
            print(use_sound(" ".join(rest)))
        elif what == "sound" and act == "app" and len(rest) > 1:
            print(app_volume(rest[0], int(rest[1].rstrip("%"))) if rest[1].rstrip("%").isdigit() else route(rest[0], " ".join(rest[1:])))
        elif what == "usb" and act == "list":
            print("\n".join(f"{d['letter']} {d['name']}: {d['free'] / 1e9:.1f} of {d['size'] / 1e9:.0f} GB free" for d in drives()) or "No USB drive is plugged in.")
        elif what == "usb" and act == "eject" and rest:
            print(eject(" ".join(rest)))
        elif what == "net" and act == "list":
            print(f"On: {wifi() or 'no Wi-Fi'}\nKnown: {', '.join(known())}")
        elif what == "net" and act == "use" and rest:
            print(use_net(" ".join(rest)))
        elif what == "net" and act == "when" and rest:
            print(when(rest[0], " ".join(rest[1:])))
        else:
            print(__doc__.strip())
            return 2
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__" and sys.argv[1:2] == ["route"]:
    sys.exit(_route(int(sys.argv[2]), sys.argv[3]))
