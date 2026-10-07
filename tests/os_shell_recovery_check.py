#!/usr/bin/env python3
"""Verify that the shell supervisor terminates a socket-failure child promptly."""
import io
from pathlib import Path
import runpy
import sys
import time

root = Path(__file__).resolve().parents[1]
supervise = runpy.run_path(str(root / "os/bin/martin-shell-run"))["supervise"]
normal = io.StringIO()
assert supervise([sys.executable, "-c", 'print("Configuration Loaded")'], normal) == 0
assert "Configuration Loaded" in normal.getvalue()
failed = io.StringIO()
code = 'import time; print("QSocketNotifier: Invalid socket 139 and type Read, disabling...", flush=True); time.sleep(60)'
start = time.monotonic()
assert supervise([sys.executable, "-c", code], failed) == 1
assert time.monotonic() - start < 6
assert "recovering realm shell" in failed.getvalue()
assert supervise([sys.executable, "-c", "raise SystemExit(7)"], io.StringIO()) == 7
print("PASS normal exit, error propagation and immediate invalid-socket recovery")
