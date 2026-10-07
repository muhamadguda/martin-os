"""The decision sidecar: Laya loaded once, answering line-JSON questions on a unix socket.

Runs in ~/.local/share/martin/laya-venv (CPU torch), never in the daemon's process.
  request   {"text": "...", "questions": ["needs_brain", "kind"]}      (names from decision_questions.py)
  response  {"ok": true, "answers": {"needs_brain": {"noul": 0.93}, "kind": {"choice": "web", "probabilities": {...}}}}
Started by martin-decision.service; `martin decision stats` shows what it has saved.
Config via environment: MARTIN_DECISION_MODEL = multilingual | english, MARTIN_DECISION_THREADS = 2.
"""
import json
import os
import socketserver
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin.decision_questions import QUESTIONS, CONFIRM, ACTION  # noqa: E402

SOCK = f"/run/user/{os.getuid()}/martin-decision.sock"
ALL = {**QUESTIONS, **CONFIRM, **ACTION}
lock = threading.Lock()
agent = None


def load():
    import torch
    import laya
    torch.set_num_threads(int(os.environ.get("MARTIN_DECISION_THREADS", "2")))
    which = os.environ.get("MARTIN_DECISION_MODEL", "multilingual")
    a = laya.load("convaiinnovations/laya", subfolder="multilingual") if which == "multilingual" \
        else laya.load("convaiinnovations/laya")
    a.predict("warm up", QUESTIONS)
    return a


def normalise(r: dict) -> dict:
    out = {}
    for k, v in (r.get("answers") or {}).items():
        out[k] = {x: v[x] for x in ("choice", "score", "noul", "probabilities", "answer_confidence") if x in v}
    return out


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            req = json.loads(self.rfile.readline())
            qs = {n: ALL[n] for n in req.get("questions", []) if n in ALL}
            candidates = req.get("command_candidates")
            if isinstance(candidates, dict) and 1 < len(candidates) <= 7 and all(isinstance(k, str) and isinstance(v, str) and len(v) <= 300 for k, v in candidates.items()):
                qs["desktop_command"] = {"type": "choice", "instructions": "Which single installed desktop command does the user explicitly request? Choose none for questions, negation, multiple requests or missing parameters.", "criteria": candidates}
            with lock:
                res = agent.predict(str(req["text"])[:1500], qs)
            self.wfile.write((json.dumps({"ok": True, "answers": normalise(res)}) + "\n").encode())
        except Exception as e:                       # one bad request must never take the server down
            try:
                self.wfile.write((json.dumps({"ok": False, "error": repr(e)[:200]}) + "\n").encode())
            except OSError:
                pass


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def main():
    global agent
    agent = load()
    try:
        os.unlink(SOCK)
    except OSError:
        pass
    srv = Server(SOCK, Handler)
    os.chmod(SOCK, 0o600)
    print("decision: ready on", SOCK, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
