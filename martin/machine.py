"""The laptop's own health, for a machine that runs 24/7: free local senses, no model.

readings()  one cheap snapshot: temperature, memory and swap pressure, battery and power source, load,
            the busiest process, errors in the journal.
findings(r, hist)  what deserves an alert, given the snapshot and a little history (so it never fires on a
            blip): a hot CPU for two checks running, tight memory, a runaway process for three checks, running
            on battery (a power cut) and how low it is, an error storm in the journal.
report(r)   a plain-text card for the `/sys` chat command and the weekly report.

Used by heartbeat._sense_machine (every few minutes) and the Telegram commands.
"""

from __future__ import annotations

import glob
import os
import subprocess
import shutil
from pathlib import Path

from martin.host import WINDOWS

PS = ["ps", "-eo", "pid=,pcpu=,pmem=,comm=", "--sort=-pcpu"]
IGNORE_BUSY = {"ffmpeg", "codex", "claude", "node", "python", "python3", "cc1plus", "rustc", "cargo", "ld", "lld", "pacman",
               "makepkg", "qmlscene", "qml6", "chromium", "firefox", "plasmashell", "kwin_wayland", "Hyprland"}


def _read(path: str, default=""):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


def _num(path: str, default=None):
    try:
        return float(_read(path))
    except ValueError:
        return default


def readings() -> dict:
    if WINDOWS:
        return _windows_readings()
    r: dict = {}
    temps = [_num(p) for p in glob.glob("/sys/class/thermal/thermal_zone*/temp")]
    temps = [t / 1000.0 for t in temps if t and 10000 < t < 130000]
    r["temp_c"] = round(max(temps), 1) if temps else None
    mem = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        mem[k] = float(v.split()[0]) if v.split() else 0.0
    if mem.get("MemTotal"):
        r["mem_free_pct"] = round(100 * mem.get("MemAvailable", 0) / mem["MemTotal"], 1)
    if mem.get("SwapTotal"):
        r["swap_used_pct"] = round(100 * (1 - mem.get("SwapFree", 0) / mem["SwapTotal"]), 1)
    bat = next(iter(glob.glob("/sys/class/power_supply/BAT*")), None)
    if bat:
        r["battery_pct"] = _num(bat + "/capacity")
        r["battery_status"] = _read(bat + "/status")
        full = _num(bat + "/energy_full") or _num(bat + "/charge_full")
        design = _num(bat + "/energy_full_design") or _num(bat + "/charge_full_design")
        if full and design:
            r["battery_health_pct"] = round(100 * full / design, 1)
        r["charge_limit"] = _num(bat + "/charge_control_end_threshold")
    ac = [_read(p) for p in glob.glob("/sys/class/power_supply/A*/online")]
    r["on_ac"] = (any(x == "1" for x in ac) if ac else None)
    try:
        r["load1"] = float(_read("/proc/loadavg").split()[0])
    except (ValueError, IndexError):
        r["load1"] = None
    r["cores"] = os.cpu_count() or 1
    try:
        out = subprocess.run(PS, capture_output=True, text=True, timeout=4).stdout.splitlines()[:6]
        r["top"] = []
        for ln in out:
            parts = ln.split(None, 3)
            if len(parts) == 4:
                r["top"].append({"pid": int(parts[0]), "cpu": float(parts[1]), "mem": float(parts[2]), "name": parts[3]})
    except (OSError, subprocess.SubprocessError, ValueError):
        r["top"] = []
    try:
        out = subprocess.run(["journalctl", "-p", "err", "--since", "-1h", "-q", "--no-pager", "-o", "cat"],
                             capture_output=True, text=True, timeout=8).stdout
        r["journal_errors_1h"] = len(out.splitlines())
    except (OSError, subprocess.SubprocessError):
        r["journal_errors_1h"] = None
    r["uptime_h"] = round(float(_read("/proc/uptime", "0 0").split()[0]) / 3600, 1)
    return r


def _windows_readings() -> dict:
    """The same snapshot from Windows. It has no temperature to offer without a driver, and no load average:
    the processor's share of the last moment stands in, scaled to cores like a load is."""
    import time

    import psutil
    from martin.host import desktop
    mem, swap, bat = psutil.virtual_memory(), psutil.swap_memory(), psutil.sensors_battery()
    cores = os.cpu_count() or 1
    psutil.cpu_percent(None)
    r = {"temp_c": None, "mem_free_pct": round(100 * mem.available / mem.total, 1), "cores": cores,
         "swap_used_pct": round(swap.percent, 1) if swap.total else None,
         "on_ac": bat.power_plugged if bat else None, "top": desktop.busiest(),
         "load1": round(psutil.cpu_percent(None) / 100 * cores, 2),
         "uptime_h": round((time.time() - psutil.boot_time()) / 3600, 1)}
    if bat:
        r.update(battery_pct=bat.percent, battery_status=desktop.battery()["status"])
    errors = desktop.log_errors()
    r["journal_errors_1h"] = len(errors) if errors is not None else None
    return r


