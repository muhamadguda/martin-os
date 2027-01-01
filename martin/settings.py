"""Everything about MARTIN that can be set, in pages of mission control ("Settings"), and what the orb's menu lists.

One line per setting in SECTIONS. A setting is a switch, a choice from a list, or words written on the page ("quiet hours 23:00-07:00").
Only the user reaches this: there is no command for it, so the brain can't change how it is run. What a setting needs to take effect
beyond being written down stands in _apply.
"""
from __future__ import annotations

import re
import threading

HOURS = r"\d{1,2}:\d\d-\d{1,2}:\d\d"
TIME = r"\d{1,2}:\d\d"
DAYS = r"(mon|tue|wed|thu|fri|sat|sun)(,(mon|tue|wed|thu|fri|sat|sun))*"
NAME = r"[^\"\\\n]{1,40}"
RESTART = {"fast_lane", "fast_model", "screen_context", "connectors", "recall"}      # read when he starts


def _voices(m):
    from martin import voices
    return [(v, f"{name}, {what.split(' · ')[0]}") for v, (name, what) in voices.CATALOGUE.items() if voices.is_downloaded(v)]


def _brains(m):
    return [(k, b.label) for k, b in m.brains.items()]


def _models(m):
    return [(x["id"], x["name"]) for x in m.brain_options()["models"]]


def _efforts(m):
    return [(x, x.capitalize()) for x in m.brain_options()["efforts"]]


FAST = [("haiku", "Haiku"), ("sonnet", "Sonnet")]
NIGHTS = [("22:00-06:00", ""), ("23:00-07:00", ""), ("00:00-08:00", ""), ("02:30-13:30", "")]


class S:
    """key, heading, title, text. `pick`: the choices, or a function that lists them. `write`: the pattern of what may be written."""
    def __init__(self, key, group, title, text, default=True, pick=None, write="", off=False, when=None):
        self.key, self.group, self.title, self.text, self.default = key, group, title, text, default
        self.pick, self.write, self.off, self.when = pick, write, off, when

    def options(self, m, now):
        all_ = [(str(v), label or str(v)) for v, label in (self.pick(m) if callable(self.pick) else self.pick or [])]
        if self.off:
            all_.insert(0, ("", "Off"))
        return all_ if any(v == str(now) for v, _ in all_) else [(str(now), str(now)), *all_]


