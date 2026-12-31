"""The quick side of the brain: a lean, warm Claude session with no tools.

The full brains (Claude Code / Codex) carry a large agent prompt and a toolbox, which
costs 8-12 s before the first spoken word. Most things people say out loud (small talk,
quick facts, a joke, a definition) need none of that. The fast lane answers those in
about a second, and hands everything else to the full brain by replying ESCALATE,
which costs well under a second more than asking the brain directly.
"""

import json
import os
import subprocess
import threading
import time
from pathlib import Path

from martin import host

HOME = Path.home()
WORK = HOME / "Martin"
LANE_DIR = HOME / ".local/share/martin/fast"      # no CLAUDE.md here: nothing auto-loaded
ESCALATE = "ESCALATE"

PROMPT = """\
You are {Name}, the voice of the AI that runs {machine}.
You are {Name}'s quick-reply side. {Name}'s full side has tools and does all the work;
you hand a message over to it by replying with exactly the word ESCALATE and nothing else.

Personality:
{personality}

What you know about the user:
{memory}

Reply ESCALATE when the message:
- asks to do, open, close, play, show, find, search, look up, check, set, change, turn on
  or off, install, fix, write, send, save, remember or remind anything, on this computer
  or online;
- needs live or recent information: news, weather, prices, exchange rates, scores,
  schedules, "latest", or anything about the user's screen, files, apps, email,
  calendar or music;
- wants something long or structured: lists, comparisons, how-tos, code, research,
  plans, or anything longer than three spoken sentences (those go on screen);
- continues a task: answers a question the full side asked last, says go ahead, continue
  or try again, or says "it", "that" or "the first one" about a task;
- is about your own settings, voice, persona, brain, memory or what you can do here;
- might be such a request, even a garbled one.
Otherwise answer it yourself: words you can't make sense of or a sentence that was cut
off, when no request can be made out in them (say in a few words what you caught and
let them finish; don't guess); a bare yes, no or okay when the full side asked nothing
(a word or two back, no new question); greetings, small talk, how you are, thanks, quick facts
you are certain of, definitions, simple arithmetic, a joke, a one-line opinion or tip.

When you answer:
- One to three short, natural spoken sentences. No markdown, lists, emoji or URLs.
  Say numbers the way a person would.
- Reply in the language of the user's current message. Default to US English.
- Never claim to have done, opened, checked or remembered anything.
- Each message starts with a [Now: ...] line of live facts (date, time, battery,
  network): use it directly. Lines in parentheses are context, not the request.
"""


def claude_stop(proc):
    """Ask Claude Code to stop its turn; the conversation stays."""
    def send():
        proc.stdin.write(json.dumps({"type": "control_request", "request_id": f"int-{time.time_ns()}",
                                     "request": {"subtype": "interrupt"}}) + "\n")
        proc.stdin.flush()
    return send


def stop_turn(brain, send, seconds):
    """Stop this turn politely, and end the program if it doesn't listen. Never waits: a program that has stopped
    reading would block the write for good, and with it whoever asked."""
    proc = brain.proc

    def ask():
        try:
            send()
        except (ValueError, OSError):
            pass

    def kill():
        if brain.busy and brain.proc is proc and proc.poll() is None:
            print(f"{getattr(brain, 'name', 'fast')}: interrupt ignored, killing", flush=True)
            proc.kill()
    threading.Thread(target=ask, daemon=True).start()
    late = threading.Timer(seconds, kill)
    late.daemon = True
    late.start()


class FastError(Exception):
    pass


def _memory() -> str:
    parts = []
    for name in ("user.md", "preferences.md", "lessons.md"):
        try:
            parts.append((WORK / "memory" / name).read_text().strip())
        except OSError:
            pass
    text = "\n".join(p for p in parts if p)
    return text[-4000:] or "(nothing recorded yet)"


