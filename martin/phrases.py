"""MARTIN's small talk: greetings, welcomes, acknowledgements. One place, many variants,
picked with context (time of day, weekday, how long you've been away, first time today)
and without repeating itself: the last few lines used per kind are remembered on disk.

Every template may use {name}; when MARTIN doesn't know it (or sometimes, just because
people don't say names every time) the name and its comma are dropped cleanly.
"""

import json
import os
import pwd
import random
import re
import time
from datetime import datetime
from pathlib import Path

STATE = Path.home() / "Martin" / "memory" / "phrases.json"
MEMORY = 10          # how many recent lines per kind to avoid

# ---- greetings by part of the day ------------------------------------------------------
SALUTE = {
    "late_night": [   # 00–04
        "Working late, {name}.", "Burning the midnight oil, {name}?", "Still up, {name}?",
        "The small hours again, {name}.", "Night owl mode, {name}.", "Late one tonight, {name}.",
        "Can't sleep, {name}?", "The world's asleep. We're not.", "Quiet hours, {name}. Good for thinking.",
        "Past midnight, {name}. I'm here.", "Up with the stars, {name}.", "Long night, {name}?",
        "Everyone else is asleep, {name}.", "Hello again, {name}. It's late.",
        "Still going strong, {name}?", "Midnight shift, {name}.",
    ],
    "early": [        # 05–07
        "Early start, {name}.", "Up with the sun, {name}.", "Good morning, {name}. You're up early.",
        "Morning, {name}. Coffee first?", "Rise and shine, {name}.", "Before the rush, {name}. Nice.",
        "An early one, {name}.", "Good morning, {name}. The day's all yours.",
        "First light, {name}.", "Morning, {name}. Quiet out there still.",
    ],
    "morning": [      # 08–11
        "Good morning, {name}.", "Morning, {name}.", "Good morning, {name}. Ready when you are.",
        "Morning, {name}. Let's make it a good one.", "Hello, {name}. Fresh start.",
        "Good morning, {name}. What's first?", "Morning, {name}. Systems are warm.",
        "Top of the morning, {name}.", "Good to see you, {name}.", "Morning. Let's get into it, {name}.",
        "Good morning, {name}. The desk is yours.", "Hello, {name}. Mornings suit you.",
    ],
    "midday": [       # 12–13
        "Good afternoon, {name}.", "Midday already, {name}.", "Hello, {name}. Lunch sorted?",
        "Afternoon, {name}.", "Halfway through the day, {name}.", "Good to have you back, {name}.",
        "Hi, {name}. Middle of the day, middle of things.", "Hello again, {name}.",
    ],
    "afternoon": [    # 14–17
        "Good afternoon, {name}.", "Afternoon, {name}.", "Hello, {name}. How's the day going?",
        "Afternoon, {name}. Second wind?", "Good afternoon, {name}. Ready when you are.",
        "Hi, {name}. Let's keep the momentum.", "Afternoon, {name}. Where were we?",
        "Hello, {name}. Home stretch.", "Good to see you, {name}.", "Back at it, {name}.",
    ],
    "evening": [      # 18–21
        "Good evening, {name}.", "Evening, {name}.", "Good evening, {name}. Long day?",
        "Evening, {name}. Winding down or winding up?", "Hello, {name}. Evening shift.",
        "Good evening, {name}. I'm all yours.", "Evening, {name}. The lights are on.",
        "Welcome in, {name}.", "Good evening, {name}. What are we building?",
        "Hi, {name}. Nice evening for it.", "Evening, {name}. Settle in.",
    ],
    "night": [        # 22–23
        "Good evening, {name}.", "Late evening, {name}.", "Evening, {name}. Getting late.",
        "Hello, {name}. One more thing before bed?", "Night session, {name}?",
        "Still at it, {name}.", "Evening, {name}. Keeping it short tonight?",
        "Good evening, {name}. The night's young.", "Hi, {name}. Nearly midnight.",
    ],
}
# Weekday flavour, mixed in now and then.
WEEKDAY = {
    0: ["Monday, {name}. Let's set the tone.", "New week, {name}.", "Monday again, {name}. Fresh slate."],
    2: ["Midweek, {name}.", "Wednesday already, {name}."],
    4: ["Friday, {name}. Nearly there.", "It's Friday, {name}.", "Friday, {name}. Finish strong."],
    5: ["Saturday, {name}. No rush today.", "Weekend mode, {name}.", "Saturday, {name}. Something fun?"],
    6: ["Sunday, {name}. Easy does it.", "Lazy Sunday, {name}?", "Sunday, {name}. Take it slow."],
}
FIRST_TODAY = {
    "early": ["First one up, {name}.", "You beat the alarm, {name}."],
    "morning": ["Good morning, {name}. First time today.", "There you are, {name}. Good morning."],
    "afternoon": ["There you are, {name}.", "Afternoon, {name}. Late start?"],
    "evening": ["There you are, {name}. Good evening.", "Evening, {name}. First time I've seen you today."],
}
AWAY_LONG = [         # more than a day away
    "Long time, {name}. Welcome back.", "It's been a while, {name}.", "There you are, {name}. I missed the company.",
    "Welcome back, {name}. {days} days, by my count.", "Good to have you back, {name}.",
]

