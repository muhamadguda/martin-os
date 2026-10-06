#!/usr/bin/env python3
"""Natural phrasing -> local command (martin/commandmatch.py): paraphrases that must route, look-alikes that must not.
  PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/commandmatch_check.py [-v]
A wrong match runs a read-only command (cheap, harmless) but wastes the user's question, and a miss only costs a model
call, so the negatives matter most: every one of them must return None."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import commandmatch as CM

POS = {
    "battery": ["how's my battery doing", "what's the battery at", "is my laptop charging right now", "tell me the battery percentage", "كام نسبة البطارية"],
    "temp": ["is my laptop overheating", "how warm is the cpu", "what's the cpu temperature right now", "are my fans working"],
    "mem": ["how much ram do I have free", "is the memory almost full", "check my memory usage"],
    "disk": ["how much space is left on my disk", "is my storage almost full", "how much free disk do I have"],
    "top": ["what's eating my cpu", "which process is using the most resources", "why is my computer so laggy", "what's slowing the laptop down"],
    "net": ["is the wifi connected", "am I connected to the internet", "check if the internet is working", "هل النت شغال"],
    "sys": ["how's the laptop doing", "give me a system health check", "is the computer okay"],
    "uptime": ["how long has the computer been running", "what's the uptime"],
    "jobs": ["what background jobs are running", "are you working on anything right now", "how are the tasks going"],
    "watches": ["what are you watching for me", "which watches do I have"],
    "todos": ["what's on my todo list", "show me my to-do list"],
    "reminders": ["do I have any reminders", "what reminders are pending"],
    "ci": ["did the ci pass", "is the build green", "are the tests passing on main"],
    "prs": ["do I have any open pull requests", "any prs waiting on me"],
    "nowplaying": ["what song is playing", "what am I listening to right now"],
    "services": ["did any services fail", "is anything broken on the system"],
    "schedule": ["what's my schedule", "when does my shift start"],
    "ip": ["what's my ip address"],
    "notes": ["show me my notes", "what notes do I have saved"],
}
NEG = [
    "how hot is the sun", "what's the temperature in Cairo", "what's the weather today", "what's the capital of France",
    "how much does a one terabyte ssd cost", "what's the best battery for a drone", "what is a pull request", "how do I check memory usage in linux",
    "explain how wifi works", "open firefox", "play some jazz", "turn the volume up", "what time is it", "what's the speed of light",
    "tell me about the internet", "how long does a flight to Dubai take", "how much space is there between planets",
    "what's using so much electricity in Egypt", "write a function that checks the battery level", "who built the first computer",
    "what is the best way to cool a gaming laptop", "should I buy a new laptop", "how do I free up disk space on linux", "remind me to call mom at six",
    "add milk to my shopping list", "what's the build quality of the iphone like", "how many tasks can a human multitask", "is my idea good",
    "what's the status of the war", "what's my favourite song", "what do you think about electric cars", "how do batteries work",
    "what's a good cpu for gaming", "how's it going", "what are you thinking about", "good morning", "thanks", "what's up",
    "battery acid is dangerous", "my memory is bad", "the network of friends I have", "ram raid in the city", "ip man was a great movie",
    "top gun was a good film", "my notes on the meeting say we should call", "any errors in this sentence", "is the internet down in Cairo today",
    "what's playing at the cinema tonight", "how's the build quality of that car", "what's the system of government in Egypt",
    "is the main road closed", "what's the load capacity of a bridge", "are the tests hard this year", "how's the disk jockey doing",
    "my schedule is packed, any advice", "show me my notes on python", "list the watches under 100 dollars", "what services does Vercel offer",
    "any pull requests I should write about", "what are you doing later tonight", "are you busy tomorrow",
    "how's your day", "who is the best football player", "what can you do for me", "show me how to deploy to vercel", "check the news",
]
verbose = "-v" in sys.argv
t0 = time.time(); CM._ready(); print(f"index ready in {time.time() - t0:.1f}s ({len(CM._state['names'])} example phrasings)")
fails, hits, total = [], 0, 0
lat = []
for cmd, texts in POS.items():
    for t in texts:
        total += 1
        s = time.perf_counter(); r = CM.match(t); lat.append((time.perf_counter() - s) * 1000)
        ok = r is not None and r[0] == cmd
        hits += ok
        if verbose or not ok:
            print(("  ok   " if ok else "  MISS ") + f"{t!r:48} -> {r}")
print(f"routed {hits}/{total} paraphrases (a miss just costs a model call); p50 {sorted(lat)[len(lat)//2]:.0f} ms")
wrong = [(t, CM.match(t)) for t in NEG if CM.match(t) is not None]
for t, r in wrong:
    print("  FALSE POSITIVE:", repr(t), r)
print(("PASS" if not wrong else "FAIL") + f": none of {len(NEG)} look-alikes were routed" if not wrong else f"FAIL: {len(wrong)} look-alikes were routed")
sys.exit(1 if wrong else 0)