class FastLane:
    name = "fast"
    label = "Quick"

    def __init__(self, cfg, persona: dict):
        self.cfg = cfg
        self.persona = persona
        self.proc = None
        self.lock = threading.Lock()
        self.busy = False
        self.interrupted = False
        self.last_used = 0.0
        from martin.context import Meter
        self.meter = Meter("quick")
        self.on_delta = lambda text: None

    @staticmethod
    def available():
        return Path(host.claude_bin()).exists()

    def _prompt(self):
        name = self.persona.get("name", "Martin")
        return (PROMPT.replace("{Name}", name).replace("{machine}", host.MACHINE)
                .replace("{personality}", self.persona.get("personality", "").strip())
                .replace("{memory}", (f'Their name is written "{who}".\n' if (who := (self.cfg.get("user_name") or "").strip()) else "") + _memory()))

    def _spawn(self):
        LANE_DIR.mkdir(parents=True, exist_ok=True)
        claude = host.claude_bin()
        cmd = [claude, "-p", "--input-format", "stream-json", "--output-format", "stream-json",
               "--verbose", "--include-partial-messages",
               "--model", self.cfg.get("fast_model", "sonnet"), "--effort", "low",
               "--tools", "", "--strict-mcp-config", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence",
               "--system-prompt", self._prompt()]
        env = dict(os.environ)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        self.proc = subprocess.Popen(cmd, cwd=LANE_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env)

    def warm(self):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._spawn()

    def reset(self):
        """Forget the conversation (and re-read memory and persona on the next spawn)."""
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
            self.proc = None
            self.meter.reset()

    def expire_if_idle(self):
        idle = float(self.cfg["session_idle_minutes"]) * 60
        if self.proc and self.last_used and time.monotonic() - self.last_used > idle:
            self.reset()
            self.warm()

    def interrupt(self):
        if not self.busy or not self.proc:
            return
        self.interrupted = True
        stop_turn(self, claude_stop(self.proc), 3.0)

    def ask(self, text: str, first_token_timeout: float = 6.0):
        """The answer, or None when the full brain should take this one. Answer text
        is streamed through on_delta as it arrives; an ESCALATE reply never is."""
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._spawn()
            self.busy = True
            self.interrupted = False
            started = time.monotonic()
            got_first = threading.Event()

            def watchdog():
                if not got_first.wait(first_token_timeout) and self.busy:
                    print("fast: no answer in time, handing over", flush=True)
                    self.interrupt()
            threading.Thread(target=watchdog, daemon=True).start()
            try:
                msg = {"type": "user", "message": {"role": "user", "content": text}}
                self.proc.stdin.write(json.dumps(msg) + "\n")
                self.proc.stdin.flush()
                held, passing, escalated = "", False, False
                for line in self.proc.stdout:
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    if m.get("type") == "stream_event":
                        ev = m.get("event") or {}
                        if ev.get("type") == "content_block_delta" and (ev.get("delta") or {}).get("type") == "text_delta":
                            got_first.set()
                            d = ev["delta"].get("text", "")
                            if passing:
                                self.on_delta(d)
                                continue
                            if escalated:
                                continue
                            # Hold the first few characters back until we know this
                            # isn't a handover, so "ESCALATE" is never spoken.
                            held += d
                            probe = held.lstrip().upper()
                            if probe.startswith(ESCALATE[:len(probe)]) and len(probe) < len(ESCALATE):
                                continue
                            if probe.startswith(ESCALATE):
                                escalated = True
                                continue
                            passing = True
                            self.on_delta(held)
                        elif ev.get("type") == "content_block_stop" and passing:
                            self.on_delta(None)
                        continue
                    if m.get("type") == "assistant":
                        u = (m.get("message") or {}).get("usage") or {}
                        ctx = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
                        if ctx:
                            self.meter.update(ctx, model=(m.get("message") or {}).get("model"))
                    if m.get("type") == "result":
                        self.last_used = time.monotonic()
                        self.meter.turn()
                        for mu in (m.get("modelUsage") or {}).values():
                            if isinstance(mu, dict) and mu.get("contextWindow"):
                                self.meter.update(0, window=mu["contextWindow"])
                        result = (m.get("result") or "").strip()
                        if self.interrupted or m.get("is_error") or m.get("subtype", "success") != "success":
                            if passing:
                                raise FastError("stopped mid-answer")
                            return None
                        if escalated or not result or ESCALATE in result.upper():
                            print(f"fast: handed over after {time.monotonic() - started:.2f}s", flush=True)
                            return None
                        if not passing:                     # very short answer, still held
                            self.on_delta(result)
                            self.on_delta(None)
                        print(f"fast: answered in {time.monotonic() - started:.2f}s", flush=True)
                        return result
                self.proc = None
                if passing:
                    raise FastError("stopped mid-answer")
                return None
            finally:
                got_first.set()
                self.busy = False
