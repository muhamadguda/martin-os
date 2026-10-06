"""Natural phrasing -> a free local command, before any model is involved.

"how's the battery?", "what's eating the CPU", "am I online", "كم نسبة البطارية" all have an answer MARTIN can read
straight off the machine (telegram_commands.py). This matches the request against example phrasings of each
no-argument, read-only command with the same multilingual MiniLM encoder the router and recall use (local ONNX,
~15 ms), and runs the command instead of calling a model.

Why not Laya: it was benchmarked on MARTIN's own requests and scored chance level on routing, so it only handles
a few media phrases (decision.py). Sentence embeddings with example phrasings, a margin test and a keyword guard
are the proven tool here.

Layers: (1) anchored regexes for the common phrasings, English and Arabic; (2) embeddings for looser wording.

Safety, in order: only read-only commands are eligible (never reboot, lock, copy, anything with arguments);
a request must be short; its best match must be strong AND clearly ahead of the runner-up AND mention something
the command is about (so "how hot is the sun" never reads the CPU temperature, and "how do I check memory in
Linux" goes to the brain). Anything doubtful returns None and goes on the way it always did.

Vectors for the examples are cached in ~/.local/share/martin/commandmatch.npz and rebuilt when the examples or
the embedding model change.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np

CACHE = Path.home() / ".local/share/martin/commandmatch.npz"
# The embedding fallback is stricter than the regexes: it only ever sees looser wording.
MIN_SCORE = 0.70
MIN_MARGIN = 0.10
MAX_WORDS = 11

# command -> (keyword guard, example phrasings). Keep the guard broad enough for real phrasings and narrow
# enough that unrelated questions can't pass.
EXAMPLES: dict[str, tuple[str, list[str]]] = {
    "sys": (r"laptop|computer|machine|system|pc|device|health|مع|جهاز|لابتوب|حاسوب",
            ["how is my laptop doing", "system status", "give me a health check on the computer", "is everything okay with the machine",
             "how's the system", "how's the laptop doing", "is the computer okay", "كيف حال الجهاز", "هل كل شيء سليم في الكمبيوتر"]),
    "battery": (r"batter|charg|plug|power|بطاري|شحن",
                ["how's the battery", "battery level", "how much battery is left", "is the laptop charging", "what's the battery health",
                 "is it plugged in", "كم نسبة البطارية", "هل الجهاز على الشاحن"]),
    "temp": (r"laptop|computer|pc|machine|cpu|processor|fan|thermal|overheat|temperature|حرار|سخون|المروح",
             ["how hot is the laptop", "cpu temperature", "is the computer overheating", "are the fans okay", "what's the temperature of the machine",
              "is the laptop running hot", "are my fans working", "are the fans spinning", "كم درجة حرارة الجهاز"]),
    "mem": (r"memory|ram|swap|ذاكر",
            ["how much memory is free", "ram usage", "am I running out of memory", "how much ram is the laptop using", "is memory tight",
             "how much ram do I have free", "check my memory usage", "memory usage", "كم الذاكرة المتبقية"]),
    "disk": (r"disk|storage|drive|ssd|free space|space (left|free|on|remaining)|تخزين|مساحة",
             ["how much disk space is left", "storage space", "is the disk full", "how much free space do I have", "how full is the drive",
              "is my storage almost full", "how much free disk do I have", "كم المساحة المتبقية على القرص"]),
    "load": (r"cpu|processor|load|busy|معالج",
             ["how loaded is the cpu", "cpu usage", "is the processor busy", "how hard is the cpu working", "what's the system load"]),
    "top": (r"cpu|process|slow|resource|eating|hogging|using|laggy|معالج|بطيء",
            ["what's using the cpu", "which processes are eating resources", "what's slowing down the laptop", "top processes", "what is hogging my computer",
             "why is the laptop so slow", "what's making it laggy", "what's eating my cpu", "what's eating the cpu",
             "which process is using the most resources", "why is my computer so laggy", "ايه اللي بيبطئ الجهاز"]),
    "uptime": (r"up\b|uptime|on for|been on|been running|running for|since .*boot|rebooted|تشغيل",
               ["how long has the laptop been on", "uptime", "when did the computer last restart", "how long since the last reboot", "how long has the computer been running"]),
    "net": (r"online|internet|wifi|wi-fi|network|connection|connected|إنترنت|انترنت|واي فاي|شبكة|النت",
            ["am I online", "is the internet working", "wifi status", "check my connection", "is the network up", "is the wifi connected", "am I connected to the internet", "is the internet working",
             "هل الانترنت شغال", "هل النت شغال", "النت شغال ولا لا", "فيه نت"]),
    "ip": (r"\bip\b|address",
           ["what's my ip address", "my public ip", "what is the laptop's ip"]),
    "services": (r"service|unit|daemon|failed|broken|خدم",
                 ["any failed services", "is anything broken on the system", "are all services running", "any failed units"]),
    "errors": (r"error|log|journal|crash|أخطاء|سجل",
               ["any system errors lately", "what's in the error log", "has anything crashed", "show recent errors"]),
    "nowplaying": (r"playing|listening|song|track|music|بيشغل|أغنية|اغنية",
                   ["what's playing", "what song is this", "what am I listening to", "what track is on", "what song is playing", "what's this song", "ايه الاغنية دي"]),
    "jobs": (r"\bjobs?\b|working on|background|tasks? (are|is|running|in progress)|مهام",
             ["what are you working on", "any background jobs running", "how are the jobs going", "are you busy with anything", "what tasks are running", "what background jobs are running"]),
    "watches": (r"watch|monitor|keeping an eye|tracking|مراقب",
                ["what are you watching for me", "list my watches", "what are you monitoring", "what are you keeping an eye on"]),
    "schedule": (r"schedule|shift|work hours|when do i work|my week|مواعيد|شيفت",
                 ["what's my schedule", "when do I work", "what are my shift hours", "show my week", "when does my shift start", "when do I start work"]),
    "todos": (r"to-?do|task list|list|checklist|مهامي|قائمة",
              ["what's on my to-do list", "show my todos", "what do I still need to do", "my task list", "what's on my todo list", "show me my to-do list", "my todos"]),
    "notes": (r"\bnotes?\b|ملاحظات",
              ["show my notes", "what notes did I save", "read my latest notes", "عرض ملاحظاتي"]),
    "reminders": (r"reminder|remind|تذكير",
                  ["what reminders do I have", "any reminders pending", "list my reminders", "what are you going to remind me about"]),
    "prs": (r"\bpr\b|\bprs\b|pull request|review|merge",
            ["do I have open pull requests", "any PRs waiting for me", "show my pull requests", "what's waiting for my review"]),
    "ci": (r"\bci\b|build|pipeline|tests|workflow|deploy",
           ["is the build passing", "did CI pass", "how's the pipeline", "are the tests green", "is the main branch broken", "is the build green", "are the tests passing on main", "did the tests pass"]),
    "cal": (r"calendar|agenda|meeting|event|appointment",
            ["what's on my calendar", "do I have any meetings today", "what's on my agenda tomorrow", "any events this week"]),
    "ghnotify": (r"github|notification",
                 ["any github notifications", "do I have github notifications", "unread github notifications"]),
}

# Questions that are about the world or about how to do something, never "what is my machine doing".
GENERIC = re.compile(
    r"^(how (do|does|did|can|could|should|would|to)\b|explain|why (do|does|is|are)\b(?!.*\bmy\b)|who\b|tell me about|show me how|teach|write|"
    r"what is (a|an)\b|what are (the )?(best|good)|define|translate|create|make|build me|deploy|install|open|close|play|turn|set|"
    r"remind|add|buy)"
    r"|\b(cost|price|buy|best|better|worse|vs|versus|compare|recommend|review|should i|history|invented|quality|tutorial|guide|"
    r"gaming|upgrade|good|human|planets?|galaxy|universe|"
    r"command|script|function|code|linux|windows|mac|iphone|android|drone|planet|sun|moon|weather|news)\b", re.I)

# ---- layer 1: anchored regexes. Instant, precise, nothing to load. Each command: core phrasings; the whole utterance
# must be the phrasing (plus a polite prefix and "right now"), so a longer question never matches by accident.
PRE = r"(?:(?:hey |ok |okay )?(?:martin|kristin)?[, ]*)?(?:please )?(?:can you |could you )?(?:tell me |show me |give me |check |what'?s |what is |how'?s |how is |how are |is |are |do i have |have i got |any )?"
POST = r"(?:\s+(?:right now|currently|please|now|at the moment|today))*\s*[?!.؟]*"
REGEX: dict[str, list[str]] = {
    "battery": [r"(?:the |my |the laptop'?s )?batter(?:y|ies)(?: (?:level|status|health|life|percentage|percent|doing|at|left|charge))*",
                r"(?:the |my )?(?:laptop|computer|pc) (?:charging|plugged in)", r"how much batter(?:y|ies) (?:is |do i have )?(?:left|remaining)",
                r"(?:كم|كام) (?:نسبة )?(?:ال)?بطاري[ةه]", r"(?:ال)?بطاري[ةه]"],
    "temp": [r"(?:the |my )?(?:laptop|computer|pc|cpu|machine|processor)(?:'s)? (?:temp(?:erature)?|overheating|running hot|too hot|hot)",
             r"cpu temp(?:erature)?", r"(?:my |the )?fans? (?:ok|okay|working|spinning|loud|running)",
             r"(?:كم )?(?:درجة )?حرار[ةه] (?:ال)?(?:جهاز|لابتوب|معالج)"],
    "mem": [r"(?:my |the )?(?:memory|ram)(?: (?:usage|free|left|status|full|tight))*", r"how much (?:memory|ram)(?: is| do i have| am i using)?(?: free| left| available| used)?",
            r"(?:am i|are we) (?:running )?out of (?:memory|ram)", r"(?:is|are) (?:my|the) (?:memory|ram) (?:full|almost full|tight|low|ok|okay)", r"(?:كم )?(?:ال)?ذاكر[ةه](?: (?:المتبقية|الفاضية))?"],
    "disk": [r"(?:my |the )?(?:disk|storage|drive|ssd)(?: space| usage)?(?: (?:left|free|status|full|almost full))*",
             r"how much (?:disk|storage|space)(?: space)?(?: is| do i have)?(?: left| free| available| remaining)?",
             r"(?:is|are) (?:my|the) (?:disk|storage|drive|ssd) (?:full|almost full|filling up)", r"(?:كم )?(?:ال)?مساح[ةه](?: (?:المتبقية|الفاضية))?"],
    "load": [r"(?:the |my )?(?:cpu|processor) (?:usage|load|busy)", r"(?:the )?(?:system )?load", r"how (?:busy|loaded) is (?:the |my )?(?:cpu|processor|laptop|computer)"],
    "top": [r"what(?:'s| is) (?:eating|using|hogging|taking|killing|slowing)(?: up| down)? (?:my |the )?(?:cpu|processor|resources|memory|ram|laptop|computer|machine)(?: up)?",
            r"(?:the )?top (?:processes|apps|programs)", r"which (?:process(?:es)?|app|program) (?:is|are) (?:using|eating|hogging) (?:the )?(?:most|all)(?: of the)?(?: cpu| memory| ram| resources)?",
            r"why is (?:my |the )?(?:laptop|computer|pc|machine) (?:so )?(?:slow|laggy|lagging|sluggish)", r"ايه اللي (?:بيبطئ|بيهنج|بيستهلك)(?: الجهاز)?"],
    "uptime": [r"uptime", r"how long (?:has|have) (?:the |my )?(?:laptop|computer|pc|machine)(?: been)? (?:on|up|running|awake)",
               r"when did (?:the |my )?(?:laptop|computer|pc|machine) (?:last )?(?:restart|reboot|boot)"],
    "net": [r"(?:am i|are we) (?:online|connected|on the internet)", r"(?:the |my )?(?:internet|wi-?fi|network|connection|net)(?: (?:working|up|down|connected|ok|okay|status|check))*",
            r"(?:check|test) (?:if |whether )?(?:my |the )?(?:internet|connection|wi-?fi|network)(?: is| are)?(?: working| up| down)?", r"(?:am i|are we) connected(?: to the internet| to wi-?fi)?",
            r"(?:هل )?(?:ال)?(?:نت|انترنت|إنترنت|واي ?فاي)(?: شغال(?: ولا لا)?)?", r"فيه نت"],
    "ip": [r"(?:what'?s |what is )?my (?:public |local |external )?ip(?: address)?", r"(?:the )?(?:laptop|computer)'?s ip"],
    "services": [r"(?:any |did any )?(?:failed |broken )?(?:services?|units?)(?: (?:failed|broken|down))?", r"(?:is )?anything broken(?: on the system| on the laptop)?",
                 r"(?:are )?(?:all )?(?:the )?services (?:running|ok|okay|healthy)"],
    "errors": [r"(?:any )?(?:recent |system )?errors(?: lately| in the log| in the journal)?", r"(?:what'?s )?in the (?:error |system )?(?:log|journal)", r"has anything crashed"],
    "nowplaying": [r"what(?:'s| is) (?:currently |now )?playing", r"what (?:song|track|music) (?:is )?(?:this|playing|on|that)", r"what am i listening to",
                   r"what'?s this (?:song|track)", r"ايه (?:ال)?(?:اغنية|أغنية|الأغنية) دي"],
    "jobs": [r"what are you (?:working on|doing|up to)", r"(?:any )?(?:background )?(?:jobs|tasks)(?: (?:running|going|in progress|status))*",
             r"how (?:are|is) the (?:background )?(?:jobs?|tasks?) (?:going|doing)", r"are you (?:busy|working)(?: on anything)?"],
    "watches": [r"what are you (?:watching|monitoring|keeping an eye on)(?: for me)?", r"(?:list |show )?(?:my |the )?watches(?: list)?", r"which watches do i have"],
    "schedule": [r"(?:what'?s )?my (?:schedule|week|shift(?: hours| times)?|work hours)", r"when (?:do i|does my) (?:work|shift)(?: start| end)?", r"when (?:do|does) (?:my )?shift (?:start|end)",
                 r"(?:مواعيد|شيفت)(?:ي)?"],
    "todos": [r"(?:what'?s on )?my (?:to-?do|todo)s?(?: list)?", r"(?:show|list|read) (?:me )?(?:my )?(?:to-?do|todo)s?(?: list)?", r"what do i (?:still )?(?:need|have) to do"],
    "notes": [r"(?:show|read|list|open) (?:me )?(?:my )?(?:latest |recent |saved )?notes", r"what notes (?:do i have|did i save)(?: saved)?", r"عرض ملاحظاتي"],
    "reminders": [r"(?:what|which) reminders (?:do i have|are (?:pending|set|coming))", r"(?:list|show) (?:my )?reminders", r"(?:any |do i have any )reminders(?: pending| set)?"],
    "prs": [r"(?:my |any |open |the )*(?:prs|pull requests)(?: (?:waiting|open|for me|on me|for review))*", r"what'?s waiting (?:for|on) my review"],
    "ci": [r"(?:did|does|do) (?:the )?(?:ci|build|tests?|pipeline) pass", r"(?:is|are) (?:the )?(?:ci|build|pipeline|main(?: branch)?|tests?) (?:passing|green|broken|failing|red|ok|okay)(?: on (?:main|master|the main branch))?",
           r"how'?s (?:the )?(?:ci|build|pipeline)"],
    "ghnotify": [r"(?:any |unread )?github notifications"],
    "cal": [r"(?:what'?s |what is )?(?:on )?my (?:calendar|agenda)(?: (?:today|tomorrow|this week))?", r"(?:do i have|any) (?:meetings|events|appointments)(?: (?:today|tomorrow|this week))?",
            r"what (?:meetings|events) do i have(?: (?:today|tomorrow|this week))?", r"what'?s on (?:today|tomorrow)"],
    "sys": [r"(?:the |my )?(?:laptop|computer|machine|system|pc)(?: doing| okay| ok| status| health| alright)*", r"(?:a )?system (?:status|health|check)(?: check)?", r"(?:a )?health check(?: on the (?:laptop|computer|system|machine))?",
            r"is (?:everything|the (?:laptop|computer|machine|system)) (?:ok|okay|fine|alright|healthy)(?: with the (?:laptop|computer|machine|system))?",
            r"(?:كيف )?(?:حال )?(?:ال)?(?:جهاز|لابتوب|كمبيوتر)"],
}
_RX = {c: re.compile(r"^" + PRE + r"(?:" + "|".join(ps) + r")" + POST + r"$", re.I) for c, ps in REGEX.items()}


def regex_match(t: str):
    for cmd, rx in _RX.items():
        if rx.match(t):
            return cmd
    return None


# A status question opens like a question or a request; a statement ("my memory is bad") does not.
STATUS_START = re.compile(r"^(how|what|which|is|are|am|do|does|did|any|show|check|list|tell|why|when|where|هل|كام|كم|ايه|إيه)\b", re.I)
EMB_REJECT = re.compile(r"\b(about|advice|should|hard|easy|difficult|year|under|over|dollars?|tonight|tomorrow|later|python|java|acid|write|joke)\b|\bon [a-z]+$", re.I)

_state: dict = {}


def _sig() -> str:
    return hashlib.sha1(json.dumps({k: v[1] for k, v in EXAMPLES.items()}, sort_keys=True).encode()).hexdigest()[:16]


def _build():
    from martin import router
    enc, model = router._encoder()
    names, texts = [], []
    for name, (_g, ex) in EXAMPLES.items():
        for e in ex:
            names.append(name)
            texts.append(e)
    sig = _sig() + "|" + model
    try:
        c = np.load(CACHE, allow_pickle=False)
        if str(c["sig"]) == sig:
            return enc, list(c["names"]), c["vecs"]
    except (OSError, ValueError, KeyError):
        pass
    vecs = np.stack([enc.query(t) for t in texts]).astype(np.float32)
    vecs /= np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9)
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        np.savez(CACHE, sig=sig, names=np.array(names), vecs=vecs)
    except OSError:
        pass
    return enc, names, vecs


def _ready():
    if "vecs" not in _state:
        enc, names, vecs = _build()
        _state.update(enc=enc, names=names, vecs=vecs)
    return _state


def match(text: str):
    """(command name, score, margin) when `text` clearly asks for one of the local commands, else None."""
    t = re.sub(r"^(hey |ok |okay )?(martin|kristin)[,:]?\s+", "", text.strip(), flags=re.I).strip(" .!?؟")
    words = t.split()
    if not t or len(words) > MAX_WORDS:
        return None
    hit = regex_match(t)                                    # layer 1: instant, nothing to load
    if hit:
        return hit, 1.0, 1.0
    if len(words) < 2 or not STATUS_START.match(t) or EMB_REJECT.search(t):
        return None
    try:
        s = _ready()
        q = s["enc"].query(t).astype(np.float32)
        q /= max(float(np.linalg.norm(q)), 1e-9)
        sims = s["vecs"] @ q
    except Exception:
        return None
    best: dict[str, float] = {}
    for n, v in zip(s["names"], sims):
        best[n] = max(best.get(n, -1.0), float(v))
    ranked = sorted(best.items(), key=lambda kv: -kv[1])
    (top, score), second = ranked[0], (ranked[1][1] if len(ranked) > 1 else 0.0)
    if score < MIN_SCORE or score - second < MIN_MARGIN or GENERIC.search(t):
        return None
    if not re.search(EXAMPLES[top][0], t, re.I):
        return None
    return top, score, score - second