_natural = lambda m: str(m.cfg.get("voice", "")).startswith("pocket-")
SECTIONS = {
    "voice": ("Voice", "sound", [
        S("voice", "How he sounds", "Voice", "The voices on this PC", "", _voices),
        S("voice_lively", "How he sounds", "Liveliness", "How much his tone moves", 0.3, [(0.3, "Calm"), (0.5, "Lively"), (0.7, "Very lively")], when=_natural),
        S("speech_rate", "How he sounds", "Speed", "How fast he speaks", 1.0, [(0.85, "Slow"), (1.0, "Normal"), (1.15, "Fast"), (1.3, "Very fast")], when=lambda m: not _natural(m)),
        S("greet", "In a conversation", "Greets you", "When you wake him without a question"),
        S("conversation", "In a conversation", "Keeps listening", "After an answer you can go on without his name"),
        S("interrupt", "In a conversation", "Lets you cut in", "Talk over him and he stops"),
        S("tone", "In a conversation", "Hears your mood", "Shorter when you are in a hurry, softer when you are tired"),
        S("pause_music", "Sounds", "Pauses your music", "While he listens or speaks"),
        S("chime", "Sounds", "Sound when he listens", "A short tone"),
    ]),
    "ears": ("Listening", "mic", [
        S("wake_word", "What wakes him", "His name", "\u201cHey Martin\u201d; the sound stays on this PC"),
        S("clap_wake", "What wakes him", "Three claps", "Other steady noises can wake him too", False),
        S("early_endpoint", "Your turn", "Follows your sentence", "Answers when it is finished, waits when it is not"),
        S("segment_asr", "Your turn", "Writes along while you speak", "Long requests are understood sooner"),
    ]),
    "mind": ("Thinking", "bolt", [
        S("brain", "Brain", "Brain", "Who does the thinking", "claude", _brains),
        S("model", "Brain", "Model", "A larger one is better and uses more of your limit", "sonnet", _models),
        S("effort", "Brain", "Effort", "How long he thinks before he answers", "low", _efforts),
        S("fast_lane", "Quick answers", "Quick lane", "Small talk and short questions get a fast answer"),
        S("fast_model", "Quick answers", "Model of the quick lane", "", "sonnet", FAST),
        S("command_match", "Quick answers", "Answers simple things himself", "Battery, volume, time: without a model"),
        S("decision", "Quick answers", "Small local helper", "Decides only when it is sure"),
        S("connectors", "What he can reach", "Your Claude connectors in a conversation", "Mail, calendar, files; he starts slower with them", False),
        S("jobs_connectors", "What he can reach", "Your Claude connectors in background jobs", ""),
        S("context_auto", "Long conversations", "Shortens long conversations", "Saves your limit"),
        S("session_idle_minutes", "Long conversations", "Starts afresh after", "Minutes without a word", 30, [(10, "10 minutes"), (30, "30 minutes"), (60, "1 hour"), (120, "2 hours")]),
    ]),
    "screen": ("On the screen", "screen", [
        S("presence", "How he shows himself", "Room he takes", "", "adaptive", [("adaptive", "As needed"), ("island", "Always small"), ("stage", "Whole screen")]),
        S("immersive", "How he shows himself", "May take the whole screen", ""),
        S("notify", "Messages", "Windows notifications", "For answers and finished jobs"),
        S("ambient", "Messages", "Small notes by themselves", "Morning, battery, welcome back"),
        S("away_minutes", "Messages", "You count as away after", "", 20, [(10, "10 minutes"), (20, "20 minutes"), (45, "45 minutes"), (90, "1\u00bd hours")]),
        S("clip_watch", "What he notices", "What you copy", "Offers what he can do with it; it stays on this PC until you choose"),
        S("screen_context", "What he notices", "The window you are in", "Its name goes along with a request"),
    ]),
    "day": ("Your day", "clock", [
        S("quiet_hours", "Hours", "Quiet hours", "He doesn't speak up by himself", "23:00-07:00", NIGHTS, HOURS),
        S("wake", "Hours", "You get up at", "", "", [("06:00", ""), ("07:00", ""), ("08:00", ""), ("14:00", "")], TIME, off=True),
        S("shift", "Hours", "Work", "", "", [("09:00-17:00", ""), ("16:00-01:00", "")], HOURS, off=True),
        S("shift_days", "Hours", "Work days", "", "mon,tue,wed,thu,fri", [("mon,tue,wed,thu,fri", "Monday to Friday"), ("sun,mon,tue,wed,thu", "Sunday to Thursday"), ("sat,sun,mon,tue,wed,thu", "Saturday to Thursday")], DAYS),
        S("social_hours", "Hours", "Time off", "Keeps small things for later", "", [("18:00-22:00", ""), ("01:00-02:00", "")], HOURS, off=True),
        S("heartbeat", "By himself", "Looks after things", "Watches, reminders and jobs on a schedule"),
        S("heartbeat_think", "By himself", "Checks in on his own", "Looks whether something needs you; uses a little of your limit"),
        S("heartbeat_think_minutes", "By himself", "Checks in every", "", 120, [(60, "Hour"), (120, "2 hours"), (240, "4 hours"), (480, "8 hours")]),
        S("day_fetch", "By himself", "Prepares your day", "Reads calendar and mail, changes nothing"),
        S("dream", "By himself", "Sorts his memory at night", ""),
        S("dream_at", "By himself", "Sorts it at", "", "03:30", [("01:00", ""), ("03:30", ""), ("05:00", ""), ("12:00", "")], TIME),
    ]),
    "you": ("You and him", "person", [
        S("user_name", "Names", "Your name", "What he calls you", "", None, NAME),
        S("recall", "Memory", "Searches his memory and your files", "The index stays on this PC"),
    ]),
    "far": ("Phone and chat", "phone", [
        S("chat_push", "Telegram", "May write to you", "When something is worth it"),
        S("chat_push_always", "Telegram", "Also while you are at the PC", ""),
        S("chat_when_locked", "Telegram", "Answers while the PC is locked", ""),
    ]),
}
GLYPHS = {"In a conversation": "chat", "Sounds": "play", "Your turn": "text", "Brain": "bolt", "Quick answers": "gauge", "What he can reach": "link", "Long conversations": "list",
          "How he shows himself": "window", "Messages": "chat", "What he notices": "eye", "By himself": "refresh", "Memory": "memory", "Telegram": "chat"}
EXAMPLES = {"day": "Other hours, like: quiet hours 23:30-06:30", "you": "Like: your name Sam, or: say Siobhan as Shivawn"}


def _apply(m, s: S, v) -> str:
    """Set it, now and for good. Returns what to say when there is more to know."""
    from martin.daemon import save_setting
    if s.key in ("model", "effort"):
        ok, said = m.set_brain_option(s.key, v)
        if not ok:
            raise ValueError(said)
        return ""
    if s.key == "brain":
        return m.switch_brain(v, announce=False) or ""
    if s.key == "voice":
        threading.Thread(target=m.change_voice, args=(v, False), daemon=True).start()
        return "He says something in it in a moment."
    m.cfg[s.key] = v
    save_setting(s.key, v)
    if s.key == "voice_lively":
        threading.Thread(target=m.change_voice, args=(m.cfg["voice"], False), daemon=True).start()
        return "He says something in it in a moment."
    if s.key in ("wake_word", "clap_wake"):
        m.ears.ensure()
    m.push()
    return "This starts when MARTIN starts the next time." if s.key in RESTART else ""


