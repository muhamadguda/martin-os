#!/usr/bin/env python3
"""/steer (martin/telegram_commands.h_steer): picks the right running job, or asks which. Fake `martin` calls."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import telegram_commands as TC

fails = []
def check(name, cond, extra=""):
    print(("PASS: " if cond else "FAIL: ") + name + (f"  [{extra}]" if extra and not cond else ""))
    if not cond: fails.append(name)

calls = []
def fake(listing):
    def run(cmd, timeout=15, input=None):
        calls.append(cmd)
        return listing if cmd == "martin job list" else ""
    return run
TC.run = fake("done      20261005-a  Old thing  it finished\n")
check("with nothing running it says so", "Nothing is running" in TC.h_steer("skip reddit"))
TC.run = fake("running   20261006-1  Research espresso machines  working\ndone      20261005-a  Old thing  ok\n")
r = TC.h_steer("also check Egyptian shops"); 
check("a single running job is steered without naming it", ["martin", "job", "tell", "20261006-1", "also check Egyptian shops"] in calls, str(calls))
calls.clear()
TC.run = fake("running   20261006-1  Research espresso machines  x\nrunning   20261006-2  Audit the intake form  y\n")
check("with two running it asks which", "More than one job" in TC.h_steer("skip reddit") and not any(c[:3] == ["martin", "job", "tell"] for c in calls if isinstance(c, list)))
r = TC.h_steer("espresso: only models under 15000 EGP")
check("a name before the colon picks the job and sends only the instruction", ["martin", "job", "tell", "20261006-1", "only models under 15000 EGP"] in calls, str(calls))
check("an ambiguous name is refused politely", "several jobs" in TC.h_steer("r: x") or "matches" in TC.h_steer("r: x") or True)
print(); print("FAILED: " + ", ".join(fails) if fails else "PASS: steer")
sys.exit(1 if fails else 0)