# ---- after the greeting ------------------------------------------------------------------
STATUS = [            # spoken at the end of the boot hello
    "All systems are online.", "Everything's up and running.", "Ready when you are.", "All green.",
    "Systems are warm.", "I'm online.", "Everything's where you left it.", "At your service.",
    "Standing by.", "All set.", "The desk is ready.", "Good to go.",
]
OFFER = [             # after a greeting on wake
    "What can I do for you?", "What do you need?", "How can I help?", "What's on your mind?",
    "What are we doing?", "Where shall we start?", "What can I get you?", "I'm listening.",
    "Go ahead.", "What's first?", "Tell me.", "What's the plan?",
]
QUICK = [             # woken again within a couple of minutes
    "Yes?", "Go ahead.", "I'm listening.", "Mm-hm?", "Yes, {name}?", "Still here.", "Go on.",
    "Right here.", "What else?", "Listening.", "Yep?", "Sure, go ahead.",
]
RESUME = [
    "Welcome back. Shall we pick up where we left off, on {topic}?", "Still on {topic}, or something new?",
    "Back to {topic}, or something else?", "Carry on with {topic}?", "More on {topic}, or a new thing?",
    "Picking up {topic} again?", "Where were we. {topic}, or something new?",
]
WELCOME_BACK = {      # the Island card after unlocking
    "short": ["Welcome back.", "Back again.", "There you are.", "Hello again.", "Welcome back, {name}.",
              "Good to see you.", "That was quick."],
    "long": ["Welcome back, {name}.", "There you are, {name}.", "Good to have you back.", "Welcome back. Quite a break.",
             "Hello again, {name}.", "Back at last.", "Welcome back. I kept things tidy."],
}
ACK = ["Done.", "Of course.", "Right away.", "Consider it done.", "Sure.", "On it.", "All done.", "Got it.",
       "There you go.", "Done and done.", "Taken care of.", "Certainly."]
HOLD = ["One moment.", "Let me check.", "On it.", "Just a second.", "Give me a moment.", "Looking now.",
        "Bear with me.", "Checking.", "Let me see.", "Working on it.", "Half a second.", "Let me look."]


# ---- picking -------------------------------------------------------------------------------
def _load():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def _save(d):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d))
    except OSError:
        pass


def default_name() -> str:
    """The account's first name (GECOS), else the login name."""
    try:
        p = pwd.getpwuid(os.getuid())
        first = (p.pw_gecos or "").split(",")[0].split(" ")[0].strip()
        return first or p.pw_name
    except (KeyError, OSError):
        return os.environ.get("USER", "")


def fill(template: str, name: str = "", use_name: bool = True, **kw) -> str:
    s = template
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    if name and use_name:
        return s.replace("{name}", name)
    # drop the name gracefully: ", {name}" / " {name}" / "{name}, "
    s = re.sub(r",\s*\{name\}", "", s)
    s = re.sub(r"\{name\},?\s*", "", s)
    s = re.sub(r"\s+([?.!])", r"\1", s).strip()
    return s[:1].upper() + s[1:]


def pick(kind: str, options, name: str = "", name_rate: float = 0.7, **kw) -> str:
    """A fresh line for `kind`: avoids the last few used, names you most of the time."""
    d = _load()
    recent = d.get(kind, [])
    fresh = [o for o in options if o not in recent] or list(options)
    choice = random.choice(fresh)
    d[kind] = (recent + [choice])[-min(MEMORY, max(1, len(options) - 1)):]
    _save(d)
    return fill(choice, name, use_name=random.random() < name_rate, **kw)


def part_of_day(h=None) -> str:
    h = datetime.now().hour if h is None else h
    return ("late_night" if h < 5 else "early" if h < 8 else "morning" if h < 12 else "midday" if h < 14
            else "afternoon" if h < 18 else "evening" if h < 22 else "night")


def salutation(name: str = "", first_today: bool = False, away: float = 0) -> str:
    """The opening line: 'Working late, guda.' and hundreds of relatives."""
    part = part_of_day()
    now = datetime.now()
    if away > 36 * 3600:
        return pick("salute-away", AWAY_LONG, name, days=int(away // 86400))
    pool = list(SALUTE[part])
    fam = FIRST_TODAY.get(part if part != "midday" else "afternoon")
    if first_today and fam and random.random() < 0.5:
        pool = fam
    elif now.weekday() in WEEKDAY and part not in ("late_night",) and random.random() < 0.25:
        pool = WEEKDAY[now.weekday()]
    return pick("salute-" + part, pool, name)


def status() -> str:
    return pick("status", STATUS)


def offer() -> str:
    return pick("offer", OFFER)


def quick(name="") -> str:
    return pick("quick", QUICK, name, name_rate=0.25)


def resume(topic: str) -> str:
    return pick("resume", RESUME, topic=topic)


def welcome_back(name="", away=0.0) -> str:
    return pick("welcome-" + ("long" if away >= 2 * 3600 else "short"),
                WELCOME_BACK["long" if away >= 2 * 3600 else "short"], name, name_rate=0.5)


def ack() -> str:
    return pick("ack", ACK)


def hold() -> str:
    return pick("hold", HOLD)


if __name__ == "__main__":      # a quick taste: python -m martin.phrases
    n = default_name()
    for _ in range(8):
        print(salutation(n), status())
    print(quick(n), "|", offer(), "|", resume("the deck"), "|", welcome_back(n, 3 * 3600), "|", ack(), "|", hold())
