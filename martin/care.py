"""The health of this PC: what is wrong, what is about to be, and how to put it right.

  martin repair look                 checks Windows, drivers, startup, disks, battery, updates (a minute or so)
  martin repair startup              what starts with Windows, and what it costs
  martin repair startup off|on "<name>"        reversible: the entry is only switched off, as Task Manager does
  martin repair fix files|image|device "<name>"|update|network       asks first; says what it did

files: Windows checks and repairs its own files (sfc). image: repairs the store they come from (DISM; may take 20 minutes and
download from Microsoft). device: restarts one device. update: restarts the update service. network: forgets old addresses.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

FILE = Path.home() / ".local/share/martin/care.json"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
RUNS = [("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run", "Run"), ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Run", "Run"), ("HKLM", r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32")]


def _read() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(FILE)


def ps(cmd: str, timeout=60):
    """PowerShell's answer as data: a list of dicts; [] when there is none."""
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8;$ErrorActionPreference='SilentlyContinue';@(" + cmd + ") | ConvertTo-Json -Compress -Depth 3"
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", full], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=0x08000000)
        d = json.loads(r.stdout or "[]")
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return []
    return d if isinstance(d, list) else [d]


# ---- looking ------------------------------------------------------------------------------------------------------
def finding(key, level, title, text, fix="") -> dict:
    """level: bad (act now), soon (it will cause trouble), note"""
    return {"key": key, "level": level, "title": title, "text": text, "fix": fix}


def disks() -> list[dict]:
    out = []
    for d in ps("Get-PhysicalDisk | % { $r=$_|Get-StorageReliabilityCounter; [pscustomobject]@{name=$_.FriendlyName;kind=\"$($_.MediaType)\";health=\"$($_.HealthStatus)\";wear=$r.Wear;temp=$r.Temperature;errors=$r.ReadErrorsUncorrected;hours=$r.PowerOnHours} }"):
        if d.get("health") not in ("Healthy", None, ""):
            out.append(finding("disk:" + d["name"], "bad", f"The disk {d['name']} reports trouble", f"Windows calls it {d['health'].lower()}. Back up now, before anything else.", ""))
        elif (d.get("wear") or 0) >= 85:
            out.append(finding("disk:" + d["name"], "soon", f"The disk {d['name']} is nearly worn out", f"{d['wear']}% of its life is used. Plan a new one and keep a backup."))
        elif (d.get("errors") or 0) > 0:
            out.append(finding("disk:" + d["name"], "soon", f"The disk {d['name']} couldn't read some data", f"{d['errors']} errors it couldn't correct. Keep a backup."))
        elif (d.get("temp") or 0) >= 65:
            out.append(finding("disk:" + d["name"], "soon", f"The disk {d['name']} is hot", f"{d['temp']} °C."))
    n = len(ps("Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='disk','Ntfs','storahci','stornvme';Level=1,2,3;StartTime=(Get-Date).AddDays(-7)} -MaxEvents 50 | select Id"))
    if n >= 5:
        out.append(finding("disk-events", "soon", "Windows had trouble with a disk this week", f"{n} entries in its log. Check the cable or port of outside drives, and keep a backup."))
    return out


def space(history: list) -> list[dict]:
    """Too full, or going to be: from how fast it filled up lately."""
    import shutil
    u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    free = u.free / 1e9
    if free < 15:
        return [finding("space", "bad", f"Only {free:.0f} GB are free", "Windows needs room to update and to work.", "tidy")]
    old = next((h for h in history if time.time() - h[0] > 5 * 86400), None)
    if old:
        days = (time.time() - old[0]) / 86400
        rate = (old[1] - free) / days
        if rate > 0.5 and free / rate < 30:
            return [finding("space", "soon", f"The disk is full in about {free / rate:.0f} days", f"It lost {rate:.1f} GB a day lately; {free:.0f} GB are free.", "tidy")]
    return []


def battery() -> list[dict]:
    full = ps("Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity | select FullChargedCapacity")
    new = ps("Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData | select DesignedCapacity")
    try:
        k = full[0]["FullChargedCapacity"] / new[0]["DesignedCapacity"]
    except (IndexError, KeyError, TypeError, ZeroDivisionError):
        return []
    return [finding("battery", "soon" if k > 0.4 else "bad", f"The battery holds {k:.0%} of what it did when new", "A new one would bring back its running time." + (" It may switch off without warning; save often." if k <= 0.4 else ""))] if k < 0.6 else []


