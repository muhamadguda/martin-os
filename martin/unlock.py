"""Voice unlock: say a passphrase (or answer one of your questions) to unlock the screen.
Your password always works too; this is the convenience path.

Security model, in plain words:
  * MARTIN checks WHAT is said, not WHO says it. Anyone who knows the phrase, or plays a
    recording of it, can unlock. Pick something you'd never say out loud otherwise.
  * Secrets are stored only as salted scrypt hashes (~/.config/martin/unlock.json, 0600).
  * Off until you run `martin unlock setup` yourself.
  * Three wrong answers switch voice unlock off until you next unlock with your password.
  * Only for recent locks: after `max_lock_hours` (default 12) the password is required.
  * While the screen is locked MARTIN does nothing else: every request is an unlock attempt.
"""

import hashlib
import json
import os
import re
import secrets
import subprocess
import time
import unicodedata
from pathlib import Path

from martin.host import WINDOWS

STORE = Path.home() / ".config" / "martin" / "unlock.json"
N, R, P = 2 ** 14, 8, 1          # scrypt cost (fast enough on this CPU, ~50 ms)

UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine".split())}
TEENS = {w: 10 + i for i, w in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 20 + 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}


def _numbers(words):
    """Number words to digits, the way speech recognisers disagree about them:
    'seventy three' = 73, 'one two three' = 123, 'nineteen eighty four' = 1984."""
    out, cur, digits = [], None, ""

    def flush():
        nonlocal cur, digits
        if cur is not None:
            digits += str(cur)
            cur = None

    def end_number():
        nonlocal digits
        flush()
        if digits:
            out.append(digits)
            digits = ""

    for w in words:
        if w.isdigit():
            flush(); digits += w
        elif w in UNITS:
            v = UNITS[w]
            if cur is not None and cur % 100 >= 20 and cur % 10 == 0 and v > 0:
                cur += v
            elif cur is not None and cur >= 100 and cur % 100 == 0:
                cur += v
            else:
                flush(); cur = v
        elif w in TEENS or w in TENS:
            v = TEENS.get(w) or TENS[w]
            if cur is not None and cur >= 100 and cur % 100 == 0:
                cur += v
            else:
                flush(); cur = v
        elif w == "and" and cur is not None and cur >= 100:
            continue                                  # "two hundred and five"
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w == "thousand":
            cur = (cur or 1) * 1000
        else:
            end_number(); out.append(w)
    end_number()
    return out


FILLER = {"martin", "unlock", "please", "the", "passphrase", "password", "is", "it's", "its", "um", "uh",
          "okay", "ok", "hey", "answer", "my"}


def normalize(text: str) -> str:
    """What was said, reduced to what matters: lowercase words, digits for number words,
    no punctuation, no filler ('martin, unlock, the passphrase is ...')."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    words = _numbers(t.split())
    while words and words[0] in FILLER:
        words.pop(0)
    while words and words[-1] in {"please", "thanks", "thank", "you", "martin"}:
        words.pop()
    return " ".join(words)


def _hash(secret: str, salt: bytes) -> str:
    return hashlib.scrypt(normalize(secret).encode(), salt=salt, n=N, r=R, p=P, dklen=32).hex()


def load() -> dict:
    try:
        return json.loads(STORE.read_text())
    except (OSError, ValueError):
        return {}


def save(d: dict):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    os.chmod(tmp, 0o600)
    tmp.replace(STORE)


def configured() -> bool:
    if WINDOWS:                 # nothing but Windows itself may open its lock
        return False
    d = load()
    return bool(d.get("enabled") and (d.get("phrases") or d.get("questions")))


def entry(secret: str) -> dict:
    salt = secrets.token_bytes(16)
    return {"salt": salt.hex(), "hash": _hash(secret, salt)}


def matches(said: str, e: dict) -> bool:
    try:
        return secrets.compare_digest(_hash(said, bytes.fromhex(e["salt"])), e["hash"])
    except (KeyError, ValueError):
        return False


def unlock_session() -> bool:
    """Ask logind to unlock this session; KDE's screen locker listens for it."""
    sid = os.environ.get("XDG_SESSION_ID", "")
    if not sid:
        try:
            out = subprocess.run(["loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value"],
                                 capture_output=True, text=True, timeout=3).stdout.strip()
            sid = out
        except (OSError, subprocess.SubprocessError):
            sid = ""
    cmd = ["loginctl", "unlock-session"] + ([sid] if sid else [])
    try:
        return subprocess.run(cmd, capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class Gate:
    """The daemon's side: challenges, attempts, lockout."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.failures = 0
        self.question = None          # the question asked this attempt (dict), or None

    def available(self, locked_since) -> bool:
        if not configured() or self.failures >= 3 or locked_since is None:
            return False
        max_h = float(self.cfg.get("unlock_max_lock_hours", 12))
        return time.time() - locked_since <= max_h * 3600

    def challenge(self) -> str:
        """What MARTIN says when woken on the lock screen."""
        import random
        d = load()
        qs = d.get("questions") or []
        use_q = qs and (not d.get("phrases") or random.random() < 0.5)
        if use_q:
            self.question = random.choice(qs)
            return self.question["q"]
        self.question = None
        return random.choice(["Passphrase?", "Go ahead, passphrase.", "Yes? The passphrase, please.",
                              "Locked. Passphrase?", "I'm listening. Passphrase?"])

    def attempt(self, said: str) -> bool:
        d = load()
        pool = [self.question] if self.question else (d.get("phrases") or [])
        # a phrase also works when a question was asked (you may just say it)
        if self.question:
            pool = pool + (d.get("phrases") or [])
        ok = any(matches(said, e) for e in pool if e)
        if ok:
            self.failures = 0
        else:
            self.failures += 1
        self.question = None
        return ok

    def reset(self):
        self.failures = 0
        self.question = None
