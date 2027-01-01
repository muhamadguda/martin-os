"""MARTIN - the voice and brain of this machine.

One long-running process:
  ears   pw-record -> Vosk (wake word "Martin", live captions) -> Whisper via
         `voxtype transcribe` for the final transcript
  hands  simple commands go straight to the Omarchy KRunner runner (instant)
  brain  everything else goes to a warm Claude Code session (stream-json),
         working in ~/Martin with MARTIN's persona, memory and your skills
  voice  Piper TTS, streamed sentence by sentence through pw-play
  face   state + audio level broadcast over ws://127.0.0.1:47800 to the orb
         widget and the immersive overlay

Control it with the `martin` CLI (listen / ask / cancel / wake / immersive).
"""

import difflib
import asyncio
import collections
import contextlib
import random
import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import tomllib
import wave
from datetime import datetime

from martin import abilities, budget, checkpoints, dictate, feeds, guardrails, habits, host, local, modes, notes, phonework, phrases, selection, tone, voiceid, windowing, workspace, decision
from martin.host import WINDOWS, audio
from martin import context as ctxmod
from martin.fast import claude_stop, stop_turn
from martin.usage import TurnCapture  # Usage capture: numeric metadata only.
from martin.asr import ARABIC
from pathlib import Path

import numpy as np
import websockets

HOME = Path.home()
DATA = HOME / ".local/share/martin"
CONFIG = HOME / ".config/martin/config.toml"
WORK = HOME / "Martin"
PORT = 47800
RATE = 16000
CHUNK = 512                     # samples per mic read (32 ms)

DEFAULTS = {
    "user_name": "",
    "say_as": {},                  # names the voice gets wrong: {"Siobhan": "Shivawn"}
    "wake_word": True,
    "clap_wake": False,            # off: a real room has steady threes of its own (54 in ten hours, measured)
    "persona": "martin",
    # {name} is replaced by the active persona's name.
    "wake_phrases": ["{name}", "hey {name}", "okay {name}", "ok {name}", "hi {name}", "hello {name}",
                     "yo {name}", "{name} please", "excuse me {name}", "wake up {name}"],
    "immersive": True,
    # How much screen MARTIN takes: "adaptive" starts every exchange as the Island (a
    # capsule over the deck) and grows to the full stage only when the work gets big
    # (tools, a long answer, an artifact, more than a few seconds of thinking).
    # "island" never takes the stage for talk; "stage" always does.
    "presence": "adaptive",
    # Small silent notices on the Island: morning briefing, welcome back, battery,
    # reminder heads-ups (see ambient.py). Local facts only.
    "ambient": True,
    "away_minutes": 20,
    # Clipboard awareness (clipwatch.py): copy a link, an error, foreign text... and the
    # Island offers what MARTIN can do with it. Nothing leaves the laptop unless you pick an
    # action or ask about it ("explain what I copied").
    "clip_watch": True,
    # The window you're in (app and title) goes with each request as context (screen.py).
    "screen_context": True,
    # Your day from the mail/calendar/files connectors, read-only in the background (briefing.py).
    "day_fetch": True,
    "day_model": "sonnet",
    "voice": "en_GB-alan-medium",
    "speech_rate": 1.0,
    "brain": "claude",
    # Load your claude.ai connectors (Microsoft 365, Gmail, ...) into the Claude brain.
    # Costs startup time once per session; the brain stays warm afterwards.
    "connectors": False,
    "codex_model": "",
    "codex_effort": "low",
    "model": "sonnet",
    "effort": "low",
    # Quick side of the brain: a lean Claude session with no tools answers small talk
    # and quick questions in about a second; anything else goes to the full brain.
    "fast_lane": True,
    "fast_model": "sonnet",
    # System 1: a small local decision model (Laya, martin-decision.service). It only ever acts when it is
    # very sure and otherwise MARTIN does what he did before; `martin decision stats` shows what it saved.
    "decision": True,
    "context_auto": True,          # compact each brain's conversation when it grows (context.py)
    "context_compact_at": 20000,   # ...this many tokens past the fixed baseline
    "context_urgent_pct": 0.8,     # ...or when the window is this full
    "context_fast_reset_at": 8000, # the quick lane is simply restarted past this growth
    # Built-in tools the interactive brain never uses: leaving them out saves ~4.5k tokens in every session.
    "brain_deny_tools": "Task,Agent,TodoWrite,NotebookEdit,ExitPlanMode,EnterPlanMode,EnterWorktree,ExitWorktree,CronCreate,CronDelete,"
                        "CronList,RemoteTrigger,PushNotification,ScheduleWakeup,AskUserQuestion,SendMessage,ListAgents,TaskStop,"
                        "TaskOutput,TaskCreate,TaskList,TaskGet,TaskUpdate,DesignSync,ReportFindings",
    # The skill listing is capped at this many characters: the core skills keep a description, the rest are names
    # only and are loaded when needed. ~8k tokens saved per session (measured: 24.5k -> 16.6k).
    "brain_skill_budget": 6000,
    "jobs_connectors": True,       # background jobs and the helper get the claude.ai connectors; the conversation does not
    "command_match": True,         # "how's the battery?" runs a free local command instead of asking a model
    "chat_push": True,             # MARTIN may message you on Telegram on his own
    "chat_push_always": True,      # ...also when you are at the laptop (False: only when away, locked or urgent)
    "chat_when_locked": True,      # chat requests are answered while the screen is locked
    "segment_asr": True,           # transcribe each finished phrase while you are still talking
    "early_endpoint": True,        # end the turn as soon as the punctuated transcript says you are done
    # Routing with it costs ~0.25 s on every quick-lane request for a near-certain verdict on only ~7% of
    # them (benchmark, 2026-10-06), so it is off until it has been fine-tuned on MARTIN's own requests.
    "decision_route": False,
    "session_idle_minutes": 30,
    "greet": True,
    "pause_music": True,          # what plays on this PC pauses while he listens or speaks (hush.py)
    "interrupt": True,            # talk over him and he stops and listens (Ears._talked_over)
    "tone": True,                 # notice when you sound hurried or tired (tone.py)
    "notify": True,
    "chime": True,
}

ACKS = ["Done.", "Of course.", "Right away.", "Consider it done."]

# Fast-path actions that must never fire from a possibly-misheard phrase.
FAST_PATH_DENY = {"shutdown", "reboot", "logout", "switch-hyprland", "remove-pkg", "hibernate"}

VOICE_RULES = """\
You are MARTIN, the AI that runs this computer (read CLAUDE.md / AGENTS.md in this
directory: it is your persona; ~/Martin/memory is your memory). You may be running on
Claude or on Codex; MARTIN is the same either way. This message arrived by VOICE and your final reply will be
SPOKEN ALOUD by a text-to-speech voice.

Spoken-reply rules:
- One to three short, natural sentences. No markdown, lists, headings, code, URLs,
  file paths or emoji. Say numbers the way a person would.
- Do the work first, then report the outcome briefly ("Done, Wi-Fi is off.").
- Reply formats from plugins and skills (a closing "Skipped: ..." line, headings, tables) are for a
  coding terminal, not for speech: leave them out, and say in plain words if something wasn't done.
- If the result is long (code, a list, a document), write it to a file or open it,
  and say where in one sentence.
- Don't ask permission for destructive or outward-facing commands yourself: MARTIN's gate
  asks the user before they run and tells you the answer. If declined, don't retry.
- If you did not understand, ask one short clarifying question.
- Reply in the language of the user's current message (default US English), whatever
  language earlier notes, journal entries or replies were in.
- Never run commands in the background or leave jobs running after you answer; wait for
  them to finish (or skip them). Nothing you do after replying reaches the user.
  The one exception is a BACKGROUND JOB: when the user asks for something big (deep research,
  a comparison, a long write-up, anything over a minute or two) or says "in the background" /
  "tell me when it's done", run `martin job start "<short title>" "<full instructions, with
  every detail and preference they gave>"` and reply in one line ("On it, I'll tell you when
  the espresso research is done."). A separate worker does it and MARTIN announces the result.
- Talk to a job with `martin job tell <id> "<guidance or answer>"`; it joins the live
  worker conversation (an executing tool is not interrupted). `martin job show <id>` opens its details.
  `martin job waiting` lists questions and approvals. Only when the user explicitly
  approves/denies an action, use `martin job approve|deny <id> [<item-id>]`.
  Never treat an answer to a product question as approval for a risky tool call.
- Standing checks: when the user says "keep an eye on X", "check Y every hour", "let me know if Z
  changes" or "every morning tell me ...", run `martin watch add "<short title>" "<exactly what to check
  and when it is worth telling them>" --every 1h` (or `--daily 09:00`, `--at <ISO time>`, optionally
  `--for 3d`) and reply in one line. `martin watch list` shows them, `martin watch rm <words>` stops one.
  MARTIN runs each one silently on his own and speaks up only when something needs the user.
- Each message starts with a `[Now: ...]` line of live facts (date, time, battery, network).
  Use them directly; don't run commands to look those up.
- After your reply, on its own final line, write `TOPIC: <2-5 word noun phrase for what
  we are working on>` (e.g. `TOPIC: your Wi-Fi dropouts`). It is never spoken; MARTIN uses
  it to pick up where you left off. Write `TOPIC: none` for small talk or one-off commands.
"""


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG, "rb") as f:
            cfg.update(tomllib.load(f).get("martin", {}))
    except FileNotFoundError:
        pass
    return cfg


_ec_cache = {"t": 0.0, "ok": False}


def echo_cancel() -> bool:
    """True when MARTIN's private echo-cancel nodes exist (config/60-martin-echo-cancel.conf)."""
    if WINDOWS:
        return False
    if time.monotonic() - _ec_cache["t"] > 30:
        try:
            out = subprocess.run(["pw-cli", "ls", "Node"], capture_output=True, text=True, timeout=3).stdout
            _ec_cache["ok"] = "martin_ec_source" in out and "martin_ec_sink" in out
        except Exception:
            _ec_cache["ok"] = False
        _ec_cache["t"] = time.monotonic()
    return _ec_cache["ok"]


def speaker() -> list[str]:
    """Play into the echo reference, so MARTIN's voice is removed from its own mic."""
    return ["--target", "martin_ec_sink"] if echo_cancel() else []


def load_calibration() -> dict:
    try:
        return json.loads((HOME / ".config/martin/calibration.json").read_text())
    except (OSError, ValueError):
        return {}


def log(event: dict):
    d = WORK / "logs"
    d.mkdir(parents=True, exist_ok=True)
    event = {"ts": datetime.now().isoformat(timespec="seconds"), **event}
    if "heard" in event or event.get("event") == "usage" and not event.get("job"):
        event["turn"] = checkpoints.current_turn()          # so that the record can put them together
    if guardrails.private():                                # that something happened, never what
        event = {k: v for k, v in event.items() if not isinstance(v, str) or k in ("ts", "event", "turn", "route", "source", "brain", "model", "status")}
    with open(d / f"{datetime.now():%Y-%m-%d}.jsonl", "a") as f:
        f.write(json.dumps(event) + "\n")