class Section:
    """One page, as abilities.py wants it."""
    def __init__(self, id_):
        self.id = id_
        self.title, self.glyph, self.all = SECTIONS[id_]

    def _shown(self, m):
        return [s for s in self.all if not s.when or s.when(m)]

    def page(self, m):
        rows = []
        for s in self._shown(m):
            now = m.cfg.get(s.key, s.default)
            now = s.default if now is None else now
            row = {"id": s.key, "group": s.group, "glyph": GLYPHS.get(s.group, self.glyph), "title": s.title, "text": s.text}
            if s.pick:
                if s.key in ("model", "effort"):
                    now = m.brain_options()[s.key]
                row |= {"value": str(now), "options": [{"id": v, "label": label} for v, label in s.options(m, now)]}
            elif s.write:
                row["text"] = str(now) or s.text
            else:
                row["on"] = bool(now)
            rows.append(row)
        if self.id == "you":
            rows[1:1] = [{"id": "say:" + k, "group": "Names", "glyph": "sound", "title": k, "text": f"He says \u201c{v}\u201d", "actions": [{"id": "drop", "label": "Remove"}]}
                         for k, v in (m.cfg.get("say_as") or {}).items()]
        if self.id == "far":
            rows = self._phone() + rows
        return {"title": self.title, "glyph": self.glyph, "text": ", ".join(dict.fromkeys(s.group for s in self._shown(m))), "rows": rows, "ask": EXAMPLES.get(self.id, "")}

    def _phone(self):
        from martin import phone
        on, out = phone.running(), phone.far()
        rows = [{"id": "phone", "group": "Phone", "glyph": "phone", "title": "Phone access", "text": "For phones you have paired, in your own network", "on": on}]
        far = {"id": "outside", "group": "Phone", "glyph": "globe", "title": "From anywhere", "text": "Paired phones reach this PC over the internet" if out else
               "Gives this PC an address on the internet; only paired phones get an answer"}
        return rows + [far | {"actions": [{"id": "off", "label": "Switch off"} if out else {"id": "on", "label": "Switch on", "sure": True}]}]

    def press(self, m, row, action):
        if self.id == "far" and row in ("phone", "outside"):
            from martin import phone
            return phone.switch(not phone.running()) if row == "phone" else phone.outside(action == "on")
        if self.id == "you" and row.startswith("say:"):
            return self._say_as(m, {k: v for k, v in (m.cfg.get("say_as") or {}).items() if k != row[4:]})
        s = next((s for s in self._shown(m) if s.key == row), None)
        if not s or s.write and not s.pick:
            raise ValueError("Write it below.")
        now = m.cfg.get(s.key, s.default)
        if not s.pick:
            return _apply(m, s, not now)
        if action not in [v for v, _ in s.options(m, now)]:
            raise ValueError("This choice is gone.")
        return _apply(m, s, type(s.default)(float(action)) if isinstance(s.default, (int, float)) else action)

    def say(self, m, text):
        if self.id == "you" and (hit := re.fullmatch(r"say (.{1,40}?) as (.{1,60})", text, re.I)):
            return self._say_as(m, {**(m.cfg.get("say_as") or {}), hit[1]: hit[2]})
        for s in sorted((s for s in self._shown(m) if s.write), key=lambda s: -len(s.title)):
            if text.lower().startswith(s.title.lower()):
                v = text[len(s.title):].strip(" :=")
                if s.write != NAME:
                    v = re.sub(r"\s*(-|\u2013|to|,)\s*", lambda k: "," if k[1] == "," else "-", v.lower())
                    v = re.sub(r"\b(\d:)", r"0\1", v)                 # hours are compared as text
                if s.off and v in ("off", "none"):
                    v = ""
                elif not re.fullmatch(s.write, v) or any(int(h) > 23 or int(x) > 59 for h, x in re.findall(r"(\d+):(\d\d)", v)):
                    raise ValueError(f"I can't read that for \u201c{s.title}\u201d. {EXAMPLES[self.id]}")
                return _apply(m, s, v)
        raise ValueError(EXAMPLES.get(self.id, "There is nothing to write here."))

    def _say_as(self, m, names):
        from martin.daemon import save_setting
        m.cfg["say_as"] = names
        save_setting("say_as", names)
        m.push()
        return ""


def __getattr__(name):
    if name in SECTIONS:
        return globals().setdefault(name, Section(name))
    raise AttributeError(name)