PROBLEMS = {1: "it isn't set up right", 10: "it can't start", 12: "it gets no room", 14: "it needs a restart", 18: "its driver has to be installed again", 28: "it has no driver", 31: "its driver doesn't load", 39: "its driver is damaged", 43: "it reported a fault", 52: "its driver isn't signed"}


def drivers() -> list[dict]:
    groups: dict[int, list] = {}
    for d in ps("Get-PnpDevice -PresentOnly | ? { $_.Status -eq 'Error' } | select FriendlyName,InstanceId,@{n='code';e={[int]$_.Problem}}"):
        groups.setdefault(d.get("code") or 0, []).append(d)
    out = []
    for code, ds in groups.items():
        why = PROBLEMS.get(code, f"Windows gives it code {code}")
        names = [d["FriendlyName"] for d in ds if d.get("FriendlyName")]
        if len(ds) == 1:
            out.append(finding("device:" + ds[0]["InstanceId"], "soon", f"{names[0] if names else 'A device'} doesn't work", f"{why[0].upper()}{why[1:]}.", "" if code == 28 else "device"))
        else:
            out.append(finding(f"devices:{code}", "note" if code == 28 else "soon", f"{len(ds)} devices don't work", f"For each, {why}" + (f": {', '.join(names[:3])}" if names else "") + "." + (" The PC maker's site or Windows Update, optional updates, has them." if code == 28 else "")))
    return out


def updates() -> list[dict]:
    bad = ps("Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-WindowsUpdateClient';Id=20;StartTime=(Get-Date).AddDays(-14)} -MaxEvents 30 | select @{n='m';e={$_.Message}}")
    names: dict[str, int] = {}
    for b in bad:
        name = str(b.get("m", "")).split(": ")[-1].strip().rstrip(".")[:90]
        names[name] = names.get(name, 0) + 1
    return [finding("update:" + n[:40], "soon", "An update keeps failing", f"{n}, {c} times in two weeks.", "update") for n, c in names.items() if c >= 2]


def crashes() -> list[dict]:
    out, seen = [], {}
    for e in ps("Get-WinEvent -FilterHashtable @{LogName='Application';ProviderName='Application Error';StartTime=(Get-Date).AddDays(-7)} -MaxEvents 100 | select @{n='a';e={$_.Properties[0].Value}}"):
        seen[e.get("a")] = seen.get(e.get("a"), 0) + 1
    for a, n in seen.items():
        if a and n >= 5:
            out.append(finding("crash:" + a, "note", f"{a.removesuffix('.exe')} crashed {n} times this week", "An update or a fresh install of it often helps."))
    n = len(ps("Get-WinEvent -FilterHashtable @{LogName='System';Id=41;ProviderName='Microsoft-Windows-Kernel-Power';StartTime=(Get-Date).AddDays(-14)} | select Id"))
    if n >= 2:
        out.append(finding("power", "soon", f"The PC went off {n} times without shutting down", "In two weeks. That can be the battery, the charger, heat or a driver."))
    return out