def findings(r: dict, hist: dict) -> list[dict]:
    """[{key, title, body, urgency, cool}]. `hist` is mutated: small counters across checks."""
    out = []
    t = r.get("temp_c")
    hist["hot"] = hist.get("hot", 0) + 1 if (t and t >= 88) else 0
    if hist["hot"] >= 2:
        urgent = t >= 96
        out.append({"key": "hot", "title": "The laptop is running hot", "body": f"{t:.0f} C. Close the lid's vents? Check for a runaway process.",
                    "urgency": "urgent" if urgent else "normal", "cool": 3600,
                    "actions": [{"label": "What's using it?", "request": "The laptop is hot. Show the top CPU processes and tell me what to stop."}]})
    mf, sw = r.get("mem_free_pct"), r.get("swap_used_pct")
    # Swap stays used long after the squeeze is over, so it only counts while memory is short too.
    if mf is not None and (mf < 7 or (mf < 20 and sw is not None and sw > 60)):
        out.append({"key": "mem", "title": "Memory is tight", "body": f"{mf:.0f}% free" + (f", swap {sw:.0f}% used" if sw is not None else "") + ".",
                    "urgency": "normal", "cool": 3 * 3600,
                    "actions": [{"label": "What's eating it?", "request": "Memory is tight. Show the top memory processes and tell me what is safe to close."}]})
    busy = next((p for p in r.get("top", []) if p["cpu"] >= 90 and p["name"] not in IGNORE_BUSY), None)
    name = busy["name"] if busy else None
    hist["busy_name"], hist["busy_n"] = name, (hist.get("busy_n", 0) + 1 if name and name == hist.get("busy_name") else (1 if name else 0))
    if name and hist["busy_n"] >= 3:
        out.append({"key": "busy:" + name, "title": f"{name} is hogging the CPU", "body": f"{busy['cpu']:.0f}% of a core for a while now.",
                    "urgency": "normal", "cool": 6 * 3600,
                    "actions": [{"label": "Look into it", "request": f"The process {name} (pid {busy['pid']}) has used a full core for 15 minutes. Check what it is and tell me whether to stop it. Don't kill anything."}]})
    pct = r.get("battery_pct")
    hist["battery_n"] = hist.get("battery_n", 0) + 1 if r.get("on_ac") is False else 0
    if hist["battery_n"] >= 2 and pct is not None:
        low = pct <= 20
        out.append({"key": "battery", "title": "Running on battery" + (" and getting low" if low else ""),
                    "body": f"{pct:.0f}% left. A power cut, or the charger came out?",
                    "urgency": "urgent" if low else "normal", "cool": 1800 if low else 3 * 3600})
    e = r.get("journal_errors_1h")
    if e is not None and e > 300:
        out.append({"key": "journal", "title": "The system log is full of errors", "body": f"{e} errors in the last hour.",
                    "urgency": "normal", "cool": 6 * 3600,
                    "actions": [{"label": "Find the cause", "request": "The system journal has an error storm. Find the most repeated errors in the last hour and what causes them."}]})
    return out


def report(r: dict) -> str:
    lines = []
    if r.get("temp_c") is not None:
        lines.append(f"Temp {r['temp_c']:.0f} C")
    if r.get("load1") is not None:
        lines.append(f"Load {r['load1']:.1f} on {r['cores']} cores")
    if r.get("mem_free_pct") is not None:
        lines.append(f"Memory {r['mem_free_pct']:.0f}% free" + (f", swap {r['swap_used_pct']:.0f}% used" if r.get("swap_used_pct") is not None else ""))
    if r.get("battery_pct") is not None:
        src = "plugged in" if r.get("on_ac") else ("on battery" if r.get("on_ac") is False else "")
        health = f", health {r['battery_health_pct']:.0f}%" if r.get("battery_health_pct") else ""
        limit = f", charge limit {r['charge_limit']:.0f}%" if r.get("charge_limit") else ""
        lines.append(f"Battery {r['battery_pct']:.0f}% {src}{health}{limit}".replace("  ", " "))
    try:
        u = shutil.disk_usage(Path.home())
        lines.append(f"Disk {100 * (1 - u.free / u.total):.0f}% used, {u.free // 2**30} GB free")
    except OSError:
        pass
    if r.get("uptime_h") is not None:
        d = r["uptime_h"] / 24
        lines.append(f"Up {d:.1f} days" if d >= 1 else f"Up {r['uptime_h']:.0f} h")
    if r.get("journal_errors_1h") is not None:
        lines.append(f"{r['journal_errors_1h']} log errors in the last hour")
    top = ", ".join(f"{p['name']} {p['cpu']:.0f}%" for p in r.get("top", [])[:3])
    if top:
        lines.append("Busiest: " + top)
    return "\n".join(lines)
