"""Local router: does this request need the full brain? Answered in ~10 ms, no tokens.

The quick lane (fast.py) gets the first go at most requests and hands over with ESCALATE
when it can't answer. For requests that obviously need tools (the desktop, files, the web,
memory) that round trip is wasted: a Sonnet call, and a second or so before the real work
starts. This classifier predicts it up front, so the daemon can skip straight to the brain.

  model     logistic regression over recall's sentence embeddings (recall.Encoder, local ONNX)
  labels    "brain" (needed tools) / "quick" (answerable from knowledge and the conversation)
  data      SEED below (English + Arabic), plus MARTIN's own logs: a brain turn that ran a tool
            is "brain", one that didn't is "quick"; quick-lane answers are "quick"; quick-lane
            escalations (logged since 2026-09-30) and "that was wrong" after a quick answer
            (feedback.py) are "brain", weighted up
  safety    it only ever skips the quick lane when it's confident (threshold picked by
            cross-validation for >= 90% precision); when unsure, or on any error, nothing
            changes. A wrong skip costs speed, never correctness.

Weights live in ~/.local/share/martin/router.npz and are retrained daily (seconds of CPU).
CLI: martin router train | test "text" | stats
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np

HOME = Path.home()
LOGS = HOME / "Martin" / "logs"
FEEDBACK = LOGS / "feedback.jsonl"
STORE = HOME / ".local/share/martin/router.npz"
MIN_PRECISION = 0.9

QUICK = """\
hi | hello there | good morning | good night | thanks | thank you, that's all | okay | cool | nice
how are you doing today | are you there? | you can sleep now, thank you | never mind | possibly
tell me a joke | tell me something interesting | what's a fun fact about octopuses
what is the capital of Australia | who wrote Pride and Prejudice | when did World War II end
what does photosynthesis mean | define entropy in simple words | explain recursion like I'm five
what's the difference between a virus and bacteria | how does a refrigerator work
what's 17 times 23 | convert 5 miles to kilometers | what's 15 percent of 240
how many days are in a leap year | what's the square root of 144
is that a good temperature for a walk? | should I have tea or coffee now?
give me a synonym for happy | how do you spell necessary | what rhymes with orange
what's a good name for a cat | give me a motivational quote | say something nice
how do I say thank you in French | what does carpe diem mean
what's the best way to learn a language | any tips for sleeping better
why is the sky blue | how far is the moon | how hot is the sun
what do you think about that? | that makes sense | really? why? | tell me more about that
who are you | what's your name | what can you do | are you an AI?
what's your favourite movie | do you like music | sing me something
summarize what we just talked about in one sentence | can you say that again more simply
مرحبا | صباح الخير | شكرا | كيف حالك | تصبح على خير | ما معنى كلمة سعادة
ما هي عاصمة فرنسا | احكي لي نكتة | كم يساوي ١٢ ضرب ٨ | من هو نجيب محفوظ
who painted the Mona Lisa | who was the first person on the moon | what's the biggest ocean
uh what's the difference between espresso and Turkish coffee | um how do airplanes stay up
what time is it | what day is it today | how much battery do I have left | is the laptop charging
which app am I in right now | what were we talking about earlier | what did I just ask you
what did I ask you to do a moment ago | who am I | what's my name | are you Claude or ChatGPT
can you speak Arabic | do you understand Egyptian Arabic | how do I change your voice
what tools do you have | what can you do for me | how would you connect Spotify to yourself
explain how to set up a Python project with uv | give me a 7-day beginner running plan
write me a short poem about the sea | give me three ideas for dinner tonight
what are the best three flavours of ice cream | is it better to rent or buy a house
that's awesome, thank you so much | yeah, that's exactly what I meant | okay, that sounds good
are you stuck or what? | why are you so slow today | you can shut down now
"""

BRAIN = """\
open the terminal | open Firefox | close this window | launch Spotify | open my downloads folder
play something I'd like | pause the music | skip this song | raise the volume to 90% | mute
turn off wifi | turn on bluetooth | set the brightness to 50% | switch to dark mode
take a screenshot | lock the screen | what window am I in | move this window to the right
install htop | update the system | download Medal of Honor | uninstall that app
find the lease PDF from last month | delete the old screenshots | rename this file | how big is my home folder
what's the weather in Cairo today | what's the latest news | what's the price of bitcoin now
search for cheap flights to Dubai | get me the prices of coffee machines in Egypt
research the best espresso machines and tell me when you're done | compare these two laptops for me
what's my day like today | do I have any meetings | any new emails | read my latest email
remind me at 5 to call mom | remember that my wife's birthday is in May | what did I ask you yesterday
check your notes about the Mona Lisa | what did we talk about this morning | where is the information I asked for
why is my laptop so slow | check the battery health | how much disk space is left | is my VPN on
fix the error in my code | run the tests | commit my changes | write a script that renames photos
make a presentation about solar energy | write a report on this and save it | draft an email to my boss
show me the last artifact | add the second one to my cart | book a table for two tonight
open a terminal with claude in it | open the Claude session in a new terminal | launch Omarchy agents
which app am I in right now | read what's on my screen | translate this page
افتح المتصفح | شغل موسيقى | ارفع الصوت | ما هو الطقس اليوم في القاهرة | ذكرني بالاجتماع الساعة الخامسة
ابحث عن أسعار الهواتف | احذف الملفات القديمة | افتح مجلد التنزيلات
install Spotify on my machine | delete the file in my home folder called test | uh open cloud in a new terminal please
switch the voice to Ryan | um let's try another voice | change your voice to Kristin | make your language US English
can you show me the Wikipedia page of the president of Egypt | get me the official price OpenAI listed
look for a free download source for Medal of Honor | why is it taking you so long to download it
um can you add number two to my cart | play it in the Spotify app instead of the browser
the orb on the desktop disappeared, fix it | this window opened on the wrong side, move it
check your notes: what did I ask you about the Mona Lisa | save my name in your memory
how many times did I listen to this song | what's playing right now | next track
what's the weather like today | will it rain tomorrow in Alexandria | what's the dollar rate today
set a timer for ten minutes | wake me up at 7 | turn the volume down a bit
"""

SEED = [(t.strip(), "quick") for t in QUICK.replace("\n", "|").split("|") if t.strip()] + \
       [(t.strip(), "brain") for t in BRAIN.replace("\n", "|").split("|") if t.strip()]


# ---- examples from MARTIN's own history ----------------------------------------------------
def _read_jsonl(path: Path):
    try:
        with open(path) as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def _stamp(ts: str) -> float:
    return datetime.fromisoformat(ts).timestamp()


def history() -> list[tuple[str, str, float]]:
    """(text, label, weight) from signals that are actually reliable: what the quick lane did
    (logged as "quick": "answered" / "escalated" since 2026-09-30, and every "quick" route
    before that) and the user's "that was wrong" after a quick answer (feedback.py).
    Requests the router itself sent straight to the brain ("routed") teach nothing."""
    wrong = {e.get("heard") for e in _read_jsonl(FEEDBACK) if e.get("kind") == "negative" and e.get("route") == "quick"}
    out = []
    for f in sorted(LOGS.glob("*.jsonl")):
        for e in _read_jsonl(f):
            heard = (e.get("heard") or "").strip()
            if not heard or e.get("timed_out") or len(heard.split()) <= 3:
                continue                       # "No.", "Please go.": only the conversation knows
            if e.get("quick") == "escalated":
                out.append((heard, "brain", 2.0))
            elif e.get("route") == "quick":
                out.append((heard, "brain", 2.0) if heard in wrong else (heard, "quick", 1.0))
    return out


# ---- the model ---------------------------------------------------------------------------
def _encoder():
    from martin import recall
    r = recall.default()
    return r.encoder, r.model


def _words(texts, dims=4096):
    """Hashed word and word-pair counts: the verb ("close", "send", "check") carries most of
    the signal in short commands, which sentence embeddings blur."""
    import re, zlib
    out = np.zeros((len(texts), dims), dtype=np.float32)
    for i, t in enumerate(texts):
        toks = re.findall(r"\w+", t.lower())
        toks = [x for x in toks if x not in ("uh", "um", "hmm", "mm", "please", "hey", "martin", "kristin")]
        grams = toks + [a + " " + b for a, b in zip(toks, toks[1:])] + (["^" + toks[0]] if toks else [])
        for g in grams:
            out[i, zlib.crc32(g.encode()) % dims] += 1.0
        n = np.linalg.norm(out[i])
        if n:
            out[i] /= n
    return out


def _features(enc, texts):
    return np.hstack([enc.encode(texts), _words(texts)])


def _fit(X, y, w, l2=1e-3, steps=800, lr=3.0):
    """Weighted, class-balanced logistic regression by gradient descent (no sklearn here)."""
    pos = w * np.where(y == 1, 0.5 / max(1e-9, (w * (y == 1)).sum()), 0.5 / max(1e-9, (w * (y == 0)).sum()))
    W, b = np.zeros(X.shape[1]), 0.0
    for _ in range(steps):
        p = 1 / (1 + np.exp(-(X @ W + b)))
        g = pos * (p - y)
        W -= lr * (X.T @ g + l2 * W)
        b -= lr * g.sum()
    return W, b


def _prob(X, W, b):
    return 1 / (1 + np.exp(-(X @ W + b)))


def train() -> dict:
    t0 = time.monotonic()
    enc, model = _encoder()
    data = [(t, l, 1.0) for t, l in SEED] + history()
    X = _features(enc, [t for t, _, _ in data])
    y = np.array([1.0 if l == "brain" else 0.0 for _, l, _ in data])
    w = np.array([wt for _, _, wt in data])

    # 5-fold cross-validation (shuffled, fixed seed): how right is "skip the quick lane"?
    order = np.random.default_rng(7).permutation(len(y))
    folds = np.empty(len(y), int)
    folds[order] = np.arange(len(y)) % 5
    probs = np.zeros(len(y))
    for k in range(5):
        tr, te = folds != k, folds == k
        W, b = _fit(X[tr], y[tr], w[tr])
        probs[te] = _prob(X[te], W, b)
    # the lowest threshold whose "straight to the brain" calls are >= 90% right
    threshold, precision, coverage = None, None, 0.0
    for t in np.arange(0.5, 0.96, 0.05):
        pick = probs >= t
        if pick.sum() >= 10 and float(y[pick].mean()) >= MIN_PRECISION:
            threshold, precision = float(round(t, 2)), round(float(y[pick].mean()), 3)
            coverage = float(pick[y == 1].mean())
            break
    W, b = _fit(X, y, w)
    stats = {"model": model, "trained": time.time(), "seed": len(SEED), "history": len(data) - len(SEED),
             "threshold": threshold, "cv_precision": precision, "cv_coverage": round(coverage, 3),
             "cv_accuracy": round(float(((probs >= 0.5) == (y == 1)).mean()), 3),
             "secs": round(time.monotonic() - t0, 2)}
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_name("router.tmp.npz")
    np.savez(tmp, W=W, b=b, stats=json.dumps(stats))
    tmp.replace(STORE)
    _cache.clear()
    return stats


_cache: dict = {}
_lock = threading.Lock()


def _load():
    with _lock:
        if not _cache:
            d = np.load(STORE)
            _cache.update(W=d["W"], b=float(d["b"]), stats=json.loads(str(d["stats"])))
        return _cache


def stats() -> dict | None:
    try:
        return _load()["stats"]
    except (OSError, KeyError, ValueError):
        return None


def needs_brain(text: str) -> tuple[bool, float]:
    """(skip the quick lane?, P(brain)). (False, 0.0) when there's no trained model."""
    try:
        m = _load()
        enc, model = _encoder()
        if m["stats"].get("model") != model:
            return False, 0.0                  # the embedding model changed: retrain first
        t = text.strip()[:500]
        x = np.hstack([enc.query(t), _words([t])[0]])[None, :]
        p = float(_prob(x, m["W"], m["b"])[0])
        threshold = m["stats"].get("threshold")
        return (threshold is not None and p >= threshold), p
    except Exception:
        return False, 0.0


def stale(hours=24) -> bool:
    s = stats()
    if not s:
        return True
    try:
        if s.get("model") != _encoder()[1]:
            return True                        # recall switched embedding models
    except Exception:
        pass
    return time.time() - s.get("trained", 0) > hours * 3600


def cli(argv) -> int:
    act = argv[0] if argv else "stats"
    if act == "train":
        print(json.dumps(train(), indent=2))
    elif act == "test" and len(argv) > 1:
        t0 = time.monotonic()
        skip, p = needs_brain(" ".join(argv[1:]))
        print(f"P(brain) = {p:.2f} -> {'straight to the brain' if skip else 'quick lane first'}"
              f"  ({(time.monotonic() - t0) * 1000:.0f} ms)")
    elif act == "stats":
        print(json.dumps(stats() or {"error": "not trained yet: martin router train"}, indent=2))
    else:
        print(__doc__.strip().splitlines()[-1]); return 2
    return 0