def boot() -> list[dict]:
    e = ps("Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Diagnostics-Performance/Operational';Id=100} -MaxEvents 3 | % { ([xml]$_.ToXml()).Event.EventData.Data | ? Name -eq 'BootTime' | select @{n='ms';e={$_.'#text'}} }")
    try:
        s = sorted(int(x["ms"]) for x in e)[len(e) // 2] / 1000
    except (KeyError, ValueError, IndexError, TypeError):
        return []
    on = [x for x in startup() if x["on"]]
    return [finding("boot", "note", f"Starting takes about {s:.0f} seconds", f"{len(on)} programs start with Windows: {', '.join(x['name'] for x in on[:6])}.", "startup")] if s > 60 else []


def look_all() -> list[dict]:
    """Everything, at the same time; one that fails is left out."""
    from concurrent.futures import ThreadPoolExecutor
    d = _read()
    out = []
    with ThreadPoolExecutor(3) as pool:
        for job in [pool.submit(f) for f in (disks, battery, drivers, updates, crashes, boot, lambda: space(d.get("space", [])))]:
            try:
                out += job.result()
            except Exception as e:
                print("care:", repr(e), flush=True)
    out.sort(key=lambda f: ("bad", "soon", "note").index(f["level"]))
    d = _read()
    d.update(found=out, looked=time.time())
    _save(d)
    return out


# ---- what starts with Windows ------------------------------------------------------------------------------------------
def _reg(root):
    import winreg
    return {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}[root]


def startup() -> list[dict]:
    """{"name", "command", "on", "at": (root, key of StartupApproved, value name)}"""
    import winreg
    out = []

    def state(root, part, name):
        try:
            with winreg.OpenKey(_reg(root), f"{APPROVED}\\{part}") as k:
                return not winreg.QueryValueEx(k, name)[0][0] & 1
        except OSError:
            return True
    for root, path, part in RUNS:
        try:
            with winreg.OpenKey(_reg(root), path) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    n, v, _ = winreg.EnumValue(k, i)
                    if n:
                        out.append({"name": n, "command": str(v), "on": state(root, part, n), "at": [root, part, n]})
        except OSError:
            continue
    for root, folder in (("HKCU", Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs/Startup"), ("HKLM", Path(os.environ.get("ProgramData", "")) / "Microsoft/Windows/Start Menu/Programs/StartUp")):
        for f in folder.glob("*.*") if folder.is_dir() else []:
            if f.name.lower() != "desktop.ini":
                out.append({"name": f.stem, "command": str(f), "on": state(root, "StartupFolder", f.name), "at": [root, "StartupFolder", f.name]})
    return out


def set_startup(name: str, on: bool) -> str:
    """Switched the way Task Manager does it, so it can be switched back there too."""
    import winreg
    hits = [s for s in startup() if s["name"].lower() == name.lower()] or [s for s in startup() if name.lower() in s["name"].lower()]
    if len(hits) != 1:
        raise ValueError("Nothing like that starts with Windows." if not hits else "More than one matches: " + ", ".join(s["name"] for s in hits) + ".")
    s = hits[0]
    if not on and "securityhealth" in f"{s['name']} {s['command']}".lower():
        raise ValueError("That belongs to Windows Security. I leave it on.")
    root, part, n = s["at"]
    with winreg.CreateKeyEx(_reg(root), f"{APPROVED}\\{part}", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, n, 0, winreg.REG_BINARY, bytes([2 if on else 3]) + bytes(11))
    from martin import changes
    changes.note("startup", s["name"], {"on": s["on"]}, {"on": on})
    return f"{s['name']} {'starts with Windows again' if on else 'no longer starts with Windows'}."


# ---- putting right --------------------------------------------------------------------------------------------------------
def fix(what: str, name: str = "") -> str:
    """Only after the user's yes: every `martin repair fix` is a question at the gate; a press in mission control takes two."""
    run = lambda *a, t=1800: subprocess.run(a, capture_output=True, text=True, encoding="utf-16-le" if a[0] == "sfc" else "oem", errors="replace", timeout=t, creationflags=0x08000000)
    if what == "files":
        r = run("sfc", "/scannow")
        last = [x.strip() for x in r.stdout.replace("\0", "").splitlines() if len(x.strip()) > 20]
        return next((x for x in reversed(last) if "Windows Resource" in x), last[-1] if last else "Windows didn't answer. It may need administrator rights.")
    if what == "image":
        r = run("DISM", "/Online", "/Cleanup-Image", "/RestoreHealth", t=3600)
        return "The Windows image is in order." if r.returncode == 0 else "Windows couldn't repair its image: " + (r.stdout.strip().splitlines() or ["no reason given"])[-1]
    if what == "device":
        dev = [d for d in ps("Get-PnpDevice -PresentOnly | ? { $_.Status -eq 'Error' } | select FriendlyName,InstanceId") if name.lower() in f"{d.get('FriendlyName')} {d.get('InstanceId')}".lower()]
        if len(dev) != 1:
            raise ValueError("Say which device: " + ", ".join(str(d.get("FriendlyName")) for d in dev) + "." if dev else "No broken device like that.")
        r = run("pnputil", "/restart-device", dev[0]["InstanceId"], t=60)
        return f"Restarted {dev[0]['FriendlyName']}." if r.returncode in (0, 3010) else f"Windows couldn't restart it (code {r.returncode})."
    if what == "update":
        r = run("powershell", "-NoProfile", "-Command", "Restart-Service wuauserv -Force -ErrorAction Stop; UsoClient StartScan", t=120)
        return "The update service was restarted and looks for updates again." if r.returncode == 0 else "Windows didn't allow it. It needs administrator rights."
    if what == "network":
        run("ipconfig", "/flushdns", t=30)
        return "Old addresses are forgotten."
    raise ValueError("There is files, image, device, update and network.")


# ---- MARTIN ------------------------------------------------------------------------------------------------------------------
_busy = {"what": ""}


def tick(m):
    from martin import host
    """Once a day, when nobody waits for the PC; what is bad or will be is said once a week at most."""
    if sys.platform != "win32":
        return
    d = _read()
    if time.time() - d.get("measured", 0) > 20 * 3600:
        import shutil
        d["space"] = ([[time.time(), shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").free / 1e9]] + d.get("space", []))[:40]
        d["space"].sort()
        d["measured"] = time.time()
        _save(d)
    if time.time() - d.get("looked", 0) > 24 * 3600 and (not d.get("looked") or host.idle() > 300 or time.time() - d.get("looked", 0) > 40 * 3600):
        for f in look_all():
            if f["level"] != "note":
                m.heartbeat.alert("care:" + f["key"], f["title"], f["text"], urgency="normal" if f["level"] == "bad" else "low", cool=7 * 86400, speak=f"{f['title']}. {f['text']}" if f["level"] == "bad" else None,
                                  actions=[{"label": "Look into it", "request": f"Look into this problem of the PC and tell me the best way to put it right, then ask before doing it: {f['title']}. {f['text']}"}])


def page(m):
    d, rows = _read(), []
    if _busy["what"]:
        rows.append({"id": "busy", "group": "Health", "glyph": "refresh", "title": _busy["what"], "text": "This can take a while"})
    rows.append({"id": "look", "group": "Health", "glyph": "check" if not d.get("found") else "warn", "title": "All is well" if d.get("looked") and not d.get("found") else f"{len(d.get('found', []))} things to know" if d.get("found") else "Not checked yet", "text": "", "at": d.get("looked", 0), "actions": [{"id": "look", "label": "Check now"}]})
    for f in d.get("found", []):
        acts = {"tidy": [], "startup": [], "": []}.get(f["fix"], [{"id": f"fix:{f['fix']}", "label": "Repair", "sure": True}])
        rows.append({"id": "f:" + f["key"], "group": "Health", "glyph": "warn", "title": f["title"], "text": f["text"], "actions": acts})
    for k, t, s in (("files", "Repair Windows' own files", "Takes about ten minutes"), ("image", "Repair the Windows image", "Up to 20 minutes, may download from Microsoft"), ("network", "Forget old network addresses", "When a site can't be found")):
        rows.append({"id": "r:" + k, "group": "Repairs", "glyph": "refresh", "title": t, "text": s, "actions": [{"id": f"fix:{k}", "label": "Run", "sure": True}]})
    for s in startup():
        rows.append({"id": "s:" + s["name"], "group": "Starts with Windows", "glyph": "play", "title": s["name"], "text": s["command"][:110], "on": s["on"]})
    return {"title": "Health of this PC", "glyph": "shield", "text": f"{len(d['found'])} things to know" if d.get("found") else "All is well" if d.get("looked") else "", "rows": rows}


def _behind(m, words, f):
    if _busy["what"]:
        raise ValueError(f"One thing after the other: {_busy['what'].lower()}.")

    def go():
        _busy["what"] = words
        try:
            said = f()
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            said = str(e)
        finally:
            _busy["what"] = ""
        m.log({"event": "repair", "what": words, "said": said[:200]})
        m.heartbeat.alert(f"repair:{time.time_ns()}", words, said, speak=said)
    threading.Thread(target=go, daemon=True, name="repair").start()
    return "I'm on it and tell you when it's done."


def press(m, row, action):
    kind, _, key = row.partition(":")
    if action == "look":
        return _behind(m, "Checking this PC", lambda: f"{len(x)} things to know." if (x := look_all()) else "All is well.")
    if kind == "s":
        return set_startup(key, not next(s["on"] for s in startup() if s["name"] == key))
    if action.startswith("fix:"):
        what = action[4:]
        return _behind(m, {"files": "Repairing Windows' files", "image": "Repairing the Windows image", "device": "Restarting the device", "update": "Restarting updates", "network": "Forgetting old addresses"}[what], lambda: fix(what, key.removeprefix("device:")))
    raise ValueError("This row is gone.")


def cli(rest):
    act, rest = (rest[0] if rest else ""), list(rest[1:])
    try:
        if act == "look":
            for f in look_all():
                print(f"[{f['level']}] {f['title']}: {f['text']}" + (f" (martin repair fix {f['fix']})" if f["fix"] in ("device", "update") else ""))
            print("Checked: disks, space, battery, drivers, updates, crashes, start time." if _read().get("found") else "All is well: disks, space, battery, drivers, updates, crashes, start time.")
        elif act == "startup" and len(rest) > 1 and rest[0] in ("on", "off"):
            print(set_startup(" ".join(rest[1:]), rest[0] == "on"))
        elif act == "startup":
            print("\n".join(f"{'on ' if s['on'] else 'off'} {s['name']}: {s['command'][:100]}" for s in startup()))
        elif act == "fix" and rest:
            print(fix(rest[0], " ".join(rest[1:])))
        else:
            print(__doc__.strip())
            return 2
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        print(e, file=sys.stderr)
        return 1
    return 0
