#!/usr/bin/env python3
"""The typed conversation (`martin chat`): whose answer is whose, and how it grows. No daemon needed.
  PYTHONPATH=. python tests/chat_check.py"""
import asyncio, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin.cli import answer


class Socket:
    def __init__(self, *said):
        self.said, self.sent = list(said), []

    async def send(self, raw):
        self.sent.append(json.loads(raw))

    async def __aiter__(self):
        for m in self.said:
            yield json.dumps(m)


def state(s, heard="", reply=""):
    return {"type": "state", "state": s, "heard": heard, "reply": reply}


def ask(text, *said):
    ws, seen = Socket(*said), []
    got = asyncio.run(answer(ws, text, lambda *a: seen.append(a)))
    return ws, seen, got


ws, seen, got = ask("what time is it",
                    state("thinking", "an older question"), {"type": "reply", "reply": "Old"}, state("idle", "an older question", "Old answer"),
                    state("thinking", "what time is it"), {"type": "activity", "activity": "Thinking"}, {"type": "level", "level": 0.2},
                    {"type": "reply", "reply": "It is"}, {"type": "reply", "reply": "It is noon."}, state("idle", "what time is it", "It is noon."))
assert ws.sent == [{"cmd": "ask", "text": "what time is it", "speak": False, "seen": True}], ws.sent
assert got == "It is noon.", got
assert seen == [("doing", "Thinking"), ("reply", "It is"), ("reply", "It is noon."), ("done", "It is noon.")], seen

_, seen, got = ask("stop", state("thinking", "stop"), state("idle", "stop"))
assert (seen, got) == ([("done", "")], ""), "a stopped answer is empty, never the one before it"

try:
    ask("anyone?", state("thinking", "anyone?"))
    raise SystemExit("a lost connection must not look like an answer")
except OSError:
    pass
print("PASS: typed conversation")
