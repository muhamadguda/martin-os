"""Attention: when MARTIN keeps listening, when he folds away, and when he may speak up.

Three decisions, all local and free (no model call):

  follow-up window   after a spoken reply, how many seconds the mic stays open for an answer
                     without the wake word. 0 = stop listening and fold into the orb.
                       a question / an offer / options on screen   long
                       "Done." after a command                      none (a few seconds only
                                                                    for tweakable things: volume...)
                       an explanation                               scales with its length
                       a conversation in full swing                 longer, and still growing
                       a meeting, a video, the middle of the night  short or none
                     The window then learns: per kind of reply it keeps the share of follow-ups
                     you actually used, and widens or narrows accordingly (attention.json).
  overheard          a long run of words in the open follow-up window with no question or
                     command in it is a call, a video or the room, not you: ignore it, fold away.
  may I interrupt    proactive things (heartbeat, ambient alerts) are `speak`, `show` or `hold`
                     depending on the mode, the context and how urgent they are.

Modes, set by voice ("keep listening", "quiet for an hour", "that's all", "I'm back"):
  auto      the policy above (default)
  engaged   stay with me: long windows, no folding, until you end it or ten silent minutes pass
  quiet     do not disturb: no follow-ups, nothing spoken unprompted, urgent things show silently

Config: attention = true, quiet_hours = "23:00-07:00".
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

from martin.host import WINDOWS

STATE = Path.home() / "Martin" / "memory" / "attention.json"

MEETING = re.compile(r"zoom|teams|webex|skype|jitsi|google meet|meet\.google|whereby|gotomeeting|"
                     r"huddle|\bcall\b|discord|slack", re.I)
VIDEO = re.compile(r"youtube|netflix|twitch|vlc|mpv|plex|prime video|disney|stremio|kodi", re.I)
OFFER = re.compile(r"\b(want me to|shall i|should i|would you like|do you want|which (one|of)|"
                   r"which would|let me know|how about|any preference|your call|what do you think)\b", re.I)
TWEAK = re.compile(r"\b(volume|louder|quieter|softer|brightness|brighter|dimmer|next|previous|skip|"
                   r"pause|resume|play|scroll|zoom|mute|unmute|timer|night light|bluetooth)\b", re.I)
ACK_REPLY = re.compile(r"^\W*(done|okay|ok|of course|right away|consider it done|sure|opened?|closed?|"
                       r"set|muted|unmuted|paused|playing|turned (on|off)|cancelled|got it|noted|saved|"
                       r"on it|there you go|here it is|here you go|anytime)\b", re.I)

ENGAGE = re.compile(r"\b(keep listening|stay (with me|listening)|don'?t stop listening|"
                    r"i'?ll keep talking|conversation mode)\b", re.I)
QUIET = re.compile(r"\b(be quiet|go quiet|quiet mode|do not disturb|don'?t disturb me|leave me alone|"
                   r"focus mode|i'?m in a meeting|hold (my )?(calls|notifications))\b", re.I)
RESUME = re.compile(r"\b(i'?m back|you can (talk|speak)|stop being quiet|quiet mode off|resume|"
                    r"back to normal|auto mode|normal mode|you can interrupt)\b", re.I)
FOR = re.compile(r"\bfor (?:the next |about |another )?(half an|an?|one|two|three|five|ten|fifteen|twenty|thirty|\d+)"
                 r"\s*(minutes?|mins?|hours?|hrs?)\b", re.I)
NUMBER = {"half an": 0.5, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "five": 5, "ten": 10, "fifteen": 15,
          "twenty": 20, "thirty": 30}


def _hours(text: str):
    for a, b in re.findall(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})", text or ""):
        return a, b
    return "23:00", "07:00"


_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _in_window(now: str, a: str, b: str) -> bool:
    return (a <= now or now < b) if a > b else (a <= now < b)


class Attention:
    def __init__(self, m):
        self.m = m
        self.mode = "auto"
        self.until = 0.0                    # engaged/quiet expire here (0 = no limit)
        self.exchanges: list[float] = []    # wall times of recent exchanges, for momentum
        self.last = {}                      # the last follow-up decision: kind, secs, at
        self.stats = self._load()           # kind -> [used, offered], decayed

    # ---- persistence: what the follow-ups taught us ----
    def _load(self):
        try:
            return json.loads(STATE.read_text()).get("stats", {})
        except (OSError, ValueError):
            return {}

    def _save(self):
        try:
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps({"stats": self.stats}))
        except OSError:
            pass

    def enabled(self):
        return bool(self.m.cfg.get("attention", True))

    # ---- mode, by voice ----
    def current_mode(self) -> str:
        if self.mode != "auto" and self.until and time.time() > self.until:
            self.mode, self.until = "auto", 0.0
            self.m.push()
        return self.mode

    def set_mode(self, mode: str, minutes: float = 0):
        self.mode = mode
        self.until = time.time() + minutes * 60 if minutes else 0.0
        self.m.log({"event": "attention-mode", "mode": mode, "minutes": minutes})
        self.m.push()
        getattr(self.m, "push_presence", lambda force=False: None)()

    def intent(self, text: str):
        """Voice control of the mode. Returns the spoken line, or None if it isn't one."""
        t = re.sub(r"^(hey |ok |okay )?\w+[,:]\s+", "", text.lower().strip(" .!?"))
        if len(t.split()) > 14:
            return None
        if RESUME.search(t) and self.current_mode() != "auto":
            self.set_mode("auto")
            return "Back to normal. I'll speak up when it matters."
        if QUIET.search(t):
            minutes = 60.0 if re.search(r"disturb|focus|meeting|hold", t) else 20.0     # "be quiet" is shorter than "do not disturb"
            m = FOR.search(t)
            if m:
                raw = m.group(1).lower()
                n = int(raw) if raw.isdigit() else NUMBER.get(raw, 1)
                minutes = n * (60 if m.group(2).lower().startswith("h") else 1)
            self.set_mode("quiet", minutes)
            until = datetime.fromtimestamp(self.until).strftime("%H:%M")
            return f"Quiet until {until}. I'll only show what's urgent."
        if ENGAGE.search(t):
            self.set_mode("engaged", 10)
            return "I'm all ears. Say that's all when you're done."
        return None

    def ended(self):
        """The user closed the conversation ("that's all"): engaged mode ends with it."""
        if self.current_mode() == "engaged":
            self.set_mode("auto")

    # ---- context: what the user is in the middle of ----
    def context(self, playing: bool = False) -> dict:
        c = {"locked": self.m.locked(), "night": self._night(), "shift": self.on_shift(), "meeting": False, "video": False,
             "fullscreen": False, "playing": False, "app": ""}
        w = None
        try:
            w = self.m.focus.active() if self.m.focus else None
        except Exception:
            pass
        if w:
            c["app"] = w.get("app", "")
            blob = f"{w.get('class', '')} {w.get('app', '')} {w.get('title', '')}"
            c["fullscreen"] = bool(w.get("fullscreen"))
            c["meeting"] = bool(MEETING.search(blob)) and not re.search(r"konsole|terminal|code|kate", blob, re.I)
            c["video"] = bool(VIDEO.search(blob)) or (c["fullscreen"] and not c["meeting"])
        c["playing"] = media_playing() if playing else False     # a few D-Bus calls: only when asked
        return c

    def _night(self) -> bool:
        """Sleeping (config quiet_hours: your sleep, e.g. "02:30-13:30")."""
        a, b = _hours(str(self.m.cfg.get("quiet_hours", "23:00-07:00")))
        return _in_window(datetime.now().strftime("%H:%M"), a, b)

    def on_shift(self, when: datetime | None = None) -> bool:
        """At work: config shift = "16:00-01:00" on shift_days ("mon,tue,wed,thu,fri"). A shift that runs past
        midnight belongs to the day it started, so Friday's shift ends early Saturday."""
        shift = str(self.m.cfg.get("shift", ""))
        if not shift:
            return False
        a, b = _hours(shift)
        when = when or datetime.now()
        hhmm = when.strftime("%H:%M")
        if not _in_window(hhmm, a, b):
            return False
        started = when - timedelta(days=1) if (a > b and hhmm < b) else when
        days = [d.strip()[:3].lower() for d in str(self.m.cfg.get("shift_days", "mon,tue,wed,thu,fri")).split(",")]
        return _DAYS[started.weekday()] in days

    def social(self) -> bool:
        """The wind-down hour after work (config social_hours = "01:00-02:00"), when you may be out with friends."""
        s = str(self.m.cfg.get("social_hours", ""))
        if not s:
            return False
        a, b = _hours(s)
        return _in_window(datetime.now().strftime("%H:%M"), a, b)

    def chat_quiet(self, urgency: str) -> bool:
        """Should a Telegram ping arrive without a sound? Anything that is not urgent, while you sleep, work
        or are winding down."""
        return urgency != "urgent" and (self._night() or self.on_shift() or self.social())

    # ---- the follow-up window ----
    def classify(self, heard: str, reply: str, route: str, options: bool = False) -> str:
        r = (reply or "").strip()
        if options:
            return "choice"
        if r.endswith("?") or OFFER.search(r[-160:]):
            return "question"
        words = len(r.split())
        if words <= 7 and (ACK_REPLY.match(r) or route in ("local", "fast", "brain-switch")):
            return "tweak" if TWEAK.search(f"{heard} {r}") else "ack"
        return "answer"

    def momentum(self) -> int:
        now = time.time()
        self.exchanges = [t for t in self.exchanges if now - t < 150]
        return len(self.exchanges)

    def note_exchange(self):
        self.exchanges.append(time.time())

    BASE = {"choice": 22.0, "question": 14.0, "tweak": 4.0, "ack": 0.0}

    def followup_secs(self, heard: str, reply: str, route: str = "brain", options: bool = False) -> float:
        """How long to keep listening after this reply. 0 = fold away now."""
        if not self.enabled():
            return 8.0
        mode = self.current_mode()
        kind = self.classify(heard, reply, route, options)
        if mode == "quiet" and kind not in ("choice", "question"):
            return self._decide(kind, 0.0, "quiet mode")
        if mode == "engaged":
            return self._decide(kind, 30.0, "engaged")
        words = len((reply or "").split())
        secs = self.BASE.get(kind)
        if secs is None:                                    # an answer: time to read it, think, react
            secs = max(5.0, min(10.0, 4.0 + words / 10))
        streak = self.momentum()
        if streak >= 3 and kind != "ack":
            secs = max(secs, 10.0) + (3.0 if streak >= 5 else 0.0)
        # What the follow-ups of this kind have taught us: used often -> wider; ignored -> narrower.
        used, offered = self.stats.get(kind, [0.0, 0.0])
        if offered >= 4:
            rate = used / offered
            secs = secs * (0.6 + 0.9 * rate) if secs else (4.0 if rate > 0.5 else 0.0)
        why = f"{kind}, streak {streak}"
        ctx = self.context()
        if ctx["meeting"] and kind not in ("choice", "question"):
            secs, why = 0.0, why + ", in a meeting"
        elif ctx["video"] and kind not in ("choice", "question"):
            secs, why = min(secs, 4.0), why + ", something's playing"
        elif ctx["night"] and kind in ("answer", "tweak"):
            secs, why = min(secs, 5.0), why + ", late"
        return self._decide(kind, round(secs, 1), why)

    def _decide(self, kind, secs, why):
        self.last = {"kind": kind, "secs": secs, "at": time.time(), "used": None}
        self.m.log({"event": "attention", "kind": kind, "secs": secs, "why": why})
        return secs

    def followup_result(self, used: bool):
        """The window just ended (or was used): teach the policy."""
        k = self.last.get("kind")
        if not k or self.last.get("used") is not None or not self.last.get("secs"):
            return
        self.last["used"] = used
        u, o = self.stats.get(k, [0.0, 0.0])
        self.stats[k] = [u * 0.95 + (1.0 if used else 0.0), o * 0.95 + 1.0]     # slow decay: habits drift
        self._save()

    # ---- listening to the room instead of you ----
    def overheard(self, text: str, followup: bool) -> bool:
        """In the open follow-up window (no wake word): is this a call, a video, a conversation
        in the room rather than a request? Long, no question, no imperative, no name."""
        if not followup or not self.enabled():
            return False
        words = text.split()
        if len(words) < 24:
            return False
        if "?" in text or re.search(rf"\b{re.escape(self.m.name)}\b", text, re.I):
            return False
        return not re.match(r"^\W*(please |can you |could you |show |open |find |set |turn |play |tell |write |"
                            r"make |look |search |check |remind |add |send |what|how|why|when|where|who)", text, re.I)

    # ---- may I interrupt? ----
    def delivery(self, urgency: str = "normal") -> str:
        """urgency: low | normal | urgent  ->  "speak" | "show" | "hold".
        hold = keep it for when the context clears (the heartbeat digests what was held)."""
        mode, ctx = self.current_mode(), self.context(playing=True)
        if ctx["locked"] and not (urgency == "urgent" and self.m.ambient.curtain()):
            return "hold"
        if self.m.state != "idle":
            return "show" if urgency != "low" else "hold"
        if ctx["meeting"]:
            return "show" if urgency == "urgent" else "hold"
        if mode == "quiet":
            return "show" if urgency == "urgent" else "hold"
        if urgency == "low":
            return "show"
        if ctx["night"] or ctx["shift"] or ctx["video"] or (ctx["playing"] and urgency == "normal" and not self.recently_talked()):
            return "show" if urgency == "normal" else "speak"
        return "speak"

    def presence(self) -> dict:
        """How MARTIN would look to someone watching from afar (Telegram status): one of
        online | working | call | busy | away, with a short detail. Cheap and local."""
        m = self.m
        ctx = self.context()
        mode = self.current_mode()
        jobs = [j for j in m.jobs.jobs.values() if getattr(j, "kind", "job") == "job" and j.status in ("running", "queued")]
        locked_since = getattr(getattr(m, "ambient", None), "locked_since", None)
        away = ctx["locked"] or not self.present()
        where = "laptop locked" if ctx["locked"] else "away from the laptop"
        if ctx["meeting"]:
            return {"status": "call", "detail": "On a call, so only urgent things get through"}
        if mode == "quiet":
            until = datetime.fromtimestamp(self.until).strftime("%H:%M") if self.until else ""
            return {"status": "busy", "detail": "Quiet mode" + (f" until {until}" if until else "") + ", urgent only"}
        if ctx["shift"] and not jobs:
            b = _hours(str(self.m.cfg.get("shift", "")))[1]
            return {"status": "work", "detail": f"On shift until {b}. Only urgent things get through"}
        if jobs:
            n = len(jobs)
            return {"status": "working", "detail": f"Working on {n} task{'s' if n != 1 else ''}" + (f" ({where})" if away else "")}
        if away:
            since = f" since {datetime.fromtimestamp(locked_since).strftime('%H:%M')}" if ctx["locked"] and locked_since else ""
            return {"status": "away", "detail": f"Away: {where}{since}. Message me anyway, I'm on it"}
        if ctx["night"]:
            return {"status": "online", "detail": "Night mode: quiet hours"}
        return {"status": "online", "detail": "At the laptop"}

    def recently_talked(self, within: float = 600) -> bool:
        return bool(self.m.last_talk) and time.time() - self.m.last_talk < within

    def present(self) -> bool:
        """Is the user probably at the machine? Unlocked, and recently talking or switching windows."""
        if self.m.locked():
            return False
        since = getattr(self.m.focus, "since", 0.0) if self.m.focus else 0.0
        return max(self.m.last_talk or 0.0, since or 0.0) > time.time() - 30 * 60

    def describe(self) -> dict:
        return {"mode": self.current_mode(), "until": self.until, "last": self.last, "stats": self.stats,
                "streak": self.momentum(), "context": self.context()}


def media_playing() -> bool:
    """Any MPRIS player playing right now (Spotify, a browser tab...)."""
    if WINDOWS:
        from martin.host import desktop
        return bool((desktop.now_playing() or {}).get("playing"))
    try:
        names = subprocess.run(["qdbus6"], capture_output=True, text=True, timeout=2).stdout.split()
        for n in (x for x in names if x.startswith("org.mpris.MediaPlayer2.")):
            st = subprocess.run(["qdbus6", n, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player.PlaybackStatus"],
                                capture_output=True, text=True, timeout=1).stdout.strip()
            if st == "Playing":
                return True
    except (OSError, subprocess.SubprocessError):
        pass
    return False
