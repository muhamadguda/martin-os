"""Search that answers and acts: what MARTIN knows about the words typed in Smooth's search, at once and without a model.

Notes, promises, goals, routines, templates, triggers, projects, saved windows, small apps, his pages and what he can switch.
"""
from __future__ import annotations

import re
import time

from martin import abilities

# words somebody may type -> (what is shown, page to open)
SWITCHES = [("focus mode", "focus", "mode", "focus"), ("calm mode", "leaf", "mode", "calm"), ("presentation mode", "screen", "mode", "presentation"), ("clear desk", "screen", "windows", "desk"),
            ("stop everything (panic)", "stop", "limits", "panic"), ("private mode", "hide", "limits", "private")]
MINE = ("goal", "routine", "template", "trigger", "project", "windows", "app", "notes")      # pages whose rows are the user's own things
NAMES = {"goal": "Goals", "routine": "Routines", "trigger": "Triggers", "template": "Templates", "project": "Projects", "windows": "Windows and groups", "mode": "Modes and battery", "sound": "Sound, USB and networks",
         "capture": "Pictures and films of the screen", "app": "Small apps", "repair": "Health of this PC", "apps": "Apps and changes", "tidy": "Files and space", "backup": "Backup", "setup": "Setup", "update": "Updates", "plan": "Planning", "teach": "Shown to him", "habits": "Habits", "dictate": "Dictation", "captions": "Captions", "people": "Voices he knows", "phone": "Phone", "seen": "Timeline", "money": "Money and bills",
         "trip": "Travel and shopping", "home": "Home", "health": "Breaks and sleep", "music": "Music", "code": "Code", "invoice": "Business and invoices", "study": "Learning", "vault": "Passwords", "signs": "Who uses the microphone and camera", "notes": "People, projects and promises", "limits": "Limits and permissions", "budget": "Budget and usage", "record": "Record of what MARTIN did"}
_shown: dict[str, tuple] = {}
_kept = {"at": 0.0, "pages": []}


def _fits(q: list[str], *texts: str) -> int:
    """How well it fits: every word has to be there, at the start of a word; the title counts more."""
    all_ = " ".join(texts).lower()
    if not all(re.search(r"(?<!\w)" + re.escape(w), all_) for w in q):
        return 0
    return 3 if texts[0].lower().startswith(" ".join(q)) else 2 if all(w in texts[0].lower() for w in q) else 1


def look(m, text: str) -> list[dict]:
    q = re.findall(r"\w+", text.lower())
    if not q or len("".join(q)) < 3:
        return []
    hits = []

    def add(score, kind, title, sub, glyph, do):
        if score:
            hits.append({"id": f"{kind}:{title}"[:120], "title": title[:120], "text": sub[:140], "glyph": glyph, "kind": kind, "score": score, "do": do})
    for title, glyph, page, row in SWITCHES:
        add(_fits(q, title), "Switch", title[0].upper() + title[1:], "MARTIN", glyph, ("press", page, row, "on" if row == "panic" else ""))
    for page, title in NAMES.items():
        add(_fits(q, title), "Page", title, "MARTIN", "bolt", ("page", page))
    if time.time() - _kept["at"] > 20:
        _kept.update(at=time.time(), pages=abilities.pages(m, MINE))
    for p in _kept["pages"]:
        for r in p["rows"]:
            acts = [a["id"] for a in r.get("actions", [])]
            first = next((a for a in ("run", "open", "restore", "switch", "show") if a in acts), None)
            if not r["id"].startswith("w:"):
                add(_fits(q, r["title"], r.get("text", "")), p["title"], r["title"], r.get("text", ""), r.get("glyph") or p.get("glyph", ""), ("press", p["id"], r["id"], first) if first else ("page", p["id"]))
    hits.sort(key=lambda h: -h["score"])
    out = hits[:6]
    for h in out:
        _shown[h["id"]] = (h.pop("do"), time.time())
    for k in [k for k, v in _shown.items() if time.time() - v[1] > 600]:
        del _shown[k]
    return out


def call(m, cmd):
    if cmd.get("action") == "do":
        do = _shown.get(str(cmd.get("id", "")), (None,))[0]
        if not do:
            raise ValueError("Search for it again, please.")
        if do[0] == "page":
            m.show_page(do[1])
            return ""
        return abilities.press(m, {"page": do[1], "row": do[2], "action": do[3]})
    q = str(cmd.get("text", ""))
    return {"q": q, "hits": look(m, q)}


def cli(rest):
    r = abilities.ask("find", text=" ".join(rest))
    print("\n".join(f"{h['kind']}: {h['title']} · {h['text']}" for h in r.get("hits", [])) or "Nothing of mine fits that.")
    return 0