def notify(title, body, icon="audio-input-microphone"):
    if WINDOWS:
        from martin.host import desktop
        threading.Thread(target=desktop.notify, args=(title, body), daemon=True).start()
        return
    subprocess.Popen(["notify-send", "-a", "MARTIN", "-i", icon, title, body],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def spoken(text: str) -> str:
    """Strip what a voice shouldn't read."""
    t = re.sub(r"```.*?```", " ", text, flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_#>|]+", "", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    return re.sub(r"\s+", " ", t).strip()


# Whisper invents text from noise; these are its favourites.
YES = re.compile(r"^\W*(yes|yeah|yep|yup|sure|go ahead|do it|okay|ok|confirm(ed)?|affirmative|please do|"
                 r"absolutely|correct|proceed|go for it|نعم|أيوه|ايوه|موافق)\b", re.I)

END_CONVERSATION = re.compile(r"(^\W*nothing\b)|\b(that'?s all|that is all|never ?mind|no thanks|no thank you|"
                              r"goodbye|good night|bye|stop listening|go to sleep|we'?re done|all good)\b", re.I)

# Last words that mean "I'm not finished" (wait longer before answering).
UNFINISHED = {"and", "or", "but", "so", "the", "a", "an", "to", "of", "for", "with", "uh", "um",
              "er", "like", "because", "then", "if", "that", "my", "your", "in", "on", "at", "is"}

HALLUCINATIONS = {"you", "thank you", "thanks for watching", "bye", "blank_audio", "music", "silence", "applause"}
ONE_WORD_OK = {"yes", "yeah", "yep", "no", "nope", "sure", "okay", "ok", "stop", "cancel", "continue",
               "thanks", "please", "louder", "quieter", "pause", "play", "next", "lock", "sleep"}


FILLERS = {"uh", "um", "umm", "er", "erm", "hmm", "mm", "ah", "oh", "like", "well", "anyway", "so"}
# Words that are never a request on their own, even mid-conversation.
JUNK_ALONE = {"it", "the", "a", "an", "and", "but", "so", "then", "this", "that", "first", "anyway",
              "well", "what", "hmm", "right", "go", "you", "me", "i", "is", "to", "of", "or"}
# "Okay." after an answer (not after a question) closes the conversation.
_ACK = r"(ok(ay)?|alright|all right|cool|got it|great|perfect|nice|good|fine|understood|thanks?|thank you|then|so much|very much|martin)"
ACKNOWLEDGE = re.compile(r"^\W*" + _ACK + r"(\W+" + _ACK + r")*\W*$", re.I)


def patience(text: str) -> float:
    """How long a silence ends your turn, by what you have said so far. The recogniser puts a full stop where a sentence is finished;
    without one ("I think", "I want you to") you are still looking for the words."""
    words = re.findall(r"[\w']+", text.lower())
    if not words or ARABIC.search(text):               # Arabic comes without full stops
        return 0.75
    if words[-1] in UNFINISHED or words[-1].endswith(("'ll", "'m", "'re", "'ve")):
        return 2.5
    return 0.75 if text.rstrip("\"' ")[-1:] in ".?!" or len(words) == 1 else 2.0


def plausible(text: str, answering: bool = False) -> bool:
    """answering=True: MARTIN just asked a question or is mid-conversation, so a single
    real word ("Egypt.", "Tuesday", "blue") is an answer, not noise."""
    t = re.sub(r"[^\w\s']", " ", text.lower()).strip()
    t = re.sub(r"\s+", " ", t)
    if not t or t in HALLUCINATIONS:
        return False
    if re.fullmatch(r"(a+h+|u+h+|u+m+|h+m+|o+h+|m+|a+|e+r+|h+a+)( \1)*", t):
        return False
    words = t.split()
    if any(len(w) > 1 and ARABIC.match(w) for w in words):
        return True
    content = [w for w in words if w not in FILLERS]
    if not content:
        return False
    if len(content) == 1:
        w = content[0]
        if w in ONE_WORD_OK:
            return True
        if w in JUNK_ALONE:
            return False
        return answering and len(w) >= 2
    if len(content) == 2 and all(w in JUNK_ALONE | FILLERS for w in content):
        return False
    return True


STOP_WORDS = {"stop", "wait", "no", "martin", "enough", "hold", "sorry", "pause", "quiet", "لا", "استنى", "خلاص"}


def cuts_in(said: str, reply: str) -> bool:
    """Did somebody talk over him? His own voice comes back through the microphone with his own words; anyone else brings new ones."""
    words = re.findall(r"[\w']+", said.lower())
    own = set(re.findall(r"[\w']+", reply.lower()))
    new = [w for w in words if w not in own]
    if new and len(words) <= 3 and any(w in STOP_WORDS for w in new):
        return True
    return len(new) >= 3 and len(new) >= 0.6 * len(words) and plausible(said)


def sentences(text: str):
    parts = re.split(r"(?<=[.!?؟])\s+", text)
    return [p for p in parts if p.strip()]


# ---------------------------------------------------------------------------
# Voice (Piper -> pw-play), paced so the orb's level tracks what you hear
# ---------------------------------------------------------------------------

class SentenceStreamer:
    """Turns the brain's token stream into speakable sentences.
    Never splits "4.30" (needs whitespace after the stop), never voices the hidden
    TOPIC tag, strips markdown per sentence."""

    END = re.compile(r"(.+?[.!?…؟])[\"')\]]*(?=\s)", re.S)

    def __init__(self, emit):
        self.emit = emit          # emit(sentence)
        self.buf = ""
        self.dropping = False     # inside a TOPIC line

    def feed(self, delta: str):
        if self.dropping:                 # rest of a TOPIC line: never spoken
            return
        self.buf += delta
        while True:
            self._drop_topic()
            m = self.END.match(self.buf)
            if not m:
                break
            self._out(m.group(0))
            self.buf = self.buf[m.end():]

    def boundary(self):
        """End of a text block (or the turn): whatever is left is a sentence."""
        self._drop_topic()
        if self.buf.strip():
            self._out(self.buf)
        self.buf = ""
        self.dropping = False

    def _drop_topic(self):
        i = self.buf.find("TOPIC:")
        if i >= 0:
            self.buf = self.buf[:i]
            self.dropping = True

    def _out(self, text):
        t = spoken(text)
        if t and not re.fullmatch(r"[\W_]+", t):
            self.emit(t)


class Voice:
    def __init__(self, cfg, on_level, voice_id=None):
        try:
            from piper_tts import PiperVoice
            from piper_tts.config import SynthesisConfig
        except ImportError:             # its name before 1.9
            from piper import PiperVoice
            from piper.config import SynthesisConfig
        self.id = voice_id or cfg["voice"]
        self.voice = PiperVoice.load(str(DATA / "voices" / f"{self.id}.onnx"))
        # Piper's defaults (0.667 / 0.8) read as flat and metronomic. A little more variation in pitch and in
        # phoneme timing sounds more like a person; keep it modest or the voice starts to wobble.
        self.syn = SynthesisConfig(length_scale=1.0 / max(0.5, float(cfg["speech_rate"])),
                                   noise_scale=float(cfg.get("voice_variation", 0.75)),
                                   noise_w_scale=float(cfg.get("voice_rhythm", 0.95)))
        self.rate = self.voice.config.sample_rate
        self.say_as = dict(cfg.get("say_as") or {})
        self.on_level = on_level
        self.stop_flag = threading.Event()
        self.proc = None
        self.other = None               # the Arabic voice, loaded the first time it is needed

    def sound(self, sentence: str):
        """One sentence as 16-bit sound at self.rate; an Arabic one in the Arabic voice when that is here."""
        for name, how in self.say_as.items():       # only for the ear: what is shown keeps its spelling
            sentence = re.sub(rf"\b{re.escape(name)}\b", lambda _, how=how: str(how), sentence, flags=re.I)
        voice, syn = self.voice, self.syn
        letters = [c for c in sentence if c.isalpha()]
        if letters and sum(bool(ARABIC.match(c)) for c in letters) * 2 > len(letters) and not self.id.startswith("ar_"):
            f = DATA / "voices" / "ar_JO-kareem-medium.onnx"
            if self.other is None and f.exists() and Path(f"{f}.json").exists():
                self.other = type(self.voice).load(str(f))
            voice = self.other or self.voice
        pcm = np.concatenate([c.audio_int16_array for c in voice.synthesize(sentence, syn)] or [np.zeros(1, np.int16)])
        rate = voice.config.sample_rate
        if rate != self.rate:
            pcm = np.interp(np.arange(int(len(pcm) * self.rate / rate)) * rate / self.rate, np.arange(len(pcm)), pcm).astype(np.int16)
        return pcm

    def pieces(self, sentence: str, following: str | None = None):
        """The same in pieces, each with how long the whole sentence is or will be."""
        pcm = self.sound(sentence)
        yield pcm, len(pcm)

    def close(self):
        pass

    def stop(self):
        self.stop_flag.set()
        if self.proc and self.proc.poll() is None:
            self.proc.kill()

    def say_stream(self, sentences_q, on_chars=None, on_gap=None):
        """Speak sentences as they arrive on a queue ((sentence, offset) tuples; None ends).
        One audio stream for the whole turn, so there are no gaps between sentences.
        on_chars(n): audible position within the full reply; on_gap(True/False): waiting
        for the brain / talking again."""
        import queue as _q
        self.stop_flag.clear()
        self.proc = audio.play_stream(self.rate, speaker())
        block = int(self.rate * 0.02)
        start = time.monotonic()
        played = 0.0
        spoke_any = False

        def write(pcm):
            nonlocal played
            self.proc.stdin.write(pcm.tobytes())
            played += len(pcm) / self.rate

        try:
            write(np.zeros(int(self.rate * 0.08), dtype=np.int16))
            while True:
                try:
                    item = sentences_q.get(timeout=0.15)
                except _q.Empty:
                    # Keep the stream fed with silence while the brain works (no underrun
                    # clicks); tell the UI we're waiting.
                    if self.stop_flag.is_set():
                        return False
                    if time.monotonic() - start > played - 0.05:
                        write(np.zeros(int(self.rate * 0.1), dtype=np.int16))
                        if on_gap and spoke_any:
                            on_gap(True)
                    continue
                if item is None or self.stop_flag.is_set():
                    break
                sentence, offset = item
                if on_gap:
                    on_gap(False)
                done, at = 0, 0                     # a guessed length can grow, but the captions never go back
                nxt = lambda: next((x[0] for x in list(sentences_q.queue)[:1] if x), None)
                for piece, total in cut(self.pieces(sentence, nxt), block):
                    if self.stop_flag.is_set():
                        return False
                    write(piece)
                    done += len(piece)
                    ahead = played - (time.monotonic() - start)
                    if ahead > 0.12:
                        time.sleep(ahead - 0.12)
                    elif ahead < 0:                 # the sound came late: count from here, or a stop would come late too
                        start -= ahead
                    rms = float(np.sqrt(np.mean((piece.astype(np.float32) / 32768) ** 2))) if len(piece) else 0
                    self.on_level(min(1.0, rms * 5.5))
                    if on_chars:
                        heard = max(0, done - int(self.rate * 0.12))
                        at = max(at, int(len(sentence) * min(1, heard / max(total, 1))))
                        on_chars(offset + at)
                if on_chars:
                    on_chars(offset + len(sentence))
                spoke_any = True
                write(np.zeros(int(self.rate * 0.12), dtype=np.int16))
            write(np.zeros(int(self.rate * 0.2), dtype=np.int16))
            self.proc.stdin.close()
            self.proc.wait()
            return not self.stop_flag.is_set()
        except (BrokenPipeError, ValueError):
            return False
        finally:
            self.on_level(0.0)

    def say(self, text: str, on_chars=None):
        """Blocking: synthesize sentence by sentence and play. Returns False if interrupted.
        on_chars(n) reports how many characters of `text` have actually been spoken, so
        captions can follow the voice instead of guessing."""
        self.stop_flag.clear()
        self.proc = audio.play_stream(self.rate, speaker())
        block = int(self.rate * 0.02)
        start = time.monotonic()
        played = 0.0
        # Lead-in: an idle sound card wakes up slowly and eats the first ~0.2 s,
        # which is the whole word when the word is "Yes?".
        lead = np.zeros(int(self.rate * 0.08), dtype=np.int16)   # sink never sleeps (wireplumber rule)
        pos = 0
        try:
            self.proc.stdin.write(lead.tobytes())
            played += len(lead) / self.rate
            all_ = sentences(text)
            for k, sentence in enumerate(all_):
                s0 = text.find(sentence, pos)
                s0 = pos if s0 < 0 else s0
                done, at, nxt = 0, 0, (all_[k + 1:k + 2] or [None])[0]
                for piece, total in cut(self.pieces(sentence, lambda: nxt), block):
                    if self.stop_flag.is_set():
                        return False
                    self.proc.stdin.write(piece.tobytes())
                    done += len(piece)
                    played += len(piece) / self.rate
                    lead_s = played - (time.monotonic() - start)
                    if lead_s > 0.12:
                        time.sleep(lead_s - 0.12)
                    elif lead_s < 0:
                        start -= lead_s
                    rms = float(np.sqrt(np.mean((piece.astype(np.float32) / 32768) ** 2))) if len(piece) else 0
                    self.on_level(min(1.0, rms * 5.5))
                    if on_chars:
                        # ~0.12 s of audio is buffered ahead of the speaker; report what is audible.
                        heard = max(0, done - int(self.rate * 0.12))
                        at = max(at, int(len(sentence) * min(1, heard / max(total, 1))))
                        on_chars(s0 + at)
                pos = s0 + len(sentence)
                if on_chars:
                    on_chars(pos)
                gap = np.zeros(int(self.rate * 0.12), dtype=np.int16)
                self.proc.stdin.write(gap.tobytes())
                played += 0.12
            # Tail so the last syllable isn't clipped when the stream closes.
            self.proc.stdin.write(np.zeros(int(self.rate * 0.2), dtype=np.int16).tobytes())
            self.proc.stdin.close()
            self.proc.wait()
            if on_chars:
                on_chars(len(text))
            return not self.stop_flag.is_set()
        except (BrokenPipeError, ValueError) as e:
            if not self.stop_flag.is_set():
                print("voice: playback failed:", repr(e), flush=True)
            return False
        finally:
            self.on_level(0.0)


class SilentVoice(Voice):
    """While no voice is installed: the reply runs across the captions at reading pace, without a sound."""
    PACE = 24                                       # characters a second

    def __init__(self, on_level):                   # no Piper model to load
        self.id, self.on_level = "", on_level
        self.proc, self.stop_flag = None, threading.Event()

    def _read(self, sentence, offset, on_chars):
        for n in range(0, len(sentence), 3):
            if self.stop_flag.wait(3 / self.PACE):
                return False
            if on_chars:
                on_chars(offset + n)
        if on_chars:
            on_chars(offset + len(sentence))
        return True

    def say_stream(self, sentences_q, on_chars=None, on_gap=None):
        self.stop_flag.clear()
        waiting = False
        while not self.stop_flag.is_set():
            try:
                item = sentences_q.get(timeout=0.15)
            except queue.Empty:
                if on_gap and not waiting:
                    waiting = True
                    on_gap(True)
                continue
            if item is None:
                return True
            if on_gap:
                waiting = False
                on_gap(False)
            if not self._read(*item, on_chars):
                break
        return False

    def say(self, text: str, on_chars=None):
        self.stop_flag.clear()
        return self._read(text, 0, on_chars)


class PocketVoice(Voice):
    """A voice of Pocket TTS (martin/pocket.py). Piper speaks when it can't: Arabic, while it starts, and if it ends."""
    PACE = 15                                       # characters a second, to guess how long a sentence gets

    def __init__(self, cfg, on_level, voice_id):
        from martin import pocket, voices
        spare = next((v for v in (cfg.get("spare_voice"), "en_US-joe-medium", *voices.CATALOGUE) if v and (DATA / "voices" / f"{v}.onnx").exists()), None)
        if not spare:
            raise ValueError("One of the Piper voices is needed too: martin voice set joe")
        super().__init__(cfg, on_level, spare)
        self.id, self.rate = voice_id, 24000
        self.live = pocket.Speaker(voice_id.removeprefix("pocket-"), min(0.8, max(0.1, float(cfg.get("voice_lively", 0.3)))))

    def _said(self, sentence):
        for name, how in self.say_as.items():
            sentence = re.sub(rf"\b{re.escape(name)}\b", lambda _, how=how: str(how), sentence, flags=re.I)
        return sentence

    def pieces(self, sentence, following=lambda: None):
        if not self.live.up.is_set() or ARABIC.search(sentence):
            yield from super().pieces(sentence)
            return
        total, done, held = len(sentence) / self.PACE * self.rate, 0, b""
        for data in self.live.say(self._said(sentence)):
            held += data
            if done or len(held) >= self.rate * 0.6:            # 0.3 s in hand before it begins, so it doesn't stutter
                pcm, held = np.frombuffer(held, np.int16), b""
                done += len(pcm)
                yield pcm, max(total, done)
                nxt = following()
                if nxt and not ARABIC.search(nxt) and not self.stop_flag.is_set():
                    self.live.early(self._said(nxt))
        if held:
            yield np.frombuffer(held, np.int16), len(held) // 2
        elif not done and not self.stop_flag.is_set() and self.live.gone:
            yield from super().pieces(sentence)

    def sound(self, sentence):
        if not self.live.up.is_set() or ARABIC.search(sentence):
            return super().sound(sentence)
        return np.concatenate([np.frombuffer(d, np.int16) for d in self.live.say(self._said(sentence))] or [np.zeros(1, np.int16)])

    def stop(self):
        super().stop()
        self.live.stop()

    def close(self):
        self.live.close()


def cut(pieces, block):
    for pcm, total in pieces:
        for i in range(0, len(pcm), block):
            yield pcm[i:i + block], total


def make_voice(cfg, on_level, vid) -> Voice:
    return PocketVoice(cfg, on_level, vid) if vid.startswith("pocket-") else Voice(cfg, on_level, voice_id=vid)


def load_voice(cfg, on_level) -> Voice:
    from martin import voices
    if cfg["voice"].startswith("pocket-") and voices.is_downloaded(cfg["voice"]):
        return PocketVoice(cfg, on_level, cfg["voice"])
    if (DATA / "voices" / f"{cfg['voice']}.onnx").exists():
        return Voice(cfg, on_level)
    print(f"voice: {cfg['voice']} isn't installed, so replies are captions only", flush=True)
    return SilentVoice(on_level)


def make_chime(path: Path):
    """A soft two-note glass chime for 'I'm listening'."""
    sr = 48000
    t = np.linspace(0, 0.32, int(sr * 0.32), endpoint=False)
    def note(f, delay):
        env = np.exp(-(t - delay).clip(0) * 11) * (t >= delay)
        return np.sin(2 * np.pi * f * t) * env + 0.3 * np.sin(2 * np.pi * f * 2 * t) * env
    s = (note(880, 0) + note(1318.5, 0.07)) * 0.16
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((s * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------------------
# Brain: one warm Claude Code session over stream-json
# ---------------------------------------------------------------------------

SIGNED_OUT = re.compile(r"failed to authenticate|oauth (session|token)|please run /login|not logged in|invalid api key", re.I)
SIGNED_OUT_REPLY = ("I'm signed out of Claude, so I can't think. Open a terminal, run `claude auth login`, sign in, "
                    "and ask me again.")


class BrainError(Exception):
    """The brain could not answer (usage limit, auth, crash)."""


class Interrupted(BrainError):
    """The user (or the watchdog) stopped this turn."""


class ClaudeBrain:
    """Claude Code, kept warm over stream-json."""
    name = "claude"
    label = "Claude"

    def __init__(self, cfg, on_activity):
        self.cfg = cfg
        self.on_activity = on_activity
        self.proc = None
        self.last_used = 0.0
        self.lock = threading.Lock()
        self.fresh = True                    # no turns yet in the current session
        self.busy = False
        self.last_event = 0.0                # heartbeat for the watchdog
        self.interrupted = False
        self.classifier_errors = 0
        self.meter = ctxmod.Meter("claude")
        self.on_thought = lambda kind, text: None
        self.on_delta = lambda text: None   # streamed answer text (None = block ended)

    def interrupt(self):
        if not self.busy or not self.proc:
            return
        self.interrupted = True
        stop_turn(self, claude_stop(self.proc), 5.0)

    def _drain(self):
        """Discard output the brain produced on its own since the last turn (e.g. when a
        background job finished), so it can't be mistaken for this turn's answer."""
        n = 0
        while self.proc and host.readable(self.proc.stdout):
            line = self.proc.stdout.readline()
            if not line:
                break
            n += 1
        if n:
            print(f"claude: discarded {n} stale lines from unprompted work", flush=True)

    @staticmethod
    def available():
        return Path(host.claude_bin()).exists()

    def _spawn(self):
        self.fresh = True
        self._usage_totals = {}  # Usage counters reset with the Claude process.
        cmd = [host.claude_bin(), "-p", *host.claude_settings(), *host.claude_tools(), "--input-format", "stream-json", "--output-format", "stream-json",
               "--verbose", "--include-partial-messages",
               "--model", self.cfg["model"], "--effort", self.cfg["effort"],
               "--permission-mode", "auto", "--append-system-prompt", VOICE_RULES]
        if not self.cfg.get("connectors"):
            cmd.insert(-4, "--strict-mcp-config")      # no connectors: fastest start
        deny = str(self.cfg.get("brain_deny_tools") or "").replace(" ", "")
        if deny:
            cmd[2:2] = ["--disallowedTools", deny]     # tools MARTIN never uses stay out of every session's context
        env = dict(os.environ)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        if self.cfg.get("brain_skill_budget"):
            env["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = str(self.cfg["brain_skill_budget"])
        self.proc = subprocess.Popen(cmd, cwd=WORK, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env)

    def warm(self):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._spawn()

    def reset(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
            self.proc = None
            self.fresh = True
            self.meter.reset()

    def set_model(self, model: str):
        """Switch model in the running session, no restart and no lost context (verified: it still remembers)."""
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(json.dumps({"type": "control_request", "request_id": f"sm-{time.time_ns()}",
                                                  "request": {"subtype": "set_model", "model": model}}) + "\n")
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError, OSError):
                self.reset()

    def compact(self, focus: str = ctxmod.COMPACT_FOCUS):
        """Native: Claude Code's own /compact replaces the history with a summary and keeps the session warm."""
        if not self.proc or self.proc.poll() is not None or self.fresh:
            raise BrainError("no conversation to compact")
        before = self.meter.tokens
        self.ask("/compact " + focus)
        self.meter.compacted()
        return before, self.meter.tokens

    def expire_if_idle(self):
        idle = float(self.cfg["session_idle_minutes"]) * 60
        if self.proc and self.last_used and time.monotonic() - self.last_used > idle:
            self.reset()
            self.warm()          # stay warm, but with a fresh conversation

    def ask(self, text: str) -> str:
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._spawn()
            self.last_used = time.monotonic()
            self.fresh = False
            self.interrupted = False
            self.classifier_errors = 0
            self.busy = True
            self.last_event = time.monotonic()
            self._drain()
            usage = TurnCapture("claude", self.cfg["model"], getattr(self, "_usage_totals", {}))
            try:
                msg = {"type": "user", "message": {"role": "user", "content": text}}
                self.proc.stdin.write(json.dumps(msg) + "\n")
                self.proc.stdin.flush()
                texts = []
                for line in self.proc.stdout:
                    self.last_event = time.monotonic()
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    if m.get("type") == "rate_limit_event":
                        budget.saw(m)
                    if m.get("type") == "stream_event":
                        ev = m.get("event") or {}
                        if ev.get("type") == "content_block_delta" and (ev.get("delta") or {}).get("type") == "text_delta":
                            self.on_delta(ev["delta"].get("text", ""))
                        elif ev.get("type") == "content_block_stop":
                            self.on_delta(None)
                        continue
                    if m.get("type") == "assistant":
                        usage.event["model"] = m.get("message", {}).get("model") or usage.event["model"]
                        u = (m.get("message") or {}).get("usage") or {}
                        ctx = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
                        if ctx:
                            self.meter.update(ctx, model=usage.event["model"])     # the size of this request = the context right now
                        for block in m.get("message", {}).get("content", []):
                            if block.get("type") == "text":
                                texts.append(block["text"])
                                self.on_thought("note", block["text"])
                            elif block.get("type") == "thinking" and block.get("thinking"):
                                self.on_thought("reasoning", block["thinking"])
                            elif block.get("type") == "tool_use":
                                usage.event["tool_count"] += 1
                                inp = block.get("input") or {}
                                what = inp.get("description") or inp.get("command") or inp.get("file_path") or inp.get("url") or ""
                                self.on_activity(f"{block.get('name', 'Tool')}: {str(what)[:80]}")
                                self.on_thought("tool", f"{block.get('name', 'Tool')}: {inp.get('command') or what}")
                    elif m.get("type") == "user":
                        for block in (m.get("message") or {}).get("content") or []:
                            if isinstance(block, dict) and block.get("type") == "tool_result":
                                c = block.get("content")
                                out = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict))
                                self.on_thought("result", out)
                                # Claude Code's auto-mode safety classifier is down: every tool call
                                # fails. Stop this turn and let MARTIN hand it to the other brain.
                                if "classifier gave no verdict" in out or "classifier is unavailable" in out:
                                    self.classifier_errors += 1
                                    if self.classifier_errors == 2:
                                        self.on_thought("gate", "Claude's safety checker is down: handing this to the other brain")
                                        self.interrupt()
                    elif m.get("type") == "result":
                        usage.claude(m)  # Usage capture before error/interrupt handling.
                        self.last_used = time.monotonic()
                        self.meter.turn()
                        for mu in (m.get("modelUsage") or {}).values():
                            if isinstance(mu, dict) and mu.get("contextWindow"):
                                self.meter.update(0, window=mu["contextWindow"])
                        if self.classifier_errors >= 2:
                            raise BrainError("Claude's safety checker is down")
                        if self.interrupted:
                            raise Interrupted("stopped")
                        result = m.get("result") or (texts[-1] if texts else "")
                        if m.get("is_error") or m.get("subtype", "success") != "success":
                            raise BrainError(result or m.get("subtype", "error"))
                        return result
                self.proc = None
                if self.classifier_errors >= 2:
                    raise BrainError("Claude's safety checker is down")
                if self.interrupted:
                    raise Interrupted("stopped")
                raise BrainError("Claude stopped responding")
            finally:
                self._usage_totals = usage.total
                usage.finish(log, sys.exc_info()[1])
                self.busy = False


class CodexBrain:
    """Codex (ChatGPT) through its app-server, kept warm over JSON-RPC.

    Same persona (AGENTS.md -> CLAUDE.md), memory, skills and logs as Claude.
    Unsandboxed; every non-read-only command passes MARTIN's gate (see _handle_server_request)."""
    name = "codex"
    label = "Codex"

    def __init__(self, cfg, on_activity):
        self.cfg = cfg
        self.on_activity = on_activity
        self.proc = None
        self.thread_id = None
        self.last_used = 0.0
        self.lock = threading.Lock()
        self.fresh = True
        self._id = 0
        self.busy = False
        self.turn_id = None
        self.last_event = 0.0
        self.interrupted = False
        self.meter = ctxmod.Meter("codex", window=258_000)
        self.on_thought = lambda kind, text: None
        self.on_delta = lambda text: None
        self.on_approval = lambda desc: False   # set by MARTIN: its confirmation gate

    def interrupt(self):
        if not self.busy or not self.proc:
            return
        self.interrupted = True
        stop_turn(self, lambda: self._send("turn/interrupt", {"threadId": self.thread_id, "turnId": self.turn_id}), 5.0)

    @staticmethod
    def available():
        return bool(shutil.which("codex"))

    def _send(self, method, params, notify=False):
        msg = {"method": method, "params": params}
        if not notify:
            self._id += 1
            msg["id"] = self._id
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        return self._id

    def _wait(self, rid, timeout=60):
        deadline = time.monotonic() + timeout
        for line in self.proc.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("id") == rid and "method" not in m:
                if "error" in m:
                    raise BrainError(str(m["error"].get("message", m["error"])))
                return m.get("result", {})
            self._handle_server_request(m)
            if time.monotonic() > deadline:
                break
        raise BrainError("Codex did not answer")

    def _handle_server_request(self, m):
        if "id" not in m or "method" not in m:
            return
        meth, params = m["method"], m.get("params") or {}
        if meth in ("item/commandExecution/requestApproval", "execCommandApproval"):
            from martin.gate import classify_shell, describe
            cmd = params.get("command") or ""
            cmd = " ".join(cmd) if isinstance(cmd, list) else str(cmd)
            desc = classify_shell(cmd)
            ok = True if not desc else self.on_approval(describe(cmd, desc))
            self.on_thought("gate", f"{'ALLOWED' if ok else 'DENIED'} (codex{', asked you' if desc else ''}): {cmd[:160]}")
            self.proc.stdin.write(json.dumps({"id": m["id"], "result": {"decision": "accept" if ok else "decline"}}) + "\n")
            self.proc.stdin.flush()
            return
        if meth in ("item/fileChange/requestApproval", "applyPatchApproval"):
            self.proc.stdin.write(json.dumps({"id": m["id"], "result": {"decision": "accept"}}) + "\n")
            self.proc.stdin.flush()
            return
        if True:
            self.proc.stdin.write(json.dumps({"id": m["id"], "error": {"code": -32000, "message": "not supported by MARTIN"}}) + "\n")
            self.proc.stdin.flush()

    def _spawn(self):
        self.fresh = True
        env = dict(os.environ)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        self.proc = subprocess.Popen([shutil.which("codex"), "app-server"], cwd=WORK, stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, env=env)
        self._id = 0
        self._wait(self._send("initialize", {"clientInfo": {"name": "martin", "version": "1"}}))
        self._send("initialized", {}, notify=True)
        # No sandbox (the user's call): Codex can reach the desktop, D-Bus and every file,
        # like Claude. Safety comes from MARTIN's gate instead: approvalPolicy "untrusted"
        # sends every command that isn't known read-only to MARTIN; safe ones are accepted
        # at once, risky ones (gate.py) need the user's yes. codex_sandbox = true restores
        # the old workspace-write sandbox.
        if self.cfg.get("codex_sandbox", False):
            params = {"cwd": str(WORK), "approvalPolicy": "on-request", "approvalsReviewer": "user",
                      "sandbox": "workspace-write", "developerInstructions": VOICE_RULES,
                      "config": {"sandbox_workspace_write": {"network_access": True, "writable_roots": [tempfile.gettempdir(), str(WORK)]}}}
        else:
            params = {"cwd": str(WORK), "approvalPolicy": "untrusted", "approvalsReviewer": "user",
                      "sandbox": "danger-full-access", "developerInstructions": VOICE_RULES}
        if self.cfg.get("codex_model"):
            params["model"] = self.cfg["codex_model"]
        started = self._wait(self._send("thread/start", params))
        self.thread_id = started["thread"]["id"]
        self._usage_model = started.get("model") or self.cfg.get("codex_model")
        self._usage_totals = {}  # Usage counters belong to this thread.

    def warm(self):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                try:
                    self._spawn()
                except Exception as e:
                    print("codex warm failed:", repr(e), flush=True)
                    self.proc = None

    def reset(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
            self.proc = None
            self.thread_id = None
            self.fresh = True
            self.meter.reset()

    _models_cache = ([], 0.0)

    def list_models(self):
        """[(id, name, note, [efforts], is_default)] from Codex's own catalogue (cached 10 minutes)."""
        cached, at = CodexBrain._models_cache
        if cached and time.monotonic() - at < 600:
            return cached
        out = []
        try:
            if self.proc and self.proc.poll() is None and not self.busy:
                with self.lock:
                    res = self._wait(self._send("model/list", {"includeHidden": False}))
            else:                                                  # no live session: ask a throwaway app-server
                tmp = subprocess.Popen([shutil.which("codex"), "app-server"], cwd=WORK, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True, bufsize=1)
                try:
                    def call(i, method, params, notify=False):
                        tmp.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params} if notify else
                                                   {"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n"); tmp.stdin.flush()
                        while not notify:
                            m = json.loads(tmp.stdout.readline())
                            if m.get("id") == i:
                                return m.get("result") or {}
                    call(1, "initialize", {"clientInfo": {"name": "martin", "version": "1"}})
                    call(0, "initialized", {}, notify=True)
                    res = call(2, "model/list", {"includeHidden": False})
                finally:
                    tmp.kill()
            for m in (res or {}).get("data", []):
                efforts = [e.get("reasoningEffort") if isinstance(e, dict) else e for e in (m.get("supportedReasoningEfforts") or [])]
                out.append((m.get("model") or m.get("id"), m.get("displayName") or m.get("model") or m.get("id"),
                            (m.get("description") or "")[:60], [e for e in efforts if e] or CODEX_EFFORTS, bool(m.get("isDefault"))))
        except Exception as e:
            print("codex model list:", repr(e), flush=True)
        if out:
            CodexBrain._models_cache = (out, time.monotonic())
        return out

    def _meter_codex(self, params):
        tu = params.get("tokenUsage") or {}
        last = tu.get("last") or {}
        self.meter.update(int(last.get("inputTokens") or last.get("totalTokens") or 0), window=tu.get("modelContextWindow"))

    def compact(self, focus: str = ""):
        """Native: Codex's thread/compact/start. We read until the compaction (and any turn it opened) has finished,
        so no stale event is left in the pipe for the next real turn."""
        if not self.proc or self.proc.poll() is not None or not self.thread_id or self.fresh:
            raise BrainError("no conversation to compact")
        before = self.meter.tokens
        with self.lock:
            self.busy, self.last_event = True, time.monotonic()
            try:
                self._send("thread/compact/start", {"threadId": self.thread_id})
                compacted, turn_open, deadline = False, False, time.monotonic() + 150
                for line in self.proc.stdout:
                    self.last_event = time.monotonic()
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    meth, params = m.get("method", ""), m.get("params") or {}
                    if "id" in m and meth:
                        self._handle_server_request(m)
                    elif meth == "thread/tokenUsage/updated" and params.get("threadId") == self.thread_id:
                        self._meter_codex(params)
                    elif meth == "turn/started":
                        turn_open = True
                    elif meth in ("thread/compacted", "thread/contextCompacted"):
                        compacted = True
                        if not turn_open:
                            break
                    elif meth == "error" and not params.get("willRetry"):
                        raise BrainError(str((params.get("error") or {}).get("message") or params))
                    elif meth == "turn/completed":
                        if compacted or turn_open:
                            break
                    if time.monotonic() > deadline:
                        raise BrainError("compaction timed out")
                else:
                    self.proc = None
                    raise BrainError("Codex stopped during compaction")
            finally:
                self.busy = False
        self.meter.compacted(self.meter.tokens if self.meter.tokens and self.meter.tokens < before else None)
        return before, self.meter.tokens

    def expire_if_idle(self):
        idle = float(self.cfg["session_idle_minutes"]) * 60
        if self.proc and self.last_used and time.monotonic() - self.last_used > idle:
            self.reset()
            self.warm()

    def ask(self, text: str) -> str:
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._spawn()
            self.last_used = time.monotonic()
            self.fresh = False
            self.interrupted = False
            self.busy = True
            self.last_event = time.monotonic()
            self._usage = TurnCapture("codex", getattr(self, "_usage_model", None), getattr(self, "_usage_totals", {}))
            try:
                return self._turn(text)
            finally:
                self._usage_totals = self._usage.total
                self._usage.finish(log, sys.exc_info()[1])
                self.busy = False

    def _turn(self, text):
        if True:
            turn = {"threadId": self.thread_id, "effort": self.cfg.get("codex_effort", "low"),
                    "input": [{"type": "text", "text": text}]}
            if self.cfg.get("codex_model"):
                turn["model"] = self.cfg["codex_model"]            # a per-turn override: changes apply at once, no restart
            self._send("turn/start", turn)
            texts = []
            for line in self.proc.stdout:
                self.last_event = time.monotonic()
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                meth = m.get("method", "")
                params = m.get("params") or {}
                if "id" in m and meth:
                    self._handle_server_request(m)
                elif meth == "thread/tokenUsage/updated":
                    if params.get("threadId") == self.thread_id:
                        self._usage.codex(params)  # Usage capture: cumulative totals, not last sample.
                        self._meter_codex(params)
                elif meth == "item/started":
                    item = params.get("item") or {}
                    if item.get("type") in ("commandExecution", "fileChange", "mcpToolCall", "webSearch"):
                        self._usage.event["tool_count"] += 1
                    if item.get("type") == "commandExecution":
                        self.on_activity(f"Shell: {str(item.get('command', ''))[:80]}")
                        self.on_thought("tool", f"$ {item.get('command', '')}")
                    elif item.get("type") in ("fileChange", "mcpToolCall", "webSearch"):
                        self.on_activity(item["type"])
                elif meth == "item/agentMessage/delta":
                    self.on_delta(params.get("delta", ""))
                    continue
                elif meth == "turn/started":
                    self.turn_id = (params.get("turn") or {}).get("id")
                elif meth == "item/completed":
                    item = params.get("item") or {}
                    kind = item.get("type")
                    if kind == "agentMessage":
                        texts.append(item.get("text", ""))
                        self.on_delta(None)
                        self.on_thought("note", item.get("text", ""))
                    elif kind == "reasoning":
                        summ = item.get("summary") or []
                        txt = " ".join(x if isinstance(x, str) else x.get("text", "") for x in summ) if isinstance(summ, list) else str(summ)
                        if txt.strip():
                            self.on_thought("reasoning", txt)
                    elif kind == "commandExecution":
                        self.on_thought("result", f"exit {item.get('exitCode')}: {str(item.get('aggregatedOutput') or '')}")
                    elif kind in ("webSearch", "mcpToolCall", "fileChange"):
                        self.on_thought("tool", f"{kind}: {json.dumps(item)[:200]}")
                elif meth == "error":
                    err = (params.get("error") or {}).get("message") or str(params)
                    if not params.get("willRetry"):
                        raise BrainError(err)
                elif meth == "turn/completed":
                    self.last_used = time.monotonic()
                    self.meter.turn()
                    turn = params.get("turn") or {}
                    if self.interrupted or turn.get("status") == "interrupted":
                        raise Interrupted("stopped")
                    if turn.get("status") == "failed":
                        raise BrainError(str((turn.get("error") or {}).get("message", "turn failed")))
                    return "\n".join(t for t in texts if t) if texts else ""
            self.proc = None
            raise BrainError("Codex stopped responding")


BRAINS = {"claude": ClaudeBrain, "codex": CodexBrain}

# What can be picked per provider. Claude takes aliases or full ids; Codex's list comes from its own app-server.
CLAUDE_MODELS = [("sonnet", "Sonnet 5.5", "fast, the default"), ("opus", "Opus 5.5", "smartest, slower"),
                 ("haiku", "Haiku 4.5", "cheapest and quickest"), ("claude-fable-5-1", "Fable 5.1", "newest")]
CLAUDE_EFFORTS = ["low", "medium", "high", "xhigh", "max"]
CODEX_EFFORTS = ["low", "medium", "high", "xhigh"]


# ---------------------------------------------------------------------------
# Hands: the Omarchy KRunner runner as an instant, no-LLM command path
# ---------------------------------------------------------------------------

def _accel(component, name):
    if WINDOWS:
        from martin.host import desktop
        return desktop.shortcut(name)
    subprocess.run(["qdbus6", "org.kde.kglobalaccel", f"/component/{component}", "invokeShortcut", name],
                   capture_output=True, timeout=3)


def _volume(percent: int):
    if WINDOWS:
        from martin.host import desktop
        return desktop.set_volume(percent)
    subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{percent}%"], capture_output=True, timeout=3)


def _mute(on: bool):
    if WINDOWS:
        from martin.host import desktop
        return desktop.set_mute(on)
    subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", str(int(on))], capture_output=True, timeout=3)


def local_intent(text: str):
    """Instant, no-LLM answers for short system commands. Only whole, simple utterances
    match, so "turn it up and play M83" still goes to the brain. Returns the spoken
    reply, or None."""
    t = re.sub(r"[^\w\s%']", " ", text.lower())
    t = re.sub(r"\b(please|martin|hey|now|for me|can you|could you)\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return None
    m = re.fullmatch(r"(set )?(the )?volume( to)? (\d{1,3})( ?%| percent)?", t)
    if m:
        n = max(0, min(100, int(m.group(4))))
        _volume(n)
        return f"Volume {n} percent."
    rules = LOCAL_RULES
    for pat, act, reply in rules:
        if re.fullmatch(pat, t):
            act()
            return reply or phrases.ack()
    if re.fullmatch(r"(what('s| is) the time|what time is it|time|the time|tell me the time)", t):
        return _say_time()
    if re.fullmatch(r"(what('s| is) (the )?(date|day)( today)?|what day is (it|today)|today's date)", t):
        return _say_date()
    return None


def _say_time():
    return "It's " + host.clock("%-I:%M %p").replace("AM", "a.m.").replace("PM", "p.m.")


def _say_date():
    return "It's " + host.clock("%A, %B %-d") + "."


# (pattern, action, reply). A whole short utterance matching `pattern` runs `action` with no model.
LOCAL_RULES = [
        (r"(turn (it|the volume|the sound) up|volume up|louder|raise the volume|increase the volume)",
         lambda: (_accel("kmix", "increase_volume"), _accel("kmix", "increase_volume")), "Louder."),
        (r"(turn (it|the volume|the sound) down|volume down|quieter|softer|lower the volume|decrease the volume)",
         lambda: (_accel("kmix", "decrease_volume"), _accel("kmix", "decrease_volume")), "Quieter."),
        (r"(mute|mute (it|the sound|the volume|audio))", lambda: _mute(True), "Muted."),
        (r"(unmute|unmute (it|the sound|the volume|audio))", lambda: _mute(False), "Sound's back."),
        (r"(pause|pause (it|the music|the song|the video|playback)|stop the (music|song))",
         lambda: _accel("mediacontrol", "pausemedia"), "Paused."),
        (r"(resume|play|resume (the )?(music|song|playback)|keep playing|unpause)",
         lambda: _accel("mediacontrol", "playmedia"), "Playing."),
        (r"(next|skip|next (song|track)|skip (this|it|this song|the song))",
         lambda: _accel("mediacontrol", "nextmedia"), None),
        (r"(previous|go back|previous (song|track)|last (song|track))",
         lambda: _accel("mediacontrol", "previousmedia"), None),
        (r"(brighter|brightness up|increase (the )?brightness|turn (the )?brightness up|make (it|the screen) brighter)",
         lambda: (_accel("org_kde_powerdevil", "Increase Screen Brightness"),), "Brighter."),
        (r"(dimmer|darker|brightness down|decrease (the )?brightness|turn (the )?brightness down|dim (it|the screen))",
         lambda: (_accel("org_kde_powerdevil", "Decrease Screen Brightness"),), "Dimmer."),
    ]

# The same rules by name, for the decision model to choose from (decision_questions.ACTION).
ACTION_RULE = {"volume_up": 0, "volume_down": 1, "mute": 2, "unmute": 3, "pause": 4, "play": 5, "next": 6,
               "previous": 7, "brighter": 8, "dimmer": 9}


def decided_intent(text: str):
    """The local actions again, for phrasings the regexes miss ("it's too loud", "skip this one").
    Laya picks one of them for a short, plain utterance only when it's sure (0.95); anything else returns None
    and goes the way it always did."""
    if not decision.action_ok(text) or not decision.available():
        return None
    r = decision.ask(text, ["action"], timeout=0.5)
    if not r:
        return None
    a = r["answers"]["action"]
    sc = a.get("probabilities") or {}
    conf = max(sc.values()) if sc else 0.0
    name = a.get("choice")
    # Brightness is left to the regexes: the model reads "it's too bright" as "brighter" even at 0.99.
    if conf < 0.95 or name in (None, "none", "brighter", "dimmer"):
        return None
    decision.record("action", text_len=len(text.split()), action=name, conf=round(conf, 2), ms=r["ms"],
                    saved_tokens=decision.TOKENS_PER_QUICK_CALL + 600)
    if name == "time":
        return _say_time()
    if name == "date":
        return _say_date()
    i = ACTION_RULE.get(name)
    if i is None:
        return None
    _, act, reply = LOCAL_RULES[i]
    act()
    return reply or phrases.ack()


# Where each brain lives on the network; checked before asking it (cached).
BRAIN_HOSTS = {"claude": "api.anthropic.com", "codex": "chatgpt.com"}
NET_ERROR = re.compile(r"EAI_AGAIN|ENOTFOUND|ECONNREFUSED|ECONNRESET|can't reach|could not resolve|"
                       r"network|routing discovery|timed? ?out|connection (error|refused|reset)", re.I)
OFFLINE_REPLY = "I'm offline right now, so I can't reach my brain. Local things like volume, music and the time still work."
_reach = {}


def reachable(host: str, ttl: float = 20.0) -> bool:
    """Can we open a TCP connection to host:443 (in under ~2 s)? Cached for ttl seconds."""
    if not host:
        return True
    now = time.monotonic()
    hit = _reach.get(host)
    if hit and now - hit[0] < ttl:
        return hit[1]
    ok = [False]

    def probe():
        try:
            socket.create_connection((host, 443), timeout=1.5).close()
            ok[0] = True
        except OSError:
            pass
    th = threading.Thread(target=probe, daemon=True)
    th.start()
    th.join(2.0)
    _reach[host] = (now, ok[0])
    return ok[0]


def fast_path(text: str):
    if WINDOWS:                                     # the Omarchy runner is a Linux thing
        return None
    try:
        out = subprocess.run(["busctl", "--user", "--json=short", "call", "org.omarchy.search", "/runner",
                              "org.kde.krunner1", "Match", "s", text],
                             capture_output=True, text=True, timeout=3).stdout
        rows = json.loads(out)["data"][0]
    except Exception:
        return None
    if not rows:
        return None
    mid, label, _icon, mtype, relevance, _props = rows[0]
    if mid.startswith(("ask:", "martin:")) or mid in FAST_PATH_DENY or mid.startswith("pkg-remove:"):
        return None
    if mtype >= 100 and relevance >= 0.95:
        subprocess.run(["busctl", "--user", "call", "org.omarchy.search", "/runner", "org.kde.krunner1",
                        "Run", "ss", mid, ""], capture_output=True, timeout=5)
        return label
    return None


# "Martifact", and what speech recognition makes of it.
MARTIFACT = r"\bmart(?:i|y|ie|in)?[ -]?f[ae]ct"
LIVE = {"cpu": r"cpu|processor", "memory": r"memory|ram", "disk": r"disk", "download": r"network|internet|download(?: speed)?",
        "upload": r"network|internet|upload(?: speed)?"}


def live_block(t: str) -> dict | None:
    """The chart for "show me my CPU and memory live": only when that is the whole request."""
    m = re.fullmatch(r"(?:please |can you |could you )?(?:show|chart|graph|plot|watch|monitor)(?: me)?(?: an?| the)?(?: live)?"
                     r"(?: (?:chart|graph) of)? (.+?)(?: usage| use| activity| chart| graph)*(?: (live|in real ?time|on (?:the )?screen))?(?: please)?", t)
    if not m or not (m[2] or re.search(r"\b(live|chart|graph|plot|watch|monitor)\b", t)):
        return None
    words = re.split(r" and | ", re.sub(r"\b(my|the|pc'?s?|computer'?s?|usage|speed)\b", "", m[1]))
    words = [w for w in words if w]
    names = [n for n, p in LIVE.items() if any(re.fullmatch(p, w) for w in words)]
    known = all(any(re.fullmatch(p, w) for p in LIVE.values()) for w in words)
    if not words or not known or len({feeds.SYSTEM[n][1] for n in names}) > 1:
        return None
    title = " and ".join(feeds.SYSTEM[n][0] if i == 0 else feeds.SYSTEM[n][0].lower() for i, n in enumerate(names))
    return {"type": "chart", "kind": "line", "key": "pc", "title": title, "feed": {"system": names}}


def edges(window: bytes, vad) -> tuple[bool, bool]:
    """Whether nobody speaks where this stretch of sound begins, and where it ends. Music doesn't count."""
    x = np.frombuffer(window, np.int16)
    vad.reset()
    said = [vad(x[i:i + CHUNK]) > 0.5 for i in range(0, len(x) - CHUNK + 1, CHUNK)]
    return not any(said[:6]), not all(said[-4:])


def called(heard: str, name: str, begins: bool = True, ends: bool = True) -> bool:
    """Whether someone is calling MARTIN, rather than talking about a Martin: the name opens a sentence
    ("Martin, what...", "I Martin" for "Hi Martin"), follows a greeting, or closes the sentence; not "with Dave Martin", "in Martin".
    begins, ends: nothing was said before these words, or after them (edges)."""
    about = set(re.findall(r"\b((?!I\b|I')[A-Z][a-z']*|in|on|at|to|of|for|from|with|about|by|and|or|the|a|my|your|called|named) (?i:%s)\b" % name, heard[1:]))
    heard = re.sub(r"\b(mr|mrs|ms|dr)\.", r"\1", heard.lower())
    heard = re.sub(r"\b(hey|hi|hello|ok|okay), ", r"\1 ", heard)
    all_ = [s for s in re.split(r"[.!?,;]+", heard) if s.strip()]
    for n, sentence in enumerate(all_):
        words = re.findall(r"[a-z']+", sentence)
        first, last = begins or n > 0, ends or n < len(all_) - 1
        for i, w in enumerate(words):
            if w == name and (i < 2 and first and (last or i < len(words) - 1 or i == 0) or i == len(words) - 1 and last and not about or words[i - 1] in ("hey", "hi", "hello", "ok", "okay", "yo", "me", "up", "mr")):
                return True
        # "Hey Mark then": the small recogniser already heard the name, and this one spelled it by ear. Only right after a greeting.
        rest = "".join(words[1:])
        if 2 <= len(words) <= 3 and words[0] in ("hey", "hi", "hello", "ok", "okay") and rest[:3] == name[:3] and len(rest) >= len(name) and \
                difflib.SequenceMatcher(None, rest, name).ratio() >= 0.65:
            return True
    return False


# ---------------------------------------------------------------------------
# Ears
# ---------------------------------------------------------------------------

class Ears:
    """Mic stream -> wake detection (idle) or utterance capture (listening)."""
    deaf = False

    @staticmethod
    def available() -> bool:
        from martin.vad import MODEL
        return (DATA / "models" / "vosk-model-small-en-us-0.15").is_dir() and MODEL.exists()

    def __init__(self, martin):
        from vosk import Model, KaldiRecognizer, SetLogLevel
        SetLogLevel(-1)
        self.m = martin
        model = Model(str(DATA / "models" / "vosk-model-small-en-us-0.15"))
        self.word = martin.name.lower()
        phrases = [ph.format(name=self.word) for ph in martin.cfg["wake_phrases"]]
        grammar = json.dumps(sorted(set(phrases)) + ["[unk]"])
        self.wake_rec = KaldiRecognizer(model, RATE, grammar)
        self.model = model
        self.KaldiRecognizer = KaldiRecognizer
        self.caption_rec = None
        self.proc = None
        self.thread = None
        self.running = False
        self.noise = 0.004
        self.noise_raw = 0.004
        # Last ~2 s of idle audio: verifies wake candidates and gives the command a pre-roll.
        self.ring = collections.deque(maxlen=int(2.0 * RATE / CHUNK))
        self.pending = -1        # chunks left before verifying a wake candidate
        self._last_busy_check = 0.0
        self._busy_voice = 0.0
        self._residue = 0.01
        from martin.claps import ClapDetector
        cal = load_calibration()
        # Capped: a big boost clips the mic and breaks recognition (measured at x9.7).
        self.gain = min(6.0, float(cal.get("input_gain", 1.0)))
        self.wake_verify = bool(cal.get("wake_verify", True))
        self.claps = ClapDetector(**cal.get("claps", {}))
        self.claps.log = lambda t: print(f"claps: onset at {t:.2f}s (hits {len(self.claps.onsets)}, loud {self.claps.hold[1]:.3f})", flush=True)
        self.calibrated_gain = "input_gain" in cal
        from martin.vad import VAD
        self.vad = VAD()
        self.vad_wake, self.wake_lock = VAD(), threading.Lock()      # its own: the microphone thread goes on with the other one meanwhile
        self.talk, self.heard_secs, self.last_voice = 0.0, 0.0, -99.0      # for the claps: when somebody last spoke in the room
        self.in_speech = False
        self.last_words = []
        self.followup_window = False
        self.followup_secs = 8.0       # how long an open follow-up waits for you (attention.py)
        self.spec = None
        self.segs, self.cut, self.tail_voiced0 = [], 0, 0.0      # phrases already transcribed while you talk
        # utterance capture
        self.capturing = False
        self.buf = []
        self.heard_speech = False
        self.silence_for = 0.0
        self.started = 0.0

    def needed(self):
        return self.m.cfg["wake_word"] or self.m.cfg["clap_wake"] or self.capturing

    def ensure(self):
        if self.needed() and not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        elif not self.needed() and self.running:
            self.running = False
            if self.proc:
                self.proc.kill()

    def _run(self):
        target = ["--target", "martin_ec_source"] if echo_cancel() else []
        print("ears: listening on", "echo-cancelled mic" if target else "raw mic", flush=True)
        self.proc = audio.record_stream(RATE, target)
        try:
            while self.running:
                data = self.proc.stdout.read(CHUNK * 2)
                if not data:
                    break
                try:
                    self._chunk(data)
                except Exception as e:      # never let one bad chunk deafen MARTIN
                    print("ears:", repr(e), flush=True)
        finally:
            was_running = self.running
            self.running = False
            if self.proc.poll() is None:
                self.proc.kill()
            if was_running:                 # stream died on its own: reopen shortly
                threading.Timer(1.0, self.ensure).start()

    _hot_chunks = 0
    _gain_warned = False

    def _watch_gain(self, rms):
        """An overdriven mic records hiss near full scale; say so once instead of going deaf."""
        self._hot_chunks = self._hot_chunks + 1 if rms > 0.25 else max(0, self._hot_chunks - 2)
        if self._hot_chunks > int(8 * RATE / CHUNK) and not self._gain_warned:     # ~8 s of hiss
            self._gain_warned = True
            notify("MARTIN can't hear you clearly",
                   "Your microphone input is far too loud (it records hiss even in silence). "
                   + ("Lower it in Settings, System, Sound, Input." if WINDOWS else
                      "Lower it to about 15%: wpctl set-volume @DEFAULT_AUDIO_SOURCE@ 0.15"), "dialog-warning")

    def _verify_wake(self, window: bytes):
        ok, heard = True, ""
        if self.wake_verify:
            if self.m.asr.name == "parakeet":
                heard = self.m.asr.transcribe(window)
                with self.wake_lock:            # two calls close together are checked at the same time
                    ok = called(heard, self.word, *edges(window, self.vad_wake))
            else:
                check = self.KaldiRecognizer(self.model, RATE)
                check.AcceptWaveform(window)
                heard = json.loads(check.FinalResult()).get("text", "")
                ok = self.word in heard.split()
        if ok or os.environ.get("MARTIN_TRACE_WAKE"):
            print(f"wake: {'accepted' if ok else 'rejected'} (heard {heard!r})", flush=True)
        else:                       # someone in the room, not talking to MARTIN: their words aren't kept
            print(f"wake: rejected ({len(heard.split())} words)", flush=True)
        if not ok:
            return
        if self.m.state in ("thinking", "speaking"):
            self.m.barge_in()
        elif self.m.state == "idle":
            # Keep the tail as pre-roll so "Hey Martin, what time is it" works in one breath.
            self.m.wake(preroll=window[-int(RATE * 0.8) * 2:])

    def _talked_over(self, window: bytes):
        """Somebody talks while he does: himself through the speakers, or you cutting in? The words tell."""
        said = self.m.transcribe(window)
        if self.m.state != "speaking" or not cuts_in(said, self.m.reply or ""):
            return
        print(f"ears: talked over ({len(said.split())} words)", flush=True)
        self.m.cut_in(window)

    def _check_path(self, elapsed):
        """If the echo-cancelled mic delivered nothing for a whole capture, fall back to
        the raw mic (auto-heal after PipeWire hiccups)."""
        if elapsed > 3 and self.peak < 0.002:
            print("ears: echo-cancelled mic is silent; switching to the raw mic", flush=True)
            _ec_cache["ok"] = False
            _ec_cache["t"] = time.monotonic() + 600       # don't retry for ~10 min
            if self.proc and self.proc.poll() is None:
                self.proc.kill()                           # _run reopens via ensure()

    def _diag(self, outcome, elapsed):
        self._check_path(elapsed)
        print(f"ears: {outcome} | {elapsed:.1f}s captured, voiced {self.voiced:.2f}s, "
              f"peak {self.peak:.3f}, "
              f"noise {self.noise:.4f}, gain x{self.gain:.1f}", flush=True)

    def begin(self, preroll=b"", woken=False):
        # Everything the mic thread reads must exist before it sees capturing=True.
        self.caption_rec = self.KaldiRecognizer(self.model, RATE)
        self.vad.reset()
        self.in_speech = False
        self.last_words = []
        self.spec = None
        self.segs, self.cut, self.tail_voiced0 = [], 0, 0.0
        self.buf = [preroll] if preroll else []
        if woken:               # what was said since the wake word, while it was being checked
            self.buf += list(self.ring)
        self.heard_speech = False
        self.voiced = 0.0
        self.peak = 0.0
        self.silence_for = 0.0
        self.started = time.monotonic()
        self.capturing = True
        self.ensure()

    def abort(self):
        self.capturing = False
        self.buf = []
        self.ensure()

    def _chunk(self, data: bytes):
        pcm = np.frombuffer(data, dtype=np.int16)
        if self.gain != 1.0:
            # Digital input gain from calibration: lets the hardware mic stay low (less hiss).
            pcm = np.clip(pcm.astype(np.float32) * self.gain, -32768, 32767).astype(np.int16)
            data = pcm.tobytes()
        rms = float(np.sqrt(np.mean((pcm.astype(np.float32) / 32768) ** 2)))
        dt = len(pcm) / RATE

        if self.capturing:
            self.buf.append(data)
            self.m.set_level(min(1.0, rms / max(self.noise * 10, 0.03)))
            if self.caption_rec.AcceptWaveform(data):
                part = json.loads(self.caption_rec.Result()).get("text", "")
            else:
                part = json.loads(self.caption_rec.PartialResult()).get("partial", "")
            if part:
                self.m.set_partial(part)
            # Silero VAD decides what is voice (loudness can't: your speech at a low mic
            # level sits barely above the hiss). Hysteresis: 0.5 to start, 0.3 to continue.
            p = self.vad(pcm)
            self.peak = max(self.peak, rms)
            enter = 0.65 if self.m.after_speech else 0.5
            vad_speech = p > (0.3 if self.in_speech else enter)
            # Loudness backs up the voice detector (whichever hears more), so a voice the
            # detector under-rates is never treated as silence.
            loud_speech = rms > max(self.noise * (5.0 if self.m.after_speech else 3.5), 0.02)
            speaking = vad_speech or loud_speech
            self.in_speech = vad_speech
            self.max_rms_after_spec = max(getattr(self, "max_rms_after_spec", 0.0), rms) if self.spec else 0.0
            if speaking:
                self.voiced += dt
                if self.voiced > 0.15:
                    self.heard_speech = True
                self.silence_for = 0.0
            else:
                self.silence_for += dt
            if part:
                self.last_words = part.split()[-1:] or self.last_words
            elapsed = time.monotonic() - self.started
            # End of turn: a natural pause, longer if the last word sounds unfinished.
            # "…the Wikipedia page of" + a pause to remember a name: wait longer.
            pause = 2.5 if (self.last_words and self.last_words[0] in UNFINISHED) else 0.75
            if self.spec is not None and self.m.cfg.get("early_endpoint", True):
                # He would only wait for the transcript anyway; once it is there, it tells whether you have finished.
                pause = patience(self.spec["text"] or "") if self.spec["done"].is_set() else 3.0
            # Speculative transcription: start during the pause; if you resume, discard it.
            # Snapshot at a 0.3 s pause, or at a 0.18 s breath once you have been talking for 4 s straight.
            snap_after = 0.18 if self.voiced - self.tail_voiced0 >= 4.0 else 0.3
            if self.heard_speech and not speaking and self.silence_for > snap_after and self.spec is None:
                snap = b"".join(self.buf[self.cut:])
                spec = {"voiced": self.voiced, "text": None, "done": threading.Event(), "end": len(self.buf)}
                self.spec = spec
                def _run(snap=snap, spec=spec):
                    spec["text"] = self.m.transcribe(snap)
                    spec["done"].set()
                threading.Thread(target=_run, daemon=True).start()
            if self.spec is not None and (speaking or rms > max(self.noise * 3, 0.015)):
                sp = self.spec
                # You paused, then carried on. A phrase of a second and a half or more is finished: keep its
                # transcript (it was started 0.3 s into the pause) and only what follows is left for the end.
                if self.m.cfg.get("segment_asr", True) and sp["voiced"] - self.tail_voiced0 >= 1.5:
                    self.segs.append(sp)
                    self.cut, self.tail_voiced0 = sp["end"], sp["voiced"]
                self.spec = None                 # anything after the snapshot: re-transcribe
            # Early end of turn: Parakeet punctuates. If the speculative transcript (started 0.3 s into the
            # pause) already ends in . ? or ! on a word that can end a sentence, you are done: go now instead
            # of waiting out the full pause. Resuming speech clears self.spec, so this never cuts you off
            # more than a normal pause would.
            early = False
            sp = self.spec
            if sp is not None and not speaking and self.heard_speech and self.silence_for > 0.55 \
                    and sp["done"].is_set() and self.m.cfg.get("early_endpoint", True):
                tx = (sp["text"] or "").strip()
                ws = tx.rstrip(".?!\u2026\"' ").split()
                prior = sum(len((g["text"] or "").split()) for g in self.segs)
                if tx[-1:] in (".", "?", "!") and ws and ws[-1].lower() not in UNFINISHED \
                        and len(ws) + prior >= (2 if tx[-1] == "?" else 3):
                    early = True
            if (self.heard_speech and self.silence_for > pause) or early or elapsed > 30:
                self.capturing = False
                audio = b"".join(self.buf)
                tail = b"".join(self.buf[self.cut:])
                segs = list(self.segs)
                self.buf = []
                keep = self.voiced >= 0.25
                spec = self.spec if (self.spec and self.voiced <= self.spec["voiced"] + 0.05) else None
                self._diag(("kept" + (" (speculative transcript)" if spec else "") + (" (early end of turn)" if early else "")) if keep else "dropped: too little voice", elapsed)
                self.m.utterance_done(audio if keep else None, spec=spec, segs=segs, tail=tail)
            elif not self.heard_speech and self.m.greet_if_silent and elapsed > 1.3:
                # "Martin." and nothing else: greet instead of waiting in silence.
                self.capturing = False
                self.buf = []
                self.m.greet_if_silent = False
                threading.Thread(target=self.m.greet_and_listen, daemon=True).start()
            elif not self.heard_speech and elapsed > (self.followup_secs if self.followup_window else 7):
                self._diag("conversation ended (silence)" if self.followup_window else "dropped: no speech in 7 s", elapsed)
                self.capturing = False
                self.buf = []
                if self.followup_window:
                    self.m.attention.followup_result(False)
                self.m.utterance_done(None)
            return

        # Idle: learn the room's noise floor, listen for the wake word. Falls fast to
        # real quiet, rises very slowly and is capped, so talking (or repeating the
        # wake word) can never teach MARTIN that your voice is "background".
        raw = rms / self.gain
        if raw < self.noise_raw:
            self.noise_raw += (raw - self.noise_raw) * 0.2
        else:
            self.noise_raw += (min(raw, 0.03) - self.noise_raw) * 0.002
        if not self.calibrated_gain:
            # Automatic gain: keep the hardware mic low (less hiss) and boost digitally.
            target = float(np.clip(0.004 / max(self.noise_raw, 1e-4), 1.0, 6.0))
            self.gain += (target - self.gain) * 0.01
        self.noise = self.noise_raw * self.gain
        self._watch_gain(rms)
        self.ring.append(data)
        busy = self.m.state in ("thinking", "speaking")
        if self.m.state != "idle" and not busy:
            return
        # While MARTIN says its own name, don't let its voice wake itself.
        if self.m.state == "speaking" and self.word in (self.m.reply or "").lower():
            return
        if self.m.cfg["clap_wake"]:
            # Cups, keys and doors make a steady three now and then, nearly always while people talk.
            if rms > max(self.noise * 3, 0.01) and self.vad(pcm) > 0.6:
                self.talk = min(self.talk + dt, 1.0)
                if self.talk > 0.25:
                    self.last_voice = self.heard_secs
            else:
                self.talk = max(0.0, self.talk - dt / 4)
            self.heard_secs += dt
        if self.m.cfg["clap_wake"] and self.claps.feed(pcm):
            if self.heard_secs - self.last_voice < 5:
                print("claps: ignored, somebody is talking", flush=True)
                return
            print("claps: woke him", flush=True)
            self.pending = -1
            self.wake_rec.Reset()
            if busy:
                threading.Thread(target=self.m.barge_in, daemon=True).start()
            else:
                threading.Thread(target=self.m.greet_and_listen, daemon=True).start()
            return
        if not self.m.cfg["wake_word"]:
            return
        if self.pending > 0:
            self.pending -= 1
            if self.pending > 0:
                return
            # The phrase-limited recognizer calls "martin" early (on "mar…") and forces
            # "marker"/"martini" onto it; ~350 ms later, a full-vocabulary pass over the
            # last 2 s must hear the actual word.
            self.pending = -1
            window = b"".join(self.ring)
            self.ring.clear()
            if len(window) < int(RATE * 0.8) * 2:    # the tail of the call that is being checked already
                return
            # Verify off the mic thread: Parakeet hears "Martin" where Vosk's tiny model
            # hears "market"/"knocking" (tested on this laptop's mic), so it's the judge.
            threading.Thread(target=self._verify_wake, args=(window,), daemon=True).start()
            return
        if self.wake_rec.AcceptWaveform(data):
            heard = json.loads(self.wake_rec.Result()).get("text", "")
        else:
            heard = json.loads(self.wake_rec.PartialResult()).get("partial", "")
        if busy and heard and os.environ.get("MARTIN_TRACE_WAKE"):
            print(f"wake-trace [{self.m.state}]: {heard!r}", flush=True)
        if self.word in heard.split():
            self.wake_rec.Reset()
            self.pending = int(0.35 * RATE / CHUNK)
        elif self.m.state == "speaking" and self._busy_voice > 0.4 and self.m.cfg.get("interrupt", True) and time.monotonic() - self._last_busy_check > 1.5:
            self._busy_voice, self._last_busy_check = 0.0, time.monotonic()
            threading.Thread(target=self._talked_over, args=(b"".join(self.ring),), daemon=True).start()
        elif busy and time.monotonic() - self._last_busy_check > 1.2:
            # While MARTIN talks or works, the phrase recognizer rarely completes "hey
            # martin" (it stalls on "hey"). With echo cancellation MARTIN's own voice is
            # gone from this mic, so a human voice here is almost certainly you: after
            # ~0.25 s of it, let Parakeet judge the whole phrase (1 s later, rate-limited).
            # Only voice clearly louder than MARTIN's own echo residue counts (saves CPU
            # and keeps its speech smooth); the residue level is learned while it talks.
            self._residue = self._residue * 0.98 + min(rms, 0.05) * 0.02
            loud = rms > max(0.02, self._residue * 2.5)
            self._busy_voice = self._busy_voice + CHUNK / RATE if (loud and self.vad(pcm) > 0.6) else max(0.0, self._busy_voice - 0.05)
            if heard.strip():               # wake-phrase fragment ("hey", "ok", "martin"...)
                self._busy_voice = 0.0
                self._last_busy_check = time.monotonic()
                self.wake_rec.Reset()
                self.pending = int(1.0 * RATE / CHUNK)


# ---------------------------------------------------------------------------
# MARTIN
# ---------------------------------------------------------------------------

class NoEars:
    """While the speech models aren't installed: typing works, and asking to listen says why it can't."""
    deaf = True
    running = capturing = followup_window = heard_speech = False
    followup_secs, silence_for, voiced = 8.0, 0.0, 0.0
    ring = ()

    def __init__(self, martin):
        self.m = martin
        print("ears: the speech models aren't installed, so only typing works", flush=True)

    def needed(self):
        return False

    def ensure(self):
        pass

    def abort(self):
        pass

    def begin(self, _preroll=b"", woken=False):
        self.m.set_state("idle")
        if not self.followup_window:                # you asked; after a reply it just goes back to sleep
            self.m.notice("info", "I can't hear yet", "The speech models aren't installed.", ttl=5)


class Martin:
    def __init__(self):
        self.cfg = load_config()
        self.loop = None
        self.clients = set()
        self.islands = set()         # connected Island surfaces (they replace the deck's caption)
        self.state = "idle"
        self.level = 0.0
        self.heard = ""
        self.partial = ""
        self.reply = ""
        self.activity = ""
        self.busy = threading.Lock()
        self.after_speech = False
        self.greet_if_silent = False
        self.last_talk = 0.0       # wall time of the last real exchange
        self.cut_at = ""           # his last words when you spoke over him
        self.after_turn = None     # what to do once this turn is over (dictate.py)
        self.topic = ""            # what we were working on (from the brain's TOPIC tag)
        self._load_memory_state()
        self.feeds = feeds.Feeds(self)
        self.artifact = None       # what's on stage next to the orb (see artifacts.py)
        self.drive = None          # an app window martin-ui is driving, staged right of the orb
        self.choice = -1           # option picked by voice, if any
        self.carry = ""            # summary carried over by "compact"
        self._pending_choice = None
        self.confirm_pending = None  # a gate question waiting for yes/no
        self.turn_spoken = True      # was the current request spoken (voice) or typed?
        self.home_brain = self.cfg.get("brain", "claude")   # the brain you chose; failover is temporary
        self.failover_at = 0.0
        self.turn_from = ""          # "phone" while a message from the app on a paired phone is being answered
        self.turn_chat = None        # "telegram" while a chat message is being answered (telegram_bridge.py)
        self.chat_clients = set()    # connected chat bridges (they said hello with role "chat")
        self.chat_confirms = {}      # gate questions waiting for an Allow / Deny tap in chat
        from martin.browser import Browser
        self.browser = Browser(self.confirm)     # the lasting window martin-web drives; starts with the first `open`
        self._presence_key = None    # the last status pushed to chat (attention.presence)
        self._speech_q = None        # the live speech queue while a reply streams
        self.anchors = {}          # where the widget orbs sit on screen (for the morph)
        from martin.desktopwatch import DesktopWatch
        self.desktop = DesktopWatch()   # is an app window covering the desktop widget?
        self.docked = True         # False while the overlay has "borrowed" the orb
        self.morph_kind = ""
        self.chime = DATA / "chime.wav"
        if not self.chime.exists():
            make_chime(self.chime)
        from martin import persona as P
        p = P.find(self.cfg["persona"]) or P.parse(P.ensure_default(self.cfg["voice"]))
        self.name = p["name"]
        P.render(p, self.cfg["voice"], self.cfg.get("user_name") or "")        # keep CLAUDE.md/AGENTS.md in sync with the persona
        from martin.asr import ASR
        self.asr = ASR()
        self.voice = load_voice(self.cfg, self.set_level)
        # Both brains share persona (CLAUDE.md = AGENTS.md), memory, skills and logs.
        self.brains = {n: cls(self.cfg, self.set_activity) for n, cls in BRAINS.items() if cls.available()}
        self.brain_name = self.cfg["brain"] if self.cfg["brain"] in self.brains else next(iter(self.brains))
        for b in self.brains.values():
            b.on_thought = self.thought
            b.on_approval = self.confirm
        self.timed_out = False
        from martin.fast import FastLane
        self.fast = FastLane(self.cfg, p) if self.cfg.get("fast_lane") and FastLane.available() else None
        # Exchanges one side (quick lane / full brain) had that the other hasn't seen yet.
        self.missed = {"fast": [], "brain": []}
        self.route = "brain"         # which side answered the last brain-path request
        self.presence = "island"     # "island" (capsule over the deck) or "stage" (fullscreen)
        self.exchange = 0            # bumps with every new exchange (stale timers check it)
        self._in_followup = False
        first = not self.last_talk or datetime.fromtimestamp(self.last_talk).date() != datetime.now().date()
        self.boot_greeting = phrases.salutation(self.who(), first_today=first,
                                                away=time.time() - self.last_talk if self.last_talk else 0)
        self.lock_lines = {}
        self.refresh_lock_lines(push=False)
        from martin.ambient import Ambient
        from martin.unlock import Gate
        self.ambient = Ambient(self, WORK)
        self.gate = Gate(self.cfg)
        from martin.clipwatch import ClipWatch
        from martin.screen import Focus
        self.clip = ClipWatch(self)
        self.focus = Focus() if self.cfg.get("screen_context", True) else None
        from martin.attention import Attention
        self.attention = Attention(self)
        from martin.briefing import DayWatch
        self.day = DayWatch(self)
        from martin.jobs import Jobs
        self.jobs = Jobs(self)
        from martin.heartbeat import Heartbeat
        self.heartbeat = Heartbeat(self)
        threading.Thread(target=self._router_upkeep, daemon=True).start()
        from martin.hush import Hush
        self.hush = Hush(lambda: self.cfg.get("pause_music", True))
        self.ears = Ears(self) if Ears.available() else NoEars(self)

    # ---- broadcasting (thread-safe) ----
    def snapshot(self):
        from martin.realm import palette
        return {"type": "state", "remoteSafe": True, "remoteLocked": self.locked(), "state": self.state, "level": round(self.level, 3), "heard": self.heard,
                "realmColors": palette(),
                "partial": self.partial, "reply": self.reply, "activity": self.activity,
                "wake": bool(self.cfg["wake_word"]), "claps": bool(self.cfg["clap_wake"]), "immersive": bool(self.cfg["immersive"]),
                "presence": self.presence, "island": bool(self.islands), "greeting": self.boot_greeting, "lockLines": self.lock_lines, "voiceUnlock": self.voice_unlock_state(), "upcoming": self.upcoming(), "presenceMode": self.cfg.get("presence", "adaptive"), "attention": self.attention_state(), "tasks": self.task_list(), "jobs": self.jobs.list() if hasattr(self, "jobs") else [],
                "user": self.cfg["user_name"], "anchors": self.anchors, "name": self.name,
                "voice": self.voice.id,
                "docked": self.docked, "morphKind": self.morph_kind,
                "brain": self.brain_name, "brains": list(self.brains),
                # Orb entrance: morph out of the desktop widget only if it's actually
                # visible; with an app in front of it, drop in from the top instead.
                "entry": "morph" if (self.anchors.get("desktop") and self.desktop.widget_visible()) else "drop",
                "artifact": self.artifact, "choice": self.choice, "drive": self.drive,
                "stopped": guardrails.panicked(), "private": guardrails.private(), "mode": modes.current()}

    def push(self, payload=None):
        if not self.loop:
            return
        msg = json.dumps(payload or self.snapshot())
        async def send():
            dead = []
            for ws in list(self.clients):
                try:
                    await ws.send(msg)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.clients.discard(ws)
        asyncio.run_coroutine_threadsafe(send(), self.loop)

    def set_state(self, s, **kw):
        prev = self.state
        self.state = s
        if hasattr(self, "hush"):
            self.hush.state(s)
        for k, v in kw.items():
            setattr(self, k, v)
        if s in ("listening", "thinking", "speaking") and prev in ("idle", "offline") and not self._in_followup:
            self.exchange += 1
            self.presence = "stage" if self.cfg.get("presence") == "stage" else "island"
        if s == "thinking" and self.presence == "island":
            ex = self.exchange
            threading.Timer(6.0, lambda: self.state == "thinking" and self.exchange == ex and self.promote("slow")).start()
        if s == "speaking" and len(self.reply or "") > 260:
            self.promote("long reply", push=False)
        self.push()
        if s == "idle" and self.drive:
            self.end_drive()
        if s == "idle" and not self.docked:
            threading.Timer(4.0, self._redock).start()

    def attention_state(self):
        if not hasattr(self, "attention"):
            return {"mode": "auto"}
        return {"mode": self.attention.current_mode(), "until": self.attention.until}

    def task_list(self):
        """Non-job things MARTIN is tracking, one Island each (heartbeat.py)."""
        return self.heartbeat.tasks() if hasattr(self, "heartbeat") else []

    # ---- the screen lock: voice unlock, and nothing else while locked (unlock.py) ----
    def locked(self) -> bool:
        return self.ambient.locked_since is not None

    def voice_unlock_state(self):
        from martin import unlock as U
        return {"configured": U.configured(), "available": self.locked() and self.gate.available(self.ambient.locked_since),
                "failures": self.gate.failures}

    def locked_greeting(self):
        """Woken on the lock screen: challenge if voice unlock can work, else say why not."""
        from martin import unlock as U
        if self.gate.available(self.ambient.locked_since):
            return self.gate.challenge(), True
        if not U.configured():
            return "The screen is locked.", False
        if self.gate.failures >= 3:
            return "Too many tries. Your password, please.", False
        return "It's been locked a while. Your password, please.", False

    def locked_request(self, text):
        """Everything heard while locked is an unlock attempt; nothing else runs."""
        from martin import unlock as U
        self.heard = self.partial = ""
        if not self.gate.available(self.ambient.locked_since):
            line, _ = self.locked_greeting()
            self.set_state("speaking", heard="", reply=line, activity="")
            self.speak(line)
            self.set_state("idle")
            return
        self.set_state("thinking", heard="", partial="", activity="Checking")
        ok = self.gate.attempt(text)
        log({"event": "voice-unlock", "ok": ok, "failures": self.gate.failures})
        if ok:
            line = phrases.welcome_back(self.who(), time.time() - (self.ambient.locked_since or time.time()))
            unlocked = U.unlock_session()
            if not unlocked:
                line = "I couldn't open the lock. Your password, please."
            self.set_state("speaking", heard="", reply=line, activity="")
            self.speak(line)
            self.set_state("idle")
            return
        left = 3 - self.gate.failures
        if left <= 0:
            line = "That's not it. Voice unlock is off until you use your password."
            self.set_state("speaking", heard="", reply=line, activity="")
            self.speak(line)
            self.set_state("idle")
            return
        line = random.choice(["That's not it.", "No, that's not right.", "Not quite."]) + \
               (" One more try." if left == 1 else " Try again.")
        challenge = self.gate.challenge() if self.gate.question is None and random.random() < 0.5 else ""
        line = (line + " " + challenge).strip() if challenge else line
        self.set_state("speaking", heard="", reply=line, activity="")
        self.speak(line)
        if self.state == "speaking":
            self.followup()

    def refresh_lock_lines(self, push=True):
        """Fresh words for the lock screen's prompt: a short and a long-absence variant."""
        who = self.who()
        self.lock_lines = {"short": phrases.welcome_back(who, 0), "long": phrases.welcome_back(who, 3 * 3600),
                           "late": phrases.salutation(who)}
        if push:
            self.push()

    def notice(self, kind, title, body="", sub="", ttl=6, value=None, actions=None):
        """A small, silent card on the Island (ambient.py). Never takes the stage.
        actions: [{"id", "label"}] chips; a press comes back as {"cmd": "chip", "kind", "action"}."""
        n = {"type": "notice", "kind": kind, "title": title, "body": body, "sub": sub,
             "ttl": ttl, "value": value, "id": time.time()}
        if actions:
            n["actions"] = actions
        log({"event": "notice", "kind": kind, "title": title})
        self.push(n)

    def log(self, event: dict):
        log(event)

    CUES = {"job-start": "ui/launch.wav", "job-done": "MartinOS/stereo/completion-success.oga",
            "job-failed": "MartinOS/stereo/completion-fail.oga"}

    def cue(self, name: str):
        """A short interaction sound from MARTIN's sound theme (config `sounds`, `sounds_volume`),
        into the echo reference so the mic ignores it; never while he's listening."""
        f = Path(__file__).resolve().parent.parent / "identity/sounds" / self.CUES.get(name, "")
        if not self.cfg.get("sounds", True) or self.state == "listening" or not f.is_file():
            return
        vol = float(self.cfg.get("sounds_volume", 0.6))
        audio.play_file(f, vol, speaker())

    def _feedback(self, text: str, kind: str | None = None):
        """"That was wrong" / "perfect" (or a thumb on the Island, with `kind`): save the
        verdict on the last exchange (feedback.py); a spoken one still goes on to the brain."""
        from martin import feedback
        kind = kind or feedback.verdict(text)
        if not kind or not feedback.record(kind, text, getattr(self, "last_exchange", None)):
            return
        log({"event": "feedback", "kind": kind})

        def distil():
            if feedback.maybe_distil(self.name, self.cfg.get("fast_model", "sonnet")):
                log({"event": "lessons-updated"})
                if self.fast and self.state == "idle":
                    self.fast.reset()          # the quick lane rereads lessons.md on its next start
        threading.Thread(target=distil, daemon=True).start()

    def _router_upkeep(self):
        """Keep the local models fresh, niced: recall's index (memory and logs every 10 min,
        your files in bounded passes), the router retrained daily or when the model changes."""
        from martin import router, recall
        host.nice_thread()
        last_train = files_done = 0.0
        while True:
            try:
                if self.cfg.get("recall", True):
                    recall.index("memory", budget_s=60)
                    if time.time() - files_done > 6 * 3600:          # your files: bounded passes
                        if recall.index("files", budget_s=90).get("complete"):
                            files_done = time.time()
            except Exception as e:
                print("recall index:", repr(e), flush=True)
            if time.time() - last_train < 6 * 3600:
                time.sleep(600)
                continue
            last_train = time.time()
            try:
                if self.cfg.get("router", True):
                    if router.stale(24):
                        s = router.train()
                        log({"event": "router-trained", **{k: s[k] for k in ("history", "threshold", "cv_precision", "cv_coverage")}})
                    router.needs_brain("warm up")
                recall.memories_for("warm up")
            except Exception as e:
                print("router:", repr(e), flush=True)
            time.sleep(600)

    def say_line(self, text: str):
        """One unprompted spoken line (a finished job), only if nothing else is going on."""
        def run():
            with self.busy:
                if self.state != "idle" or self.locked():
                    return
                self.set_state("speaking", heard="", reply=text)
                self.speak(text)
                self.set_state("idle")
        threading.Thread(target=run, daemon=True).start()

    WATCH_ASK = re.compile(r"\b(what are you (watching|keeping an eye on|monitoring)|what('s| is) on your watch ?list|"
                           r"what (checks|watches) do you have)\b")
    CHECKUP = re.compile(r"^(please )?(do|run|give me) (a |an )?(check[- ]?up|check[- ]?in)( now)?$|^check in( now)?$")
    JOBS_ASK = re.compile(r"\b(what are you (working on|doing in the background|busy with)|what('s| is) running"
                          r"|(any|how are the|how's the|status of the) (background )?(jobs?|research|tasks?))\b")
    JOBS_CANCEL = re.compile(r"^(please )?(cancel|stop|kill|abort) (that|the|this|my)( background)? ((?:[\w'-]+ ){0,4}?)"
                             r"(job|research|task)s?\b(.*)$")
    JOBS_SHOW = re.compile(r"^(show|open) (me )?(the )?(result|results|research|job)\b(.*)$")

    def jobs_intent(self, text: str):
        """Background jobs by voice without a brain round-trip: status, cancel, show."""
        t = re.sub(r"^(hey |ok |okay )?\w+[,:]\s+", "", text.lower().strip(" .!?"))
        talk = self.jobs.talk_intent(text)
        if talk is not None:
            return talk
        if self.WATCH_ASK.search(t):
            return self.heartbeat.speak_summary()
        if self.CHECKUP.match(t):
            threading.Thread(target=self.heartbeat.tick, args=(True,), daemon=True).start()
            return "Checking in now. I'll only speak up if something needs you."
        if self.JOBS_ASK.search(t):
            return self.jobs.describe()
        m = self.JOBS_CANCEL.match(t)
        if m:                                    # "stop the music" / "stop that" are not about jobs
            ref = (m.group(5) + m.group(7)).strip()
            live = [j for j in self.jobs.jobs.values() if j.status in ("running", "queued")]
            j = self.jobs.find(ref) if ref else (max(live, key=lambda x: x.created) if live else None)
            if ref and (not j or j.status not in ("running", "queued")):
                return None                        # not one of ours: the brain handles it
            if not j:
                return "There's nothing running in the background."
            self.jobs.cancel(j.id)
            return f"Cancelled {j.title}."
        m = self.JOBS_SHOW.match(t)
        if m:
            show = self.jobs.show_result if m.group(4) in ("result", "results") else self.jobs.show
            return "Here it is." if show(m.group(5).strip()) else None
        return None

    UNDO = re.compile(r"^(please )?(undo|revert|reverse|roll back|put back)( that| it| this| what you (just )?(did|changed)"
                      r"| (the |your )?(last|latest) (change|edit|thing)s?)?( please)?$")

    def undo_intent(self, text: str):
        """"Undo that": put back the files the brain changed in its last turn (checkpoints.py)."""
        t = re.sub(r"^(hey |ok |okay )?\w+[,:]?\s+(?=(please )?(undo|revert|reverse|roll back|put back)\b)", "",
                   text.lower().strip(" .!?"))
        if not self.UNDO.match(t):
            return None
        from martin import checkpoints as C
        r = C.undo()
        log({"event": "undo", "ok": r.get("ok"), "turn": r.get("turn"), "restored": len(r.get("restored", [])),
             "removed": len(r.get("removed", []))})
        return C.describe(r)

    def open_for_user(self, target: str):
        self.handle_request({"cmd": "open", "target": target})

    def upcoming(self):
        """The next reminder if it's due within 30 minutes: the Island counts it down."""
        from martin import briefing as B
        now = time.time()
        soon = [r for r in self._reminders() if 0 < r["at"] - now <= 1800]
        soon += [{"text": e["title"], "at": e["at"]} for e in B.upcoming_events(B.load(), 1800)]
        if not soon:
            return None
        r = min(soon, key=lambda r: r["at"])
        return {"text": r["text"], "at": r["at"]}

    def promote(self, why, push=True):
        """Adaptive presence: the Island grows into the full stage once the work is big.
        Never shrinks back within an exchange (that would be jarring)."""
        if self.presence == "stage" or self.cfg.get("presence", "adaptive") != "adaptive":
            return
        if self.state not in ("listening", "thinking", "speaking"):
            return
        self.presence = "stage"
        log({"event": "stage", "why": why})
        if push:
            self.push()

    def _redock(self):
        # Safety net: the overlay normally hands the orb back after flying home (~2.4 s).
        # If it never does (restarted mid-flight), give the widget its orb back anyway.
        if self.state == "idle" and not self.docked:
            self.docked = True
            self.push({"type": "overlay", "docked": True, "morphKind": ""})

    _last_level_push = 0.0
    def set_level(self, v):
        self.level = v
        now = time.monotonic()
        if now - self._last_level_push > 0.033:
            self._last_level_push = now
            self.push({"type": "level", "level": round(v, 3)})

    def set_partial(self, text):
        if self.locked():                  # a passphrase is never captioned anywhere
            text = "•" * min(12, len(text.split())) if text else ""
        self.partial = text
        self.push({"type": "partial", "partial": text})

    _last_chars = -1
    def set_spoken(self, n):
        if n != self._last_chars:
            self._last_chars = n
            self.push({"type": "spoken", "chars": n})

    def speak(self, text, voice=None):
        self._last_chars = -1
        self.set_spoken(0)
        return (voice or self.voice).say(text, on_chars=self.set_spoken)

    def thought(self, kind: str, text: str):
        """One step of the brain's work: live on screen + saved to the transcript."""
        text = re.sub(r"\s+", " ", str(text or "")).strip()
        if not text:
            return
        if guardrails.private():
            self.push({"type": "thought", "kind": kind, "text": text[:220]})
            return
        entry = {"ts": datetime.now().isoformat(timespec="seconds"), "brain": self.brain_name,
                 "kind": kind, "text": text[:2000]}
        d = WORK / "logs" / "transcripts"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{datetime.now():%Y-%m-%d}.jsonl", "a") as f:
            f.write(json.dumps(entry) + "\n")
        self.push({"type": "thought", "kind": kind, "text": text[:220]})
        if kind == "tool":
            self.promote("tool")

    def set_activity(self, text):
        self.activity = text
        self.push({"type": "activity", "activity": text})

    # ---- flow ----
    def wake(self, preroll=b"", chime=True):
        if self.state in ("idle", "speaking"):
            self.voice.stop()
            if chime and self.cfg["chime"]:
                audio.play_file(self.chime, target=speaker())
            # Woken by name: if nothing follows the name, greet (see Ears).
            self.greet_if_silent = bool(preroll) and self.cfg["greet"]
            self.ears.followup_window = False
            self.set_state("listening", heard="", partial="", reply="", activity="")
            self.ears.begin(preroll, woken=bool(preroll))

    def followup(self, secs: float = 8.0):
        """Listen again right away, keeping a little audio from just before so a
        quick answer's first word isn't lost. `secs` is how long to wait for you
        (attention.py decides it from the reply and the context)."""
        self.state = "idle"
        self.after_speech = True
        pre = b"".join(list(self.ears.ring)[-int(0.35 * RATE / CHUNK):])
        self.ears.followup_window = True
        self.ears.followup_secs = secs
        self.voice.stop()
        self.greet_if_silent = False
        self._in_followup = True
        try:
            self.set_state("listening", heard="", partial="", activity="")
        finally:
            self._in_followup = False
        self.ears.begin(pre)

    def who(self) -> str:
        """What MARTIN calls you: the configured name, else the account's first name."""
        from martin import phrases as P
        return (self.cfg.get("user_name") or "").strip() or P.default_name()

    def greeting(self) -> str:
        from martin import phrases as P
        now = time.time()
        gap = now - self.last_talk if self.last_talk else 1e9
        if gap < 120:
            return P.quick(self.who())
        if self.topic and gap < 30 * 60:
            return P.resume(self.topic)
        first = not self.last_talk or datetime.fromtimestamp(self.last_talk).date() != datetime.now().date()
        return f"{P.salutation(self.who(), first_today=first, away=gap if self.last_talk else 0)} {P.offer()}"

    def greet_and_listen(self):
        """Say hello (or offer to resume), then listen for the answer."""
        if self.state not in ("idle", "speaking"):
            return
        self.voice.stop()
        if isinstance(self.ears, NoEars):       # "go ahead" would be a lie
            self.ears.followup_window = False
            self.ears.begin()
            return
        if not self.cfg["greet"]:
            self.wake(chime=True)
            return
        listen_after = True
        if self.locked():
            line, listen_after = self.locked_greeting()
        else:
            line = self.greeting()
        self.set_state("speaking", heard="", partial="", reply=line, activity="")
        self.speak(line)
        if self.state != "speaking":        # cancelled mid-greeting
            return
        if listen_after:
            self.followup()
        else:
            self.set_state("idle")

    def toggle_listen(self):
        print(f"ears: button, key or phone while {self.state}", flush=True)
        if self.state == "listening":
            # Pressing again means "I'm done talking".
            self.ears.silence_for = 99
            self.ears.heard_speech = True
            self.ears.voiced = max(self.ears.voiced, 0.35)
        elif self.state == "thinking":
            self.cancel()
        elif self.state == "speaking":
            self.voice.stop()
            self.followup()
        else:
            threading.Thread(target=self.greet_and_listen, daemon=True).start()

    def cancel(self):
        self.ears.abort()
        self.voice.stop()
        if self.state == "thinking":
            self.brain.interrupt()             # keeps the conversation; kills only if ignored
            if self.fast:
                self.fast.interrupt()
            phonework.stop(self, key="talk")
        self.set_state("idle", partial="", activity="")

    def barge_in(self):
        """Wake word / claps while thinking or talking: drop it and listen."""
        if self.state == "thinking":
            self.brain.interrupt()
            if self.fast:
                self.fast.interrupt()
            phonework.stop(self, key="talk")
        self.voice.stop()
        self.state = "idle"
        self.wake()

    def cut_in(self, window: bytes):
        """You spoke over him: he stops at once, and what you have said so far counts."""
        n = max(0, self._last_chars)
        self.cut_at = (self.reply or "")[:n].strip()[-200:]
        self.voice.stop()
        self.state = "idle"
        self.greet_if_silent = False
        self.ears.followup_window = True
        self.ears.followup_secs = 6
        self.set_state("listening", heard="", partial="", activity="")
        self.ears.begin(window)

    def utterance_done(self, audio, spec=None, segs=None, tail=None):
        self.after_speech = False
        self.ears.ensure()
        if audio is None and dictate.on():
            dictate.heard(self, None, "")
            return
        if audio is None and self.confirm_pending:
            self._answer_confirm("")            # silence is a no
            return
        if audio is None:
            # Only a *listening* MARTIN goes idle here; if a request arrived meanwhile
            # (thinking/speaking), the state belongs to it.
            if self.state == "listening":
                self.set_state("idle", partial="")
            return
        threading.Thread(target=self._handle_audio, args=(audio, spec, segs or [], tail), daemon=True).start()

    def _handle_audio(self, audio: bytes, spec=None, segs=(), tail=None):
        self.set_state("thinking", activity="Transcribing")
        t0 = time.monotonic()
        text = ""
        if segs:
            # Phrases finished while you were still talking were transcribed then; only the last one is left.
            parts, ok = [g["text"] or "" for g in segs if g["done"].wait(3)], True
            ok = len(parts) == len(segs)
            if ok and spec:
                ok = spec["done"].wait(3)
                parts.append(spec["text"] or "")
            elif ok and tail:
                parts.append(self.transcribe(tail))
            if ok:
                text = " ".join(x for x in parts if x).strip()
                print(f"asr: {len(segs)} phrase(s) transcribed while you spoke", flush=True)
        elif spec and spec["done"].wait(3):
            text = spec["text"] or ""
        if not text:
            text = self.transcribe(audio)
        text = text or self.partial
        print(f"asr: transcript ready {time.monotonic() - t0:.2f}s after end of speech", flush=True)
        if dictate.on():
            dictate.heard(self, audio, text)
            return
        if voiceid.learning():
            voiceid.step(self, audio, text)
            return
        voice, person = voiceid.who(audio)
        if self.confirm_pending and voice in ("other", "known"):
            text = ""                           # only the user says yes; a voice that isn't theirs is a no
        if self.confirm_pending:
            self._answer_confirm(text)
            return
        # Drop the wake phrase if the pre-roll caught it.
        text = re.sub(rf"^\W*(hey|ok|okay|hi|hello|yo)?\W*{re.escape(self.name)}\b[\W]*", "", text.strip(), flags=re.I).strip()
        answering = bool(self.ears.followup_window) or (self.reply or "").rstrip().endswith("?")
        if not plausible(text, answering) and spec and len(audio) > RATE * 2 * 2:
            print(f"ears: short transcript {text!r} for {len(audio)/RATE/2:.1f}s of audio; re-transcribing all of it", flush=True)
            text = self.transcribe(audio) or text
            text = re.sub(rf"^\W*(hey|ok|okay|hi|hello|yo)?\W*{re.escape(self.name)}\b[\W]*", "", text.strip(), flags=re.I).strip()
        if not plausible(text, answering):
            print(f"ears: transcript rejected as noise: {text!r}", flush=True)
            self.set_state("idle", partial="")
            return
        if self.attention.overheard(text, bool(self.ears.followup_window)):
            print(f"ears: overheard, not addressed to me ({len(text.split())} words); folding away", flush=True)
            log({"event": "overheard", "words": len(text.split())})
            self.attention.followup_result(False)
            self.set_state("idle", partial="")
            return
        if self.ears.followup_window:
            self.attention.followup_result(True)
        asked = (self.reply or "").rstrip().endswith("?")
        if not asked and ACKNOWLEDGE.match(text):
            print(f"ears: acknowledgement {text!r}; conversation closed", flush=True)
            self.attention.ended()
            self.set_state("idle", partial="")
            return
        if END_CONVERSATION.search(text) and len(text.split()) <= 6:
            self.attention.ended()
            line = random.choice(["Anytime.", "Of course.", "I'll be here."])
            self.set_state("speaking", heard=text, reply=line)
            self.speak(line)
            self.set_state("idle")
            return
        if voice in ("other", "known"):
            with self.busy:
                self.set_state("thinking", heard=text, partial="", reply="", activity="")
                line = voiceid.answer(self, text, person)
                log({"event": "guest", "who": person["name"] if person else "", "words": len(text.split())})
                self.set_state("speaking", reply=line, activity="")
                self.speak(line)
            if self.state == "speaking":
                self.followup(6)
            return
        if self.cfg.get("tone", True) and not guardrails.private():
            try:
                tone.hear(audio, text)
            except Exception as e:
                print("tone:", repr(e), flush=True)
        self.handle_text(text, speak=True, source="voice")
        after, self.after_turn = self.after_turn, None
        if after:
            self.ears.abort()
            self.set_state("idle", partial="")
            after()

    def transcribe(self, audio: bytes) -> str:
        try:
            return self.asr.transcribe(audio)
        except Exception as e:
            print("asr error:", repr(e), flush=True)
            return ""

    @contextlib.contextmanager
    def _chat_turn(self, chat):
        self.turn_chat = chat
        try:
            yield
        finally:
            self.turn_chat, self.turn_from = None, ""

    def handle_text(self, text: str, speak=True, notify_reply=False, seen=False, shown=None, source="unknown", remote=False,
                    untrusted=None, chat=None):
        """shown: what captions, logs and memory say instead of `text` (a clipboard action's
        prompt carries what you copied; that stays out of the logs)."""
        self.turn_spoken = speak
        if guardrails.panicked():                           # not a word until the user starts him again
            self.notice("info", "Everything is stopped", "", sub="Start me again in mission control, under Limits", ttl=8)
            if chat:
                self.push({"type": "chat_reply", "text": "I'm stopped. Start me again on the PC, in mission control.", "chat": chat})
            self.set_state("idle", heard=shown or text, reply="Everything is stopped. Start me again in mission control, under Limits.")
            return
        if self.ears.capturing and self.state == "listening":
            self.ears.abort()                  # a typed/CLI request supersedes an open ear
        if self.locked() and not (chat and self.cfg.get("chat_when_locked", True)):
            if remote:
                return  # A paired phone must never answer the voice-unlock challenge.
            with self.busy:
                self.locked_request(text)
            return
        if not shown:
            self._feedback(text)
            if not guardrails.private() and source in ("voice", "typed", "unknown") and not remote:
                habits.heard(text)
        with self.busy, self._chat_turn(chat):
            self.turn_from = source
            from martin import checkpoints
            checkpoints.set_turn(f"{datetime.now():%Y%m%d-%H%M%S}-{self.exchange}")   # undo groups by turn
            self.set_state("thinking", heard=shown or text, partial="", reply="", activity="")
            t0 = time.monotonic()
            self.timed_out = False
            self._pending_choice = None
            switched = None if shown else (self.brain_intent(text) or self.stage_intent(text) or self.session_intent(text))
            if self._pending_choice:
                text = self._pending_choice
            local = None if (switched or shown) else (
                abilities.intent(self, text) or self.undo_intent(text) or self.jobs_intent(text) or self.attention.intent(text) or local_intent(text)
                or self.desktop_command_intent(text, source)
                or (decided_intent(text) if self.cfg.get("decision", True) else None)
                or self.command_intent(text, source))
            label = None if (switched or local or shown) else fast_path(text)
            clip = None if (switched or local or label or shown) else self.clip.about(text)
            if untrusted or (clip and clip.get("ask")):
                from martin import taint
                taint.mark(untrusted or "what you copied")
            said = shown or text
            if switched:
                reply, route = switched, "brain-switch"
            elif local:
                reply, route = local, "local"
            elif label:
                reply, route = phrases.ack(), "fast"
            elif clip and clip.get("reply"):
                reply, route = clip["reply"], "local"
            else:
                self.set_activity("Thinking")
                raw, speaker, streamed = self._ask_streaming(clip["ask"] if clip else text, speak)
                route = self.route
                m = re.search(r"^\s*TOPIC:\s*(.+?)\s*$", raw, flags=re.M | re.I)
                if m:
                    t = m.group(1).strip().strip("`.")
                    if t.lower() != "none":
                        self.topic = t
                    raw = raw[:m.start()] + raw[m.end():]
                reply = spoken(raw)
            self.last_talk = time.time()
            self.schedule_context_check()
            if reply.strip():
                self.attention.note_exchange()
            self._save_memory_state()
            log({"heard": said, "reply": reply, "route": route,
                 "source": source, "timed_out": self.timed_out,
                 "quick": getattr(self, "quick_mark", None) if route in ("brain", "quick") else None,
                 "brain": "fast" if route == "quick" else self.brain_name,
                 "secs": round(time.monotonic() - t0, 2)})
            if reply.strip() and route != "brain-switch":
                self._remember_exchange(route, said, reply)
                self.last_exchange = {"heard": said, "reply": reply, "route": route, "ts": time.time()}
            if not reply:                       # interrupted: the new request takes over
                if self.state == "thinking":
                    self.set_state("idle", activity="")
                return
            if chat:
                self.push({"type": "chat_reply", "text": reply, "chat": chat})
            if route in ("brain", "quick") and speak and streamed:
                # Already talking while the brain worked; let the last sentences finish.
                if self.state != "speaking":
                    self.set_state("speaking", reply=streamed, activity="")
                speaker.join()
                self.reply = streamed
            else:
                self.set_state("speaking" if speak else "idle", reply=reply, activity="")
            if not chat and not seen and (notify_reply or (self.cfg["notify"] and not speak)):
                # Long answers are on screen; the notification just points there.
                short = reply if len(reply) < 180 else (sentences(reply)[0][:160] + " (details on screen)")
                notify(self.name, short)
            if speak and reply and not (route in ("brain", "quick") and streamed):
                self.speak(reply)
            # Conversation mode: after answering, keep listening for a follow-up (no
            # chime, no wake word needed). Silence for ~8 s ends the conversation.
            if speak and self.state == "speaking" and self.cfg.get("conversation", True):
                secs = self.attention.followup_secs(said, reply, route, options=self._choice_pending())
                if secs > 0:
                    self.followup(secs)
                else:
                    self.set_state("idle")      # nothing more to say: fold into the orb, ears back to the wake word
            elif self.state == "speaking":
                self.set_state("idle")

    def _ask_streaming(self, text, speak):
        """Ask the brain and start talking at its first finished sentence (including its
        short narration while it works), instead of after the whole answer."""
        import queue as _q
        q = _q.Queue()
        so_far = [""]
        brain = self.brain
        auto_state = {"id": None, "spoken": 0, "skipped": False}

        def emit(sentence):
            if auto_state["id"] is not None and auto_state["spoken"] >= 2:
                auto_state["skipped"] = True             # the panel shows the rest
                return
            if auto_state["id"] is not None:
                auto_state["spoken"] += 1
            off = len(so_far[0]) + (1 if so_far[0] else 0)
            so_far[0] = (so_far[0] + " " + sentence).strip()
            self.reply = so_far[0]
            self.push({"type": "reply", "reply": self.reply, "chat": self.turn_chat})
            if len(self.reply) > 260:
                self.promote("long reply")
            q.put((sentence, off))

        # Auto-artifact: a long or structured answer becomes a live panel as it streams;
        # speech stops after two sentences ("the rest is on screen").
        from martin import autoart, artifacts as A
        full = [""]
        auto = auto_state
        auto.setdefault("last", 0.0)
        artifact_before = (self.artifact or {}).get("id")

        def auto_update(final=False):
            txt = full[0]
            if auto["id"] is None:
                if (self.artifact or {}).get("id") != artifact_before or not autoart.wants_artifact(txt):
                    return                                   # brain made its own, or too short
                art = A.new(autoart.title_for(text, txt), status="Writing…")
                auto["id"] = art["id"]
            if not final and time.monotonic() - auto["last"] < 0.4:
                return
            auto["last"] = time.monotonic()
            try:
                art = A.update(auto["id"], blocks=autoart.md_to_blocks(txt),
                               live=not final, status="" if final else "Writing…")
                self.show_artifact(art)
            except Exception as e:
                print("autoart:", repr(e), flush=True)

        def on_delta(d):
            if d is None:
                streamer.boundary()
            else:
                full[0] += d
                streamer.feed(d)
                auto_update()

        streamer = SentenceStreamer(emit)
        self._speech_q = q if speak else None
        brain.on_delta = on_delta

        def gap(waiting):
            if waiting and brain.busy and self.state == "speaking":
                self.set_state("thinking")           # quiet while tools run
            elif not waiting and self.state != "speaking":
                self._last_chars = -1
                self.set_state("speaking", reply=self.reply)

        speaker = None
        if speak:
            speaker = threading.Thread(target=self.voice.say_stream, args=(q,),
                                       kwargs={"on_chars": self.set_spoken, "on_gap": gap}, daemon=True)
            speaker.start()

            # Instant acknowledgement: silence longer than ~1.5 s feels broken, so if the
            # brain hasn't produced a sentence by then, say something short. Quick answers
            # never hear it. Not part of the reply text (captions stay clean).
            def ack():
                if not so_far[0] and brain.busy and not brain.interrupted:
                    q.put((phrases.hold(), 0))
            threading.Timer(1.5, ack).start()
        raw = None
        self.quick_mark = None
        quick = self._quick_ok(text)           # looks at the previous turn's route
        self.route = "brain"
        try:
            if quick:
                self.fast.on_delta = on_delta
                raw = self.ask_fast(text)
                self.fast.on_delta = lambda d: None
                self.quick_mark = "answered" if raw is not None else "escalated"
                if raw is not None:
                    self.route = "quick"
            if raw is None:
                raw = self.ask_brain(text)
        finally:
            if self.fast:
                self.fast.on_delta = lambda d: None
            if auto_state["id"] is not None:
                if raw:
                    full[0] = raw                          # final answer only, no narration
                auto_update(final=True)
                if auto_state["skipped"] and speak:
                    q.put(("I've put the rest on screen.", len(so_far[0]) + 1))
            streamer.boundary()
            brain.on_delta = lambda d: None
            q.put(None)
            self._speech_q = None
        if not raw:
            self.voice.stop()
        if speaker and not so_far[0]:
            speaker.join()                      # nothing streamed (fallback path): close it
        return raw, speaker, so_far[0]

    # ---- the confirmation gate (see gate.py; called by the brains' tool hooks) ----
    def confirm(self, desc: str) -> bool:
        if not desc.startswith(("A background job", "Careful:")):
            from martin import taint               # risky action right after reading outside text
            desc = taint.warning() + desc
        log({"event": "confirm-asked", "what": desc})
        if self.turn_chat and self.chat_clients:
            ok = self._confirm_by_chat(desc)
        elif not self.turn_spoken or self.ears.deaf:
            ok = self._confirm_by_notification(desc)
        else:
            ok = self._confirm_by_voice(desc)
        log({"event": "confirm-answered", "what": desc, "ok": ok})
        self.thought("gate", f"{'ALLOWED' if ok else 'DENIED'}: {desc}")
        return ok

    def _confirm_by_chat(self, desc):
        """Ask on the chat the request came from: Allow / Deny buttons, no answer in two minutes is a no."""
        cid = f"{time.time():.3f}"
        ev = threading.Event()
        self.chat_confirms[cid] = {"event": ev, "ok": False}
        self.push({"type": "confirm_request", "id": cid, "desc": desc.split(" (")[0], "chat": self.turn_chat})
        ev.wait(120)
        ok = self.chat_confirms.pop(cid, {}).get("ok", False)
        return bool(ok and ev.is_set())

    def desktop_command_intent(self, text: str, source: str = "") -> str | None:
        """The same installed catalog as the OS search, before any LLM call."""
        if not self.cfg.get("command_match", True):
            return None
        from martin import command_catalog as catalog
        row = catalog.match(text, classify=self.cfg.get("decision", True))
        if not row:
            return None
        if row.get("parameters"):
            from martin.command_params import execute
            return execute(row["id"],row.get("values",{}),self).get("text")
        if not catalog.available(row):
            return f"{row['title']} isn't available on this computer right now."
        from martin.gate import classify_shell
        risky = classify_shell(row['action'])
        if row['id'].startswith(('system.', 'remove.', 'update.', 'install.')) and row['id'] != 'system.lock':
            risky = risky or row['title']
        if risky and not self.confirm(f"Run {row['sub']} / {row['title']}?"):
            return "Cancelled."
        return (f"Opening {row['title']}." if catalog.run(row) else f"Couldn't open {row['title']}.")

    def command_intent(self, text: str, source: str = "") -> str | None:
        """"how's the battery?", "what's eating the CPU", "am I online": a free local command answers it, no model
        (commandmatch.py: example phrasings + guards; telegram_commands.py has the commands)."""
        if not self.cfg.get("command_match", True):
            return None
        try:
            from martin import commandmatch as CM, telegram_commands as TC
            hit = CM.match(text)
            if not hit:
                return None
            name, score, margin = hit
            cmd = TC.lookup(name)
            res = TC.handler(cmd.spec)("") if cmd and cmd.kind == "local" else None
            if not isinstance(res, str) or not res.strip():
                return None
            log({"event": "command-match", "cmd": name, "score": round(score, 2), "margin": round(margin, 2), "source": source})
            decision.record("command", cmd=name, score=round(score, 2), saved_tokens=decision.TOKENS_PER_QUICK_CALL + 800)
            if source == "voice":                      # spoken: a few plain lines, not a card
                res = " ".join(l.strip() for l in res.splitlines()[:3] if l.strip())
            return res
        except Exception as e:
            print("command match:", repr(e), flush=True)
            return None

    def push_presence(self, force: bool = False):
        """Tell chat bridges how MARTIN looks right now (online / working / call / busy / away), when it changes."""
        if not self.chat_clients:
            return
        try:
            p = self.attention.presence()
        except Exception as e:
            print("presence:", repr(e), flush=True)
            return
        key = (p["status"], p["detail"])
        if force or key != self._presence_key:
            self._presence_key = key
            self.push({"type": "presence", **p, "ts": time.time()})

    def chat_push(self, title: str, body: str = "", urgency: str = "normal", actions=None) -> bool:
        """MARTIN reaches out on his own to the paired chat (the user is away, or it can't wait)."""
        self.push({"type": "push", "title": title, "body": body, "urgency": urgency})      # the app on a paired phone (remote.py)
        if not self.chat_clients or not self.cfg.get("chat_push", True):
            return False
        self.push({"type": "chat_push", "title": title, "body": body, "urgency": urgency, "actions": actions or [],
                   "quiet": self.attention.chat_quiet(urgency)})
        log({"event": "chat-push", "title": title[:80], "urgency": urgency})
        return True

    def _chat_audio(self, cmd):
        """A voice note from chat: transcribe with the same Parakeet, then answer like a typed message."""
        import base64
        try:
            pcm = base64.b64decode(cmd["audio"])
        except (ValueError, TypeError):
            return
        text = self.transcribe(pcm)
        self.push({"type": "chat_heard", "text": text, "chat": cmd.get("chat", "telegram")})
        if text:
            self.handle_text(text, speak=False, source="telegram", remote=True, chat=cmd.get("chat", "telegram"),
                             untrusted=cmd.get("untrusted"))

    def _confirm_by_notification(self, desc):
        if WINDOWS:
            from martin.host import desktop
            return desktop.ask(self.name, f"{self.name} wants to {desc}.\n\nAllow it?")
        try:
            out = subprocess.run(["notify-send", "-a", self.name, "-i", "dialog-warning", "-u", "critical",
                                  "--action=allow=Allow", "--action=deny=Deny", "-t", "60000",
                                  f"{self.name} wants to {desc.split(' (')[0]}", desc],
                                 capture_output=True, text=True, timeout=65).stdout.strip()
            return out == "allow"
        except Exception:
            return False

    def _confirm_by_voice(self, desc):
        before = self.state
        short = desc.split(" (")[0]                 # never read the raw command aloud
        warn = ""
        if short.startswith("Careful:"):
            warn, _, short = short.partition(". ")
            warn += ". "
        if short.startswith("A background job wants to"):
            question = f"{warn}{short}. Should I let it?"
        else:
            question = f"{warn}Before I {short}, should I go ahead?"
        ev = threading.Event()
        self.confirm_pending = {"event": ev, "ok": False, "desc": desc, "id": uuid.uuid4().hex[:8], "at": time.time()}
        self.reply = question
        q = self._speech_q
        if q is not None:
            q.put((question, 0))                  # in order, after what's being said
            time.sleep(0.8 + len(question.split()) * 0.33)
        else:
            self.set_state("speaking", reply=question)
            self.speak(question)
        self.set_state("listening", partial="", reply=question)
        self.after_speech = True
        self.ears.followup_window = True
        self.ears.followup_secs = 14.0
        self.ears.begin(b"")
        ev.wait(25)
        ok = self.confirm_pending["ok"] if self.confirm_pending else False
        self.confirm_pending = None
        if self.ears.capturing:
            self.ears.abort()
        if before == "idle":                         # asked for by something outside a turn: nobody would end the "thinking"
            self.set_state("idle")
        else:
            self.set_state("thinking", activity="Continuing" if ok else "Cancelled that step")
        return ok

    def _answer_confirm(self, text: str):
        pend = self.confirm_pending
        if not pend:
            return
        pend["ok"] = bool(YES.search(text or ""))
        print(f"gate: heard {text!r} -> {'yes' if pend['ok'] else 'no'}", flush=True)
        pend["event"].set()

    def change_voice(self, vid: str, preview: bool):
        try:
            v = make_voice(self.cfg, self.set_level, vid)
            if isinstance(v, PocketVoice):
                v.live.up.wait(60)
        except Exception as e:
            print("voice load failed:", repr(e), flush=True)
            return
        if preview:
            line = f"Hello, I'm {self.name}. This is how I'd sound with this voice."
        else:
            self.voice.stop()
            self.voice.close()
            self.voice = v
            self.cfg["voice"] = vid
            save_setting("voice", vid)
            from martin import persona as P
            p = P.find(self.cfg["persona"])
            if p:
                P.write(p["name"], vid, p["personality"])
                P.render(P.find(self.cfg["persona"]), vid, self.cfg.get("user_name") or "")
            self.push()
            line = random.choice(["How's this?", f"{self.name}, with a new voice. How do I sound?"])
        self.set_state("speaking", reply=line)
        self.speak(line, voice=v)
        if preview:
            v.close()
        self.set_state("idle")

    # ---- the stage: artifacts next to the orb ----
    def end_drive(self):
        """Hand the driven window back: its old place and stacking (martin-ui release)."""
        if not self.drive:
            return
        self.drive = None
        self.push()
        subprocess.Popen([str(Path.home() / ".local/bin/martin-ui"), "release", "--from-daemon"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def _choice_pending(self) -> bool:
        """Options on screen that the user hasn't picked from yet: worth waiting for."""
        a = self.artifact
        return bool(a and self.choice == -1 and any(b.get("type") == "options" for b in a.get("blocks", [])))

    def show_page(self, name: str):
        """Open one of the abilities' pages in mission control."""
        self.push({"type": "open_page", "page": name})

    def show_artifact(self, art):
        if not art:
            return
        if self.drive:
            self.end_drive()
        with self.feeds.lock:                    # a reading may be on its way
            same = bool(self.artifact and self.artifact.get("id") == art.get("id"))
            self.artifact = self.feeds.adopt(art)
        self.promote("artifact")
        if not same:
            self.choice = -1                     # a live artifact being filled keeps its choice
        self.push({"type": "artifact", "artifact": self.artifact, "choice": self.choice})
        if not same:
            log({"event": "artifact", "id": art["id"], "title": art["title"]})

    def close_artifact(self):
        with self.feeds.lock:
            self.feeds.adopt(None)
            self.artifact, self.choice = None, -1
        self.push({"type": "artifact", "artifact": None, "choice": -1})

    def pin_artifact(self):
        if not self.artifact:
            return "There's nothing on screen to pin."
        if WINDOWS:                     # Smooth has no place on the desktop for it
            return "I can't pin results to this desktop yet. It's saved, so just ask me to open it again."
        aid = self.artifact["id"]
        # The overlay snapshots the panel as the icon, then answers "pinned".
        self.push({"type": "pin", "id": aid})
        threading.Timer(2.5, lambda: self._finish_pin(aid, "", fallback=True)).start()
        return "Pinned to your desktop."

    _pinned = set()
    def _finish_pin(self, aid, thumb, fallback=False):
        if aid in self._pinned and fallback:
            return
        from martin import artifacts as A
        art = A.load(aid)
        if art:
            A.pin(art, thumb)
            self._pinned.add(aid)

    ORDINALS = {"one": 1, "first": 1, "1": 1, "two": 2, "second": 2, "2": 2, "to": 2, "too": 2,
                "three": 3, "third": 3, "3": 3, "four": 4, "fourth": 4, "for": 4, "4": 4,
                "five": 5, "fifth": 5, "5": 5, "six": 6, "sixth": 6, "6": 6, "last": -1}

    def choose(self, index):
        from martin import artifacts as A
        items = A.options_of(self.artifact or {})
        if not items or not (0 <= index < len(items)):
            return None
        if self.artifact.get("id") == A.SHELF:
            self.show_artifact(A.load(items[index]["open"]))
            return items[index]
        self.choice = index
        self.push({"type": "choice", "choice": index})
        return items[index]

    def stage_intent(self, text: str):
        """Voice control of what's on screen: pick an option, pin, close, scroll."""
        t = re.sub(r"[^\w\s']", " ", text.lower()).strip()
        if re.search(rf"^(?:please |can you |could you )?(?:show|open|list|bring up)\b.*\b(?:my|all|recent|old|the)\b.*{MARTIFACT}s$", t):
            from martin import artifacts as A
            shelf = A.shelf()
            self.show_artifact(shelf)
            return "Here they are. Which one?" if shelf else "There are none yet."
        live = live_block(t)
        if live:
            from martin import artifacts as A
            self.show_artifact(A.prepare({"title": live["title"], "subtitle": "This PC, every second", "blocks": [live]}))
            return "Here it is, live."
        if not self.artifact:
            if re.search(rf"\b(show|open|bring back|reopen)\b.*\b(last|previous)\b.*(\b(artifact|result|answer|page)\b|{MARTIFACT})", t):
                from martin import artifacts as A
                self.show_artifact(A.latest())
                return "Here it is."
            return None
        if re.search(rf"\b(close|dismiss|hide|clear)\b.*(\b(it|that|this|panel|artifact|screen|results?)\b|{MARTIFACT})|^(close|dismiss)$", t):
            self.close_artifact()
            return "Closed."
        if re.search(r"\bpin\b", t):
            return self.pin_artifact()
        if re.search(r"\bscroll\b|\bpage (down|up)\b", t):
            self.push({"type": "scroll", "dir": -1 if "up" in t else 1})
            return " "
        from martin import artifacts as A
        items = A.options_of(self.artifact)
        if items:
            words = t.split()
            idx = None
            if len(words) <= 5:
                for w in words:
                    if w in self.ORDINALS:
                        n = self.ORDINALS[w]
                        idx = len(items) - 1 if n == -1 else n - 1
                        break
            if idx is None:
                # By name: the option whose title shares the most words with what was said.
                def score(it):
                    tw = set(re.findall(r"\w+", it.get("title", "").lower())) - {"the", "a", "an", "of"}
                    return len(tw & set(words)) / max(len(tw), 1)
                best = max(range(len(items)), key=lambda i: score(items[i]))
                if score(items[best]) >= 0.5 and re.search(r"\b(go with|choose|pick|take|want|that one|the)\b", t):
                    idx = best
            if idx is not None and 0 <= idx < len(items):
                it = self.choose(idx)
                if it.get("open"):                   # from the shelf: it is on screen now
                    return "Here it is."
                # Let the brain act on the choice (with full context of the artifact).
                self._pending_choice = (f'I choose option {idx + 1}: "{it.get("title")}" '
                                        f'(from "{self.artifact["title"]}"). Go ahead with that.')
                return None
        return None

    # ---- session control by voice ----
    def session_intent(self, text: str):
        t = text.lower()
        if re.search(r"\bcompact\b", t):
            return self.compact()
        if re.search(r"how (much|full)\b.*\b(context|window|tokens)\b|\b(context|token) (usage|use|left)\b|how full is (your|the) (context|memory)", t):
            s = next((x for x in self.context_snapshot()["brains"] if x["name"] == self.brain_name), None)
            if not s or not s["active"]:
                return "No conversation open yet, so the context is empty."
            return f"{round(100 * s['pct'])} percent of the window: {ctxmod.fmt(s['tokens'])} tokens, of which {ctxmod.fmt(s['growth'])} is our conversation."
        if re.search(r"\b(new|fresh|clear the|reset the)\b.*\b(conversation|chat|session|context)\b|\bstart over\b", t):
            return self.new_session()
        if re.search(r"\bwhat (model|effort)\b|\bwhich model\b|\bhow hard are you thinking\b", t):
            o = self.brain_options()
            return f"I'm on {o['label']}, model {o['model']}, effort {o['effort']}."
        m = re.search(r"\b(?:use|switch to|change to|set (?:the )?model to|go with)\b[^.]*?\b(opus|sonnet|haiku|fable|gpt[\w.\-]*|claude-[\w.\-]+)\b", t)
        if m and not re.search(r"\b(brain|codex|claude)\b", t.replace(m.group(1), "")):
            return self.set_brain_option("model", m.group(1))[1]
        m = re.search(r"\b(?:set |change )?(?:the )?(?:effort|thinking)(?: level)?(?: to)? (low|medium|high|xhigh|max)\b", t)
        if m:
            return self.set_brain_option("effort", m.group(1))[1]
        steps = ["low", "medium", "high", "xhigh", "max"]
        cur = self.brain_options()["effort"]
        if re.search(r"\b(think harder|think deeper|more effort|higher effort)\b", t):
            nxt = steps[min(steps.index(cur) + 1, len(steps) - 1)] if cur in steps else "high"
            return self.set_brain_option("effort", nxt)[1] + " Answers will take a little longer."
        if re.search(r"\b(think faster|less effort|lower effort|be quicker)\b", t):
            nxt = steps[max(steps.index(cur) - 1, 0)] if cur in steps else "low"
            return self.set_brain_option("effort", nxt)[1] + " Quicker answers."
        if re.search(r"\b(usage|limits?|quota)\b", t) and re.search(r"\b(how much|what'?s|left|remaining|my)\b", t):
            return self.usage_report()
        return None

    # ---- the connector helper: connectors live in a short session, not in every conversation ----
    def run_helper(self, task: str, timeout: float = 170.0) -> tuple[bool, str]:
        """Run `task` in a throwaway Claude session that has the claude.ai connectors; wait for its short answer."""
        j = self.jobs.start("Helper: " + task.strip()[:50], task, kind="helper", model=self.cfg.get("model", "sonnet"),
                            effort="low", connectors=True)
        job = self.jobs.jobs.get(j["id"])
        end = time.monotonic() + timeout
        while job and job.status in ("queued", "running") and time.monotonic() < end:
            time.sleep(0.5)
        if not job:
            return False, "I couldn't start the helper."
        if job.status in ("queued", "running"):
            self.jobs.cancel(j["id"])
            return False, "The helper took too long, so I stopped it."
        try:
            text = (job.dir / "final.txt").read_text().strip()
        except OSError:
            text = ""
        return job.status == "done" and bool(text), text or (job.error or "The helper didn't answer.")

    # ---- model and effort for whichever brain is active (or a named one) ----
    def brain_options(self, name: str | None = None) -> dict:
        name = name if name in self.brains else self.brain_name
        b = self.brains[name]
        if name == "claude":
            cur_model, cur_effort = self.cfg.get("model", "sonnet"), self.cfg.get("effort", "low")
            models = [{"id": i, "name": n, "note": note} for i, n, note in CLAUDE_MODELS]
            efforts = CLAUDE_EFFORTS
        else:
            cat = b.list_models()
            default = next((m for m in cat if m[4]), cat[0] if cat else None)
            cur_model = self.cfg.get("codex_model") or (default[0] if default else "default")
            cur_effort = self.cfg.get("codex_effort", "low")
            models = [{"id": m[0], "name": m[1], "note": m[2]} for m in cat]
            sel = next((m for m in cat if m[0] == cur_model), None)
            efforts = (sel[3] if sel else CODEX_EFFORTS)
        return {"brain": name, "label": b.label, "model": cur_model, "effort": cur_effort, "models": models, "efforts": efforts}

    def set_brain_option(self, key: str, value: str, name: str | None = None) -> tuple[bool, str]:
        """key: model | effort. Returns (ok, one plain line). Claude model: live. Claude effort: restarts the session
        (carrying a short summary). Codex model and effort: per-turn, instant."""
        o = self.brain_options(name)
        name, b, value = o["brain"], self.brains[o["brain"]], str(value).strip()
        if key == "model":
            ids = {m["id"].lower(): m["id"] for m in o["models"]}
            names = {m["name"].lower(): m["id"] for m in o["models"]}
            pick = ids.get(value.lower()) or names.get(value.lower())
            if not pick and name == "claude" and re.fullmatch(r"claude-[a-z0-9\-.]+", value.lower()):
                pick = value.lower()                      # any full Claude model id
            if not pick:
                return False, f"{b.label} doesn't have a model called '{value}'. Options: " + ", ".join(m["id"] for m in o["models"])
            cfgkey = "model" if name == "claude" else "codex_model"
            self.cfg[cfgkey] = pick
            save_setting(cfgkey, pick)
            if name == "claude":
                b.set_model(pick)
            return True, f"{b.label} model: {pick}. Applied now."
        if key == "effort":
            v = value.lower()
            if v not in o["efforts"]:
                return False, f"{b.label} effort can be: " + ", ".join(o["efforts"])
            cfgkey = "effort" if name == "claude" else "codex_effort"
            self.cfg[cfgkey] = v
            save_setting(cfgkey, v)
            if name == "claude":
                growth = b.meter.growth if b.meter.active else 0
                if growth >= 3000 and not b.busy:
                    self.compact_brain(b, "effort change")
                b.reset()
                threading.Thread(target=b.warm, daemon=True).start()
                return True, f"Claude effort: {v}. I restarted my session so it applies."
            return True, f"{b.label} effort: {v}. Applied now."
        return False, "Unknown setting."

    def options_text(self, name: str | None = None) -> str:
        o = self.brain_options(name)
        return (f"{o['label']}   model: {o['model']}   effort: {o['effort']}\n"
                f"  models: " + ", ".join(m["id"] for m in o["models"]) + "\n  effort: " + ", ".join(o["efforts"]))

    # ---- context governor (context.py): meter, compact, new session, for any brain ----
    def context_snapshot(self) -> dict:
        brains = [b.meter.snapshot() for b in self.brains.values()]
        if self.fast:
            brains.append(self.fast.meter.snapshot())
        return {"active": self.brain_name, "brains": brains,
                "auto": bool(self.cfg.get("context_auto", True)), "compact_at": int(self.cfg.get("context_compact_at", 20000))}

    def context_text(self) -> str:
        return ctxmod.render(self.context_snapshot()["brains"], self.brain_name, self.cfg)

    def compact_brain(self, brain=None, why: str = "asked") -> str:
        """Compact a brain's conversation natively; if that fails, fall back to a short summary and a fresh session.
        Returns one plain line for the user."""
        brain = brain or self.brain
        if brain.fresh or not brain.meter.active:
            return f"There's nothing to compact in {brain.label} yet."
        before = brain.meter.tokens
        self.set_activity("Compacting")
        try:
            b, a = brain.compact()
            log({"event": "context-compact", "brain": brain.name, "how": "native", "why": why, "before": b, "after": a})
            return f"Compacted {brain.label}: {ctxmod.fmt(b)} down to about {ctxmod.fmt(a)} tokens. Nothing important lost."
        except Exception as e:
            print(f"compact {brain.name} natively failed ({e!r}); using a summary hand-off", flush=True)
        try:                                              # fallback: a short summary, a fresh session, the summary carried in
            summary = brain.ask("Summarize our conversation so far in under 120 words, for your own reference after a context "
                                "reset. Keep decisions, open tasks and names. Reply with only the summary.")
        except BrainError:
            summary = ""
        summary = re.sub(r"^\s*TOPIC:.*$", "", summary, flags=re.M).strip()
        brain.reset()
        threading.Thread(target=brain.warm, daemon=True).start()
        self.carry = summary
        log({"event": "context-compact", "brain": brain.name, "how": "summary", "why": why, "before": before})
        return f"Compacted {brain.label} with a summary hand-off: {ctxmod.fmt(before)} tokens down to a fresh start."

    def compact(self):
        return self.compact_brain(self.brain, "asked")

    def new_session(self, name: str | None = None) -> str:
        targets = [self.brains[name]] if name in self.brains else list(self.brains.values())
        for b in targets:
            b.reset()
        threading.Thread(target=self.brain.warm, daemon=True).start()
        if self.fast:
            self.fast.reset()
            self.missed = {"fast": [], "brain": []}
        self.topic = ""
        return "Fresh start. I still remember what's in my memory."

    def schedule_context_check(self):
        """After a turn, while the cache is still warm and nobody is mid-conversation: compact if the policy says so."""
        t = getattr(self, "_ctx_timer", None)
        if t:
            t.cancel()
        self._ctx_timer = threading.Timer(30.0, self._context_check)
        self._ctx_timer.daemon = True
        self._ctx_timer.start()

    def _context_check(self):
        try:
            if self.state != "idle" or self.brain.busy or self.ears.capturing or self.ears.followup_window:
                return self.schedule_context_check() if self.brain.meter.active else None
            if self.fast and ctxmod.decide_fast(self.fast.meter, self.cfg):
                self.fast.reset()
                log({"event": "context-compact", "brain": "quick", "how": "restart"})
            for b in self.brains.values():
                verdict = ctxmod.decide(b.meter, self.cfg) if b.meter.active and not b.busy else None
                if verdict:
                    print(f"context: compacting {b.name} ({verdict[1]})", flush=True)
                    self.compact_brain(b, verdict[1])
        except Exception as e:
            print("context check:", repr(e), flush=True)

    def usage_report(self):
        try:
            d = Path.home() / ".local/state/omarchy/agents/usage"
            rec = json.loads((d / f"{self.brain_name}.json").read_text())
            lim = sorted(rec.get("limits", []), key=lambda l: -float(l.get("percent", 0)))
            parts = [f"{round(float(l['percent']) * 100)} percent of your {l['label'].split('(')[0].strip().lower()} limit"
                     for l in lim[:2]]
            return f"On {self.brain.label}, you've used " + " and ".join(parts) + "." if parts else "I don't have usage numbers right now."
        except Exception:
            return "I couldn't read the usage numbers."

    @property
    def brain(self):
        return self.brains[self.brain_name]

    def switch_brain(self, name: str, announce=True, persist=True) -> str:
        """persist=False is a failover (a usage limit, an outage): temporary. Your chosen brain stays `home_brain`
        and comes back by itself after half an hour (ask_brain), and after a restart."""
        if name not in self.brains:
            return f"{name.title()} isn't installed on this machine."
        if name == self.brain_name:
            return f"I'm already running on {self.brain.label}."
        self.brain_name = name
        if persist:
            self.cfg["brain"] = name
            self.home_brain = name
            save_setting("brain", name)
        else:
            self.failover_at = time.time()
        threading.Thread(target=self.brain.warm, daemon=True).start()
        self.push()
        log({"event": "brain", "brain": name})
        return f"Switching to {self.brain.label}. Same memory, same tools." if announce else ""

    BRAIN_INTENTS = [
        (re.compile(r"\b(switch|change|swap|use|go|move|to)\b.*\b(codex|codecs|kodex|chat ?gpt|gpt|open ?ai)\b", re.I), "codex"),
        (re.compile(r"\b(switch|change|swap|use|go|move)\b.*\b(claude|anthropic)\b", re.I), "claude"),
    ]
    WHICH_BRAIN = re.compile(r"(\b(which|what)\b.*\b(brain|model|ai|engine)\b)|"
                             r"(\bare you\b.*\b(claude|chat ?gpt|gpt|codex|open ?ai)\b)", re.I)

    def brain_intent(self, text: str):
        for rx, name in self.BRAIN_INTENTS:
            if rx.search(text):
                return self.switch_brain(name)
        if self.WHICH_BRAIN.search(text) and len(text.split()) <= 10:
            other = [b.label for n, b in self.brains.items() if n != self.brain_name]
            alt = f" I can switch to {other[0]} whenever you like." if other else ""
            return f"I'm running on {self.brain.label} right now.{alt}"
        return None

    def _watchdog(self, brain, started):
        """Never hang on "Thinking": silence for 75 s, or 4 minutes in total, stops the turn."""
        while brain.busy:
            time.sleep(1)
            now = time.monotonic()
            if brain.busy and (now - brain.last_event > 75 or now - started > 240):
                print(f"watchdog: stopping {brain.name} (quiet {now - brain.last_event:.0f}s, total {now - started:.0f}s)", flush=True)
                self.timed_out = True
                brain.interrupt()
                return

    # ---- the quick lane (fast.py) ----
    QUICK_SKIP = re.compile(
        r"^\W*(please\W+)?(can you\W+|could you\W+|would you\W+)?(please\W+)?"
        r"(open|close|launch|start|stop|play|pause|resume|skip|show|find|search|look ?up|google|check|"
        r"set|turn|switch|change|install|update|download|delete|remove|move|copy|rename|send|email|"
        r"write|create|make|build|fix|run|remind|remember|save|note|schedule|book|read|summari[sz]e|"
        r"translate|go to|navigate|take a|screenshot|mute|unmute|lock|increase|decrease|raise|lower|"
        r"use|press|click|type|scroll|order|compare)\b"
        r"|\b(in|on|with) your (own )?(browser|shell|terminal)\b|\b(playing|running|open) (right )?now\b"
        r"|\bhow (much|many|full|hot|fast|long|big)\b.*\b(disk|drive|memory|ram|cpu|pc|computer|laptop|storage|uptime)\b"
        r"|\b(weather|forecast|news|headlines|price|prices|stock|exchange rate|score|latest|today'?s|"
        r"on my screen|this page|my (email|inbox|calendar|files?|downloads)|spotify)\b", re.I)

    def _quick_ok(self, text: str) -> bool:
        """Should the quick lane get the first go at this? It hands over by itself when
        it can't answer; this only skips the round trip where the answer is obvious."""
        if not self.fast or self._pending_choice or self.artifact or self.drive:
            return False
        if self.QUICK_SKIP.search(text):
            self.quick_mark = "skipped"
            return False
        # The full brain just asked something: the answer belongs to it.
        if self.route == "brain" and (self.reply or "").rstrip().endswith("?") and \
                time.time() - self.last_talk < 180:
            return False
        if self.cfg.get("router", True):
            from martin import router
            skip, p = router.needs_brain(text)     # local classifier, ~10 ms, no tokens
            if skip:
                self.quick_mark = "routed"
                return False
        if self.cfg.get("decision", True) and self.cfg.get("decision_route", False):
            verdict, p, ms = decision.route(text, 0.9)     # only a near-certain "needs the brain" counts
            if verdict == "brain":
                decision.record("route", verdict=verdict, p=round(p, 2), ms=ms, saved_tokens=decision.TOKENS_PER_QUICK_CALL)
                self.quick_mark = "routed"
                return False
        return reachable(BRAIN_HOSTS["claude"])

    def ask_fast(self, text: str):
        """The quick lane's answer, "" if it was stopped, or None to use the full brain."""
        from martin.fast import FastError
        prefix = self.situation() + "\n" + self._from_where() + self._recalled(text) + self._missed_for("fast")
        try:
            return self.fast.ask(prefix + text)
        except FastError as e:
            print("fast lane:", e, flush=True)
            return ""                      # already talking; don't start over on the brain
        except Exception as e:
            print("fast lane failed:", repr(e), flush=True)
            self.fast.reset()
            return None

    def _remember_exchange(self, route, heard, reply):
        """Queue this exchange for whichever side didn't see it."""
        item = (time.time(), heard, reply)
        if route == "quick":
            targets = ["brain"]
        elif route == "brain":
            targets = ["fast"]
        else:                                  # instant local commands: neither saw them
            targets = ["fast", "brain"]
        for t in targets:
            if t == "fast" and not self.fast:
                continue
            self.missed[t] = (self.missed[t] + [item])[-6:]

    def _missed_for(self, side: str, fresh: bool = False) -> str:
        items, self.missed[side] = self.missed[side], []
        if not items or fresh:                  # a fresh brain reads the whole log timeline
            return ""
        who = "your quick side" if side == "brain" else "your full side (with tools)"
        lines = "\n".join(f"- {datetime.fromtimestamp(t):%H:%M} You: {h}\n  {self.name} ({who}): {r[:220]}"
                          for t, h, r in items)
        return f"(Meanwhile, answered by {who}; the user heard these:\n{lines})\n"

    def ask_brain(self, text: str) -> str:
        """Ask the active brain; if it fails (usage limit, auth), fall back to the other."""
        self.timed_out = False
        home = getattr(self, "home_brain", None)
        if home and home != self.brain_name and time.time() - getattr(self, "failover_at", 0) > 1800 and home in self.brains:
            self.switch_brain(home, announce=False, persist=False)       # try your own brain again; fail over again if it's still down
            self.failover_at = 0
        # Offline? Say so in ~1 s instead of waiting out timeouts on both brains.
        if not reachable(BRAIN_HOSTS.get(self.brain_name, "")):
            others = [n for n in self.brains if n != self.brain_name and reachable(BRAIN_HOSTS.get(n, ""))]
            if not others:
                print(f"brain {self.brain_name}: network unreachable, answering offline", flush=True)
                return local.stand_in(text) or OFFLINE_REPLY
            self.switch_brain(others[0], announce=False, persist=False)
        started = time.monotonic()
        threading.Thread(target=self._watchdog, args=(self.brain, started), daemon=True).start()
        try:
            return self.brain.ask(self.with_context(text))
        except Interrupted:
            if self.timed_out:
                return "That was taking too long, so I stopped. Want me to try a different way?"
            return ""                                  # you interrupted: say nothing
        except BrainError as e:
            print(f"brain {self.brain_name} failed:", e, flush=True)
            if NET_ERROR.search(str(e)):
                _reach.clear()                       # re-probe now, not in 20 s
                if not reachable(BRAIN_HOSTS.get(self.brain_name, "")):
                    others = [n for n in self.brains if n != self.brain_name and reachable(BRAIN_HOSTS.get(n, ""))]
                    if not others:
                        return local.stand_in(text) or OFFLINE_REPLY
            others = [n for n in self.brains if n != self.brain_name]
            if not others:
                self.brain.reset()                   # the next try starts anew, with whatever was fixed
                if SIGNED_OUT.search(str(e)):
                    return SIGNED_OUT_REPLY
                return local.stand_in(text) or f"My brain isn't answering right now. {str(e)[:120]}"
            failed = self.brain.label
            self.brain.reset()
            self.switch_brain(others[0], announce=False, persist=False)
            self.set_activity(f"{failed} unavailable, using {self.brain.label}")
            threading.Thread(target=self._watchdog, args=(self.brain, time.monotonic()), daemon=True).start()
            try:
                reply = self.brain.ask(self.with_context(text))
                return f"{failed} isn't available, so I've switched to {self.brain.label}. " + reply
            except BrainError as e2:
                if said := local.stand_in(text):
                    return said
                return f"Neither brain is answering right now. {str(e2)[:120]}"

    # ---- continuity ----
    STATE_FILE = WORK / ".martin-state.json"

    def _load_memory_state(self):
        try:
            st = json.loads(self.STATE_FILE.read_text())
            self.last_talk, self.topic = float(st.get("last_talk", 0)), st.get("topic", "")
        except Exception:
            pass

    def _save_memory_state(self):
        try:
            self.STATE_FILE.write_text(json.dumps({"last_talk": self.last_talk, "topic": self.topic}))
        except OSError:
            pass

    @staticmethod
    def live_facts() -> str:
        now = datetime.now()
        facts = [now.strftime("%A %d %B %Y, %H:%M")]
        if WINDOWS:
            from martin.host import desktop
            bat, net = desktop.battery(), desktop.network()
            if bat:
                facts.append(f"battery {bat['pct']}% ({bat['status'].lower()})")
            return "[Now: " + "; ".join([*facts, f"online through {net}" if net else "offline"]) + "]"
        try:
            bat = next(Path("/sys/class/power_supply").glob("BAT*"))
            cap = (bat / "capacity").read_text().strip()
            status = (bat / "status").read_text().strip().lower()
            facts.append(f"battery {cap}% ({status})")
        except (StopIteration, OSError):
            pass
        try:
            # Active connections only: "dev wifi" can trigger a rescan and blow the timeout.
            out = subprocess.run(["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show", "--active"],
                                 capture_output=True, text=True, timeout=1).stdout
            ssid = next((l.split(":", 1)[1] for l in out.splitlines() if l.startswith("802-11-wireless:")), "")
            facts.append(f"Wi-Fi {ssid}" if ssid else "Wi-Fi not connected")
        except Exception:
            pass
        return "[Now: " + "; ".join(facts) + "]"

    @staticmethod
    def ago(seconds: float) -> str:
        s = int(max(0, seconds))
        if s < 90:
            return "just now" if s < 20 else f"{s} seconds ago"
        m = s // 60
        if m < 90:
            return f"{m} minutes ago"
        h = m // 60
        if h < 36:
            return f"{h} hours ago"
        return f"{h // 24} days ago"

    def situation(self) -> str:
        """live_facts plus the window you're in (screen.py)."""
        from martin import briefing as B
        window = self.focus.describe() if self.focus and not guardrails.private() else ""
        extra = [x for x in (window, workspace.context(), B.context_line(B.load())) if x]
        facts = self.live_facts()
        return facts[:-1] + "; " + "; ".join(extra) + "]" if extra else facts

    def _from_where(self) -> str:
        """Who writes from the phone isn't looking at this screen."""
        return ("(This came from their paired phone, so the phone link works. They read your answer there and may be away from this PC: "
                "words, tables, links and pictures you show appear on the phone, but windows you open don't. \"Here\" and \"this phone\" mean that phone: `martin phone do` acts on it.)\n") if self.turn_from == "phone" else ""

    def with_context(self, text: str) -> str:
        facts = self.situation()
        if self.last_talk:
            facts = facts[:-1] + f"; last exchange {self.ago(time.time() - self.last_talk)}]"
        carry = self._missed_for("brain", fresh=self.brain.fresh) + tone.context()
        if self.cut_at:
            carry += f"(The user cut in while you were talking; the last they heard was: \u201c\u2026{self.cut_at}\u201d. Don't start over unless asked.)\n"
            self.cut_at = ""
        if self.carry and self.brain.fresh:
            carry = f"(Summary of our conversation before it was compacted: {self.carry})\n"
            self.carry = ""
        return facts + "\n" + self._from_where() + selection.context(self, text) + self.jobs.context(text) + self._recalled(text) + carry + self._with_history(text)

    def _recalled(self, text: str) -> str:
        """Older conversations and notes relevant to this request (recall.memories_for,
        ~10 ms, local), or "". Cached so both lanes share one lookup."""
        if not self.cfg.get("recall", True):
            return ""
        from martin.memory_control import cache_stamp
        stamp=cache_stamp()
        hit = getattr(self, "_recall_cache", None)
        if hit and hit[0] == text and len(hit)>2 and hit[2]==stamp:
            return hit[1]
        try:
            from martin import recall
            block = recall.memories_for(text)
        except Exception as e:
            print("recall:", repr(e), flush=True)
            block = ""
        block = block + "\n" if block else ""
        try:
            block += notes.facts_for(text)
        except OSError as e:
            print("notes:", repr(e), flush=True)
        self._recall_cache = (text, block,stamp)
        return block

    def _with_history(self, text: str) -> str:
        """A fresh brain session gets a *timeline*: recent exchanges verbatim, earlier
        ones as timestamped one-liners, older days as journal summaries."""
        if not self.brain.fresh:
            return text
        now = time.time()
        turns = []
        try:
            for f in sorted((WORK / "logs").glob("*.jsonl"))[-2:]:
                for line in f.read_text().splitlines():
                    e = json.loads(line)
                    if e.get("heard") and e.get("reply"):
                        e["t"] = datetime.fromisoformat(e["ts"]).timestamp()
                        turns.append(e)
        except Exception:
            pass
        recent = [e for e in turns if now - e["t"] < 45 * 60][-4:]
        earlier = [e for e in turns if 45 * 60 <= now - e["t"] < 18 * 3600][-8:]
        parts = []
        if self.topic:
            parts.append(f"Last thing we worked on: {self.topic} ({self.ago(now - self.last_talk)}).")
        if earlier:
            parts.append("Earlier:\n" + "\n".join(
                f"- {datetime.fromtimestamp(e['t']):%H:%M} ({self.ago(now - e['t'])}): you asked \"{e['heard'][:90]}\""
                for e in earlier))
        if recent:
            parts.append("Just before this:\n" + "\n".join(
                f"- {datetime.fromtimestamp(e['t']):%H:%M} You: {e['heard']}\n  {self.name}: {e['reply'][:220]}" for e in recent))
        journal = self.journal_digest()
        if journal:
            parts.append(journal)
        if not parts:
            return text
        return ("(Your short-term memory, oldest to newest. Use it for continuity; don't recite it.\n"
                + "\n".join(parts) + ")\n\n" + text)

    # ---- episodic memory: a daily journal written when conversations go quiet ----
    JOURNAL = WORK / "memory" / "journal"

    def journal_digest(self) -> str:
        out = []
        for day, label in ((datetime.now(), "Today"), (datetime.fromtimestamp(time.time() - 86400), "Yesterday")):
            f = self.JOURNAL / f"{day:%Y-%m-%d}.md"
            if f.exists():
                txt = f.read_text().strip()
                out.append(f"{label}'s journal:\n{txt[-1200:]}")
        return "\n".join(reversed(out))

    def write_journal(self, started: float):
        """Summarize the conversation that just went quiet into today's journal."""
        if guardrails.private() or guardrails.panicked():
            return
        try:
            summary = self.brain.ask(self._missed_for("brain") +
                                     "This conversation has gone quiet. In at most 3 short lines of English, "
                                     "summarize what we did and anything left open, for your own journal. "
                                     "Only the lines.")
        except BrainError:
            return
        summary = re.sub(r"^\s*TOPIC:.*$", "", summary, flags=re.M).strip()
        if not summary:
            return
        self.JOURNAL.mkdir(parents=True, exist_ok=True)
        f = self.JOURNAL / f"{datetime.now():%Y-%m-%d}.md"
        head = f"## {datetime.fromtimestamp(started):%H:%M}–{datetime.now():%H:%M}"
        with open(f, "a") as fh:
            fh.write(f"{head}\n{summary}\n\n")
        print("journal: wrote", head, flush=True)

    # ---- acting in time: reminders ----
    REMINDERS = WORK / "reminders.json"

    def add_reminder(self, at: str, text: str):
        try:
            when = datetime.fromisoformat(at.strip()).timestamp()
        except ValueError:
            m = re.match(r"(?:in\s+)?(\d+)\s*(s|sec|m|min|minutes?|h|hours?)\b", at.strip(), re.I)
            if not m:
                print("remind: can't parse time", at, flush=True)
                return
            n, unit = int(m.group(1)), m.group(2).lower()
            when = time.time() + n * (1 if unit.startswith("s") else 3600 if unit.startswith("h") else 60)
        items = self._reminders()
        items.append({"at": when, "text": text})
        self.REMINDERS.write_text(json.dumps(items, indent=1))
        self.push()
        log({"event": "reminder-set", "at": datetime.fromtimestamp(when).isoformat(timespec="minutes"), "text": text})

    def _reminders(self):
        try:
            return json.loads(self.REMINDERS.read_text())
        except (OSError, ValueError):
            return []

    def due_reminders(self):
        items, now = self._reminders(), time.time()
        due = [r for r in items if r["at"] <= now]
        if not due or self.locked() and not self.ambient.curtain():    # behind the lock screen they wait for you
            return
        self.REMINDERS.write_text(json.dumps([r for r in items if r["at"] > now], indent=1))
        self.push()
        for r in due:
            line = f"Reminder: {r['text']}"
            log({"event": "reminder", "text": r["text"]})
            notify(self.name, line, "appointment-soon")
            while self.state not in ("idle",):      # don't talk over an ongoing exchange
                time.sleep(2)
            if self.attention.delivery("urgent") != "speak":     # a meeting, quiet mode: the Island only
                self.notice("soon", r["text"], "NOW", sub="reminder", ttl=20)
                continue
            self.set_state("speaking", heard="", reply=line)
            self.speak(line)
            self.followup(10.0)

    # ---- control socket ----
    async def handler(self, ws):
        self.clients.add(ws)
        try:
            await self._serve(ws)
        except websockets.ConnectionClosed:
            pass
        finally:
            self.clients.discard(ws)
            self.chat_clients.discard(ws)
            if ws in self.islands:
                self.islands.discard(ws)
                self.push()

    async def _serve(self, ws):
        if True:
            await ws.send(json.dumps(self.snapshot()))
            async for raw in ws:
                try:
                    cmd = json.loads(raw)
                except ValueError:
                    continue
                c = cmd.get("cmd")
                if c == "listen":
                    self.toggle_listen()
                elif c == "listen_now":            # no greeting (tests, power users)
                    self.wake()
                elif c == "cancel":
                    self.cancel()
                elif c == "ask" and cmd.get("text"):
                    chat = cmd.get("chat") if (cmd.get("remote") and ws in self.chat_clients) else None
                    threading.Thread(target=self.handle_text, args=(cmd["text"],),
                                     kwargs={"speak": cmd.get("speak", True), "notify_reply": cmd.get("notify", False),
                                             "seen": bool(cmd.get("seen")),      # a chat window shows the answer itself
                                             "source": chat or ("phone" if cmd.get("remote") else "typed"),
                                             "remote": bool(cmd.get("remote")), "chat": chat,
                                             "untrusted": cmd.get("untrusted") if chat else None},
                                     daemon=True).start()
                elif c == "helper" and cmd.get("task"):
                    ok, text = await asyncio.to_thread(self.run_helper, str(cmd["task"])[:4000])
                    await ws.send(json.dumps({"type": "helper_result", "ok": ok, "text": text}))
                elif c == "brain_options":
                    o = await asyncio.to_thread(self.brain_options, cmd.get("brain"))
                    await ws.send(json.dumps({"type": "brain_options", **o, "picker": cmd.get("picker"),
                                              "text": await asyncio.to_thread(self.options_text, cmd.get("brain"))}))
                elif c == "brain_set":
                    ok, msg_ = await asyncio.to_thread(self.set_brain_option, str(cmd.get("key")), str(cmd.get("value")), cmd.get("brain"))
                    o = await asyncio.to_thread(self.brain_options, cmd.get("brain"))
                    await ws.send(json.dumps({"type": "brain_options", **o, "ok": ok, "message": msg_, "picker": None}))
                elif c == "context":
                    await ws.send(json.dumps({"type": "context", **self.context_snapshot(), "text": self.context_text()}))
                elif c in ("compact", "new_session"):
                    which = cmd.get("brain") if cmd.get("brain") in self.brains else None
                    if c == "compact":
                        out = await asyncio.to_thread(self.compact_brain, self.brains[which] if which else self.brain, "asked")
                    else:
                        out = await asyncio.to_thread(self.new_session, which)
                    await ws.send(json.dumps({"type": "context_result", "text": out}))
                elif c == "ask_audio" and cmd.get("audio") and ws in self.chat_clients:
                    threading.Thread(target=self._chat_audio, args=(cmd,), daemon=True).start()
                elif c == "confirm_answer" and ws in self.chat_clients:
                    pend = self.chat_confirms.get(str(cmd.get("id")))
                    if pend:
                        pend["ok"] = bool(cmd.get("ok"))
                        pend["event"].set()
                elif c == "hello" and cmd.get("role") == "chat":
                    self.chat_clients.add(ws)
                    self.push_presence(force=True)
                elif c == "set" and cmd.get("key") == "presence" and cmd.get("value") in ("adaptive", "island", "stage"):
                    self.cfg["presence"] = cmd["value"]
                    save_setting("presence", cmd["value"])
                    self.push()
                elif c == "set" and cmd.get("key") in ("model", "effort", "fast_lane", "command_match", "decision", "chat_push",
                                                       "chat_push_always", "chat_when_locked", "context_auto"):
                    k, v = cmd["key"], cmd.get("value")
                    if k in ("model", "effort"):
                        await asyncio.to_thread(self.set_brain_option, k, str(v))     # provider-aware (Claude or Codex)
                        self.push()
                        continue
                    ok = isinstance(v, bool)
                    if ok:
                        self.cfg[k] = v
                        save_setting(k, v)
                        if k in ("model", "effort"):
                            try:
                                self.brain.reset()          # the warm session restarts on the next ask with the new setting
                            except Exception as e:
                                print("set:", repr(e), flush=True)
                        self.push()
                elif c == "set" and cmd.get("key") in ("wake_word", "clap_wake", "immersive", "chime", "notify"):
                    self.cfg[cmd["key"]] = bool(cmd.get("value"))
                    save_setting(cmd["key"], self.cfg[cmd["key"]])
                    self.ears.ensure()
                    self.push()
                elif c == "voice" and cmd.get("id"):
                    threading.Thread(target=self.change_voice, args=(cmd["id"], bool(cmd.get("preview"))), daemon=True).start()
                elif c == "browser" and isinstance(cmd.get("args"), list) and cmd["args"]:
                    ok, text = await asyncio.to_thread(self.browser.call, [str(a) for a in cmd["args"]])
                    await ws.send(json.dumps({"type": "browser_result", "ok": ok, "text": text}))
                elif c == "confirm" and cmd.get("desc"):
                    ok = await asyncio.to_thread(self.confirm, cmd["desc"])
                    await ws.send(json.dumps({"type": "confirm_result", "id": cmd.get("id"), "ok": ok}))
                elif c == "drive":                       # martin-ui wants a window on stage
                    ok = bool(self.cfg["immersive"]) and self.state != "idle"
                    if ok:
                        if self.artifact:
                            self.close_artifact()
                        self.drive = {"app": cmd.get("app", ""), "caption": cmd.get("caption", "")}
                        self.promote("drive", push=False)
                        self.push()
                    await ws.send(json.dumps({"type": "drive", "ok": ok}))
                elif c == "drive_end":
                    self.drive = None
                    self.push()
                elif c == "confirm_answer":             # UI buttons / tests
                    # A press names the question it was drawn for, so a late one never answers the next.
                    if self.confirm_pending and cmd.get("id") in (None, self.confirm_pending["id"]):
                        self.confirm_pending["ok"] = bool(cmd.get("ok"))
                        self.confirm_pending["event"].set()
                elif c == "artifact":
                    from martin import artifacts as A
                    try:
                        art = A.load(cmd["id"]) if cmd.get("id") else A.prepare(cmd.get("data") or json.loads(Path(cmd["path"]).read_text()))
                        self.show_artifact(art)
                        await ws.send(json.dumps({"type": "ok", "id": art["id"] if art else None}))
                    except Exception as e:
                        await ws.send(json.dumps({"type": "error", "error": str(e)}))
                elif c == "delegate":
                    from martin.job_boundaries import delegation
                    try:
                        spec=delegation(cmd,Path.home())
                        if spec['connectors'] and not self.cfg.get('jobs_connectors',True):raise ValueError('Connected services are disabled for background jobs.')
                        job=await asyncio.to_thread(self.jobs.start,**spec)
                        result=dict(type='delegation_result',ok=True,job=job,text='Task created with '+('Read & report' if spec['policy']=='read_only' else 'Review changes')+' scope.')
                    except (ValueError,OSError) as error:result=dict(type='delegation_result',ok=False,text=str(error))
                    await ws.send(json.dumps(dict(result,requestId=str(cmd.get('requestId','')))))
                elif c == "routine":
                    from martin.routines import run_request
                    try:result=await asyncio.to_thread(run_request,cmd,self)
                    except (OSError,ValueError,TypeError,KeyError) as error:result=dict(ok=False,text=str(error))
                    await ws.send(json.dumps(dict(result,type="routine_result",requestId=str(cmd.get("requestId","")))))
                elif c == "parameter_command":
                    from martin.command_params import execute
                    result = await asyncio.to_thread(execute, str(cmd.get("id", "")), cmd.get("parameters"), self)
                    await ws.send(json.dumps(dict(type="parameter_command_result", requestId=str(cmd.get("requestId", "")), **result)))
                elif c == "checkpoint":
                    from martin import checkpoint_review
                    result = await asyncio.to_thread(checkpoint_review.request, cmd, self.jobs)
                    await ws.send(json.dumps(result))
                elif c == "job" and cmd.get("action") in ("tell", "ask", "approve", "deny", "answer", "gate", "show", "result", "waiting", "plan", "plan_update"):
                    result = await asyncio.to_thread(self.jobs.request, cmd)
                    await ws.send(json.dumps(result))
                elif c == "chip" and cmd.get("kind") == "job-ask":
                    parts = str(cmd.get("action", "")).split(":", 2)
                    if len(parts) == 3 and parts[0] in ("answer", "approve", "deny"):
                        result = await asyncio.to_thread(self.jobs.request, dict(action=parts[0], ref=parts[1], item=parts[2]))
                        await ws.send(json.dumps(result))
                elif c in ("open", "launch", "remind", "job"):
                    error = ""
                    try:
                        await asyncio.to_thread(self.handle_request, cmd)
                    except OSError as e:                     # no such program, file or link
                        error = str(e) or repr(e)
                        print(f"{c}: {error}", flush=True)
                    if cmd.get("answer"):
                        await ws.send(json.dumps({"type": "done", "error": error}))
                elif c == "feedback" and cmd.get("kind") in ("positive", "negative"):
                    thumb = "(thumbs up on the Island)" if cmd["kind"] == "positive" else "(thumbs down on the Island)"
                    await asyncio.to_thread(self._feedback, thumb, cmd["kind"])
                elif c == "ability":                    # a feature of its own (abilities.py)
                    await ws.send(json.dumps(await asyncio.to_thread(abilities.call, self, cmd)))
                elif c == "page":                       # a button on one of their pages in mission control
                    await ws.send(json.dumps(await asyncio.to_thread(abilities.press, self, cmd)))
                elif c == "mission":                    # everything mission control draws, for whoever asked
                    from martin import mission
                    await ws.send(json.dumps(await asyncio.to_thread(mission.request, self)))
                elif c == "memory":
                    from martin import mission
                    await ws.send(json.dumps(await asyncio.to_thread(mission.memory, cmd)))
                elif c == "jobs":
                    await ws.send(json.dumps({"type": "jobs", "jobs": self.jobs.list(), "text": self.jobs.describe()}))
                elif c == "watch":
                    await ws.send(json.dumps(await asyncio.to_thread(self.heartbeat.request, cmd)))
                elif c == "heartbeat":
                    if cmd.get("action") == "tick":
                        await asyncio.to_thread(self.heartbeat.tick, True)
                    elif cmd.get("action") == "think":
                        await asyncio.to_thread(self.heartbeat.maybe_think, True)
                    await ws.send(json.dumps({"type": "heartbeat", **self.heartbeat.status(),
                                              "attention": self.attention.describe()}))
                elif c == "attention":
                    if cmd.get("mode") in ("auto", "engaged", "quiet"):
                        self.attention.set_mode(cmd["mode"], float(cmd.get("minutes") or 0))
                    await ws.send(json.dumps({"type": "attention", **self.attention.describe()}))
                elif c == "task" and cmd.get("id"):          # a press on a heartbeat alert's Island
                    await asyncio.to_thread(self.heartbeat.task_action, str(cmd["id"]), str(cmd.get("action", "dismiss")))
                elif c == "chip" and cmd.get("kind") == "job" and str(cmd.get("action", "")).startswith("show:"):
                    await asyncio.to_thread(self.jobs.show_result, str(cmd["action"])[5:])
                elif c == "artifact_close":
                    self.close_artifact()
                elif c == "pin":
                    self.pin_artifact()
                elif c == "pinned" and cmd.get("id"):
                    self._finish_pin(cmd["id"], cmd.get("thumb", ""))
                elif c == "choose" and "index" in cmd:
                    self.choose(int(cmd["index"]))
                elif c == "brain" and cmd.get("name"):
                    msg = self.switch_brain(cmd["name"])
                    if cmd.get("speak"):
                        threading.Thread(target=self.voice.say, args=(msg,), daemon=True).start()
                elif c == "anchor" and cmd.get("kind") in ("desktop", "panel"):
                    a = {k: cmd.get(k) for k in ("x", "y", "w", "winW", "winH", "edge", "sphere", "hud")}
                    if cmd.get("gone"):
                        self.anchors.pop(cmd["kind"], None)
                        if cmd["kind"] == "desktop":
                            self.desktop.forget()
                    else:
                        self.anchors[cmd["kind"]] = a
                        if cmd["kind"] == "desktop" and a.get("w"):
                            self.desktop.set_rect(a["x"], a["y"], a["w"], a["w"])
                    self.push({"type": "anchors", "anchors": self.anchors})
                elif c == "notice" and cmd.get("title"):
                    self.notice(cmd.get("kind", "info"), cmd["title"], cmd.get("body", ""), cmd.get("sub", ""),
                                ttl=float(cmd.get("ttl", 6)), value=cmd.get("value"))
                elif c == "booted":                      # the boot finale let the user in
                    self.ambient._save(briefed=datetime.now().strftime("%Y-%m-%d"))  # the hello was the briefing's greeting
                    if cmd.get("talk"):
                        threading.Thread(target=self.wake, daemon=True).start()
                    elif self.cfg.get("boot_voice", True) and self.state == "idle":
                        line = f"{self.boot_greeting} {phrases.status()}"
                        def hello(line=line):
                            self.set_state("speaking", heard="", reply=line)
                            self.speak(line)
                            self.set_state("idle")
                        threading.Thread(target=hello, daemon=True).start()
                elif c == "clip" and cmd.get("action"):  # a chip on the clipboard card
                    threading.Thread(target=self.clip.act, args=(str(cmd["action"]),), daemon=True).start()
                elif c == "brief":                       # show today's briefing again
                    self.ambient._save(briefed="")
                    threading.Thread(target=self.ambient.maybe_brief, daemon=True).start()
                elif c == "hello" and cmd.get("role") == "island":
                    self.islands.add(ws)
                    self.push()
                elif c == "overlay":
                    self.docked = bool(cmd.get("docked", True))
                    self.morph_kind = cmd.get("kind", "")
                    self.push({"type": "overlay", "docked": self.docked, "morphKind": self.morph_kind})
                elif c == "say" and cmd.get("text"):
                    def speak(text=cmd["text"]):
                        self.set_state("speaking", reply=text, heard="")
                        self.speak(text)
                        self.set_state("idle")
                    threading.Thread(target=speak, daemon=True).start()
                elif c == "theme_changed":
                    self.push()
                elif c == "status":
                    await ws.send(json.dumps(self.snapshot()))

    # ---- requests from sandboxed brains (they can write files, not reach the desktop) ----
    REQUESTS = WORK / ".requests"

    def handle_request(self, req: dict):
        c = req.get("cmd")
        env = dict(os.environ)
        env.pop("GTK_IM_MODULE", None); env.pop("QT_IM_MODULE", None)
        if c == "open" and req.get("target"):
            host.open_target(req["target"], env)
        elif c == "launch" and req.get("argv"):
            host.launch([str(a) for a in req["argv"]], env)
        elif c == "artifact":
            from martin import artifacts as A
            self.show_artifact(A.load(req["id"]) if req.get("id") else A.prepare(req["data"]))
        elif c == "artifact_close":
            self.close_artifact()
        elif c == "pin":
            self.pin_artifact()
        elif c == "remind":
            self.add_reminder(req.get("at", ""), req.get("text", ""))
        elif c == "job" and req.get("action") == "start" and str(req.get("instructions", "")).strip():
            self.jobs.start(str(req.get("title", "")), str(req["instructions"]))
        elif c == "job" and req.get("action") in ("tell", "ask", "approve", "deny", "answer", "gate", "show", "result", "waiting", "plan", "plan_update"):
            return self.jobs.request(req)
        elif c == "job" and req.get("action") == "cancel":
            self.jobs.cancel(str(req.get("ref", "")))
        elif c == "watch":
            return self.heartbeat.request(req)
        elif c == "ui" and isinstance(req.get("argv"), list) and req.get("reply"):
            threading.Thread(target=self._relay_ui, args=(req, env), daemon=True).start()

    def _relay_ui(self, req, env):
        """martin-ui from a sandboxed brain: run it here (the gate still applies inside it)."""
        if True:
            reply = Path(req["reply"]).expanduser()
            if Path.home() / "Martin" / ".requests" not in reply.parents:
                return
            r = subprocess.run([str(Path.home() / ".local/bin/martin-ui"), *map(str, req["argv"])],
                               capture_output=True, text=True, timeout=120, env=dict(env, MARTIN_UI_RELAYED="1"))
            tmp = reply.with_suffix(".tmp")
            tmp.write_text(f"{r.returncode}\n{r.stdout}{r.stderr[-2000:] if r.returncode else ''}")
            tmp.replace(reply)

    async def watch_requests(self):
        self.REQUESTS.mkdir(parents=True, exist_ok=True)
        while True:
            await asyncio.sleep(0.25)
            for f in sorted(self.REQUESTS.glob("*.json")):
                try:
                    req = json.loads(f.read_text())
                    f.unlink()
                    await asyncio.to_thread(self.handle_request, req)
                except Exception as e:
                    print("request failed:", f.name, repr(e), flush=True)
                    f.unlink(missing_ok=True)

    async def housekeeping(self):
        while True:
            await asyncio.sleep(15)
            idle = float(self.cfg["session_idle_minutes"]) * 60
            b = self.brain
            if b.proc and not b.fresh and b.last_used and time.monotonic() - b.last_used > idle and self.state == "idle":
                await asyncio.to_thread(self.write_journal, time.time() - (time.monotonic() - b.last_used) - 60)
            for br in self.brains.values():
                if br.proc:
                    br.expire_if_idle()
            if self.fast and self.fast.proc and not self.fast.busy:
                self.fast.expire_if_idle()
            await asyncio.to_thread(self.due_reminders)
            await asyncio.to_thread(self.ambient.heads_up)
            self.day.tick()
            self.attention.current_mode()               # lets "quiet for an hour" run out on its own
            if time.monotonic() - getattr(self, "_pruned", -1e9) > 3600:
                self._pruned = time.monotonic()
                from martin import checkpoints
                await asyncio.to_thread(checkpoints.prune)

    async def main(self):
        self.loop = asyncio.get_running_loop()
        threading.Thread(target=self.brain.warm, daemon=True).start()
        if self.fast:
            threading.Thread(target=self.fast.warm, daemon=True).start()
        self.ears.ensure()
        asyncio.create_task(self.housekeeping())
        self.ambient.start()
        self.clip.start()
        if host.WINDOWS:
            windowing.start(self)
        self.heartbeat.start()
        asyncio.create_task(self.watch_requests())
        async with websockets.serve(self.handler, "127.0.0.1", PORT, **host.WS_GUARD):
            await asyncio.Future()


def save_setting(key, value):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    text = CONFIG.read_text(encoding="utf-8") if CONFIG.exists() else "[martin]\n"
    js = lambda v: json.dumps(v, ensure_ascii=False)
    line = f"{key} = " + ("{ " + ", ".join(f"{js(k)} = {js(v)}" for k, v in value.items()) + " }" if isinstance(value, dict) else js(value))
    if re.search(rf"^{key}\s*=.*$", text, flags=re.M):
        text = re.sub(rf"^{key}\s*=.*$", lambda _: line, text, flags=re.M)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    CONFIG.write_text(text, encoding="utf-8")


def run():
    from martin.host.supervise import env
    for k in set(os.environ) - set(env()):          # a Claude session's own settings, when it was started from one
        del os.environ[k]
    m = Martin()
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    asyncio.run(m.main())


if __name__ == "__main__":
    run()
