#!/usr/bin/env python3
"""Exercise picker opening, all keyboard previews and closing in disposable QA only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("runtime", type=Path)
parser.add_argument("cycles", type=int, nargs="?", default=40)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
runtime = args.runtime.resolve()
assert runtime.parent.parent == Path("/tmp") and runtime.parent.name.startswith("mqa-"), "Disposable QA runtime required"
assert 1 <= args.cycles <= 200
home = runtime.parent / "home"
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
           XDG_RUNTIME_DIR=str(runtime), MARTIN_OS_TEST="1", MARTIN_OS_SESSION="0")
env.pop("HYPRLAND_INSTANCE_SIGNATURE", None)

def run(command):
    return subprocess.check_output(command, env=env, text=True, timeout=4).strip()

instance = json.loads(run(["hyprctl", "instances", "-j"]))[0]
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance["instance"], WAYLAND_DISPLAY=instance["wl_socket"])

def ipc(verb):
    return run(["quickshell", "-p", str(root / "os/shell"), "ipc", "call", "shell", verb])

pid = json.loads(run(["quickshell", "list", "--all", "--json"]))[0]["pid"]
def rss():
    return int(next(line.split()[1] for line in Path(f"/proc/{pid}/status").read_text().splitlines() if line.startswith("VmRSS:")))

log_path=runtime.parent / "shell.log"
log_start=log_path.stat().st_size
samples = []
latencies = []
for index in range(args.cycles):
    start = time.monotonic()
    ipc("picker")
    assert json.loads(ipc("status"))["pickerOpen"], "Picker did not open"
    latencies.append(time.monotonic() - start)
    time.sleep(.15)
    initial = json.loads(ipc("pickerForm"))
    assert initial["imageCount"] == 2
    run(["wtype"] + [arg for _ in range(7) for arg in ("-k", "Right")])
    assert json.loads(ipc("pickerForm"))["selected"] == initial["selected"], "Seven previews must wrap to the initial realm"
    run(["wtype", "-k", "Escape"])
    assert not json.loads(ipc("status"))["pickerOpen"], "Escape did not close picker"
    time.sleep(.1)
    samples.append(rss())
    print(f"{index + 1}: open {latencies[-1]:.3f}s; RSS {samples[-1] / 1024:.1f} MiB", flush=True)
assert max(latencies) < 3, "Picker became unresponsive"
assert samples[-1] - samples[min(4, len(samples)-1)] < 64 * 1024, "Unbounded memory growth"
log = log_path.read_bytes()[log_start:].decode("utf-8",errors="replace")
assert "QSocketNotifier: Invalid socket" not in log, "Socket notifier failure"
assert "Failed to load configuration" not in log, "QML load failure"
print(f"PASS {args.cycles} picker opens, previews and Escape; bounded memory", flush=True)
