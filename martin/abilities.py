"""Abilities: features that plug into MARTIN without touching the daemon each time.

An ability is a module listed in ALL. It may have any of
  cli(rest) -> int            `martin <name> …`, in its own process
  call(m, cmd) -> dict|str    the same name asked of the daemon: {"cmd": "ability", "name", ...}; needs its state
  tick(m)                     once a minute, in a thread of its own; must be quick and may never raise for long
  page(m) -> dict | None      a page of mission control: {"title", "rows": [{"id", "title", "text", "on"?, "glyph"?, "actions"}]}
  press(m, row, action)       a button on that page; returns the words to show
  intent(m, text) -> str|None a set phrase answered at once, without a model
HELP is what the brain reads (`martin help`), one line each.
"""
from __future__ import annotations

import asyncio
import importlib
import threading
import time
import traceback

# command -> (module, one line for the brain and `martin help`)
ALL: dict[str, tuple[str, str]] = {
    "limits": ("guardrails", "limits list | set app|folder|task|tool \"<what>\" never|look|ask|normal: what you may touch"),
    "panic": ("guardrails", "panic | panic off: stop everything at once"),
    "private": ("guardrails", "private on [30m] | off: nothing is written down or remembered"),
    "record": ("record", "record [today|week|<words>]: everything you did, why, and what it cost"),
    "budget": ("budget", "budget | budget reserve 25 | budget share \"<watch>\" 10: how much of the Claude limit may go on its own"),
    "notes": ("notes", "notes save|ask|show|promise|kept: your memory, an Obsidian vault with a note per person, project and fact"),
    "goal": ("goals", "goal add|team \"<outcome>\" | list | show | answer: reach an outcome over days, planned, checked, in the background; team = several agents now"),
    "trigger": ("triggers", "trigger file|price|page|mail \"<what>\" [--below N] [--do \"<instructions>\"]: act when something changes"),
    "template": ("templates", "template save|from|run|list: jobs to repeat, with {blanks}"),
    "routine": ("routine", "routine save \"<phrase>\" \"<step>\" …: one phrase runs many steps (see `martin routine`)"),
    "tool": ("tools", "tool make|test|keep|run|list: small programs of your own, written and tested by you, kept with the user's yes"),
    "windows": ("windowing", "windows save|restore \"<name>\" | clear | back | map | slide \"<app>\" left|right|off: groups of windows"),
    "project": ("workspace", "project add|switch \"<name>\" | leave | list: each project's folder and windows, brought back as they were"),
    "mode": ("modes", "mode focus [50m] | calm | presentation | off | battery 18:00: how the PC and you behave"),
    "sound": ("devices", "sound list | use \"<device>\" | app \"<app>\" \"<device>\"|<percent>: where things play"),
    "usb": ("devices", "usb list | eject <letter>"),
    "net": ("devices", "net list | use \"<Wi-Fi>\" | when \"<Wi-Fi>\" \"<routine>\""),
    "capture": ("captures", "capture screen|window|area|film|text: pictures and films for the user"),
    "signs": ("signs", "signs: who uses the microphone, camera or screen"),
    "timeline": ("signs", "timeline [days]: what happened to this PC: updates, crashes, restore points, your changes"),
    "access": ("signs", "access magnifier|narrator|keyboard|captions|voice on|off"),
    "hidden": ("hidden", "hidden open \"<app|file|address>\" | ui see|click|set|type|shot … | end: work on a desktop of your own, without the user's pointer; prefer it for longer work in programs"),
    "this": ("selection", "this | this do \"<what>\": the marked text and window the user means by \"this\""),
    "app": ("smallapps", "app make \"<name>\" \"<what>\" | change | open | close | list: small apps that stay on the desktop"),
    "repair": ("care", "repair look | startup [off|on \"<name>\"] | fix files|image|device|update|network: the health of this PC"),
    "apps": ("changes", "apps find|install|update|remove|list: programs through winget"),
    "undo-setting": ("changes", "undo-setting list | last | <number>: take back a setting or an install"),
    "set-setting": ("changes", "set-setting \"HKCU\\…\" <name> <value> [--dword] --why \"<what it does>\": change a Windows setting so that it can be taken back; use this, not reg or Set-ItemProperty"),
    "tidy": ("tidy", "tidy big|twice|old|junk|sort|away|back: space and order on the disk"),
    "backup": ("backup", "backup to|add|now|test|restore|list: daily backups, tested every week"),
    "dictate": ("dictate", "dictate on|off|polish | word \"<heard>\" \"<meant>\": writing by speaking, where the user's cursor is"),
    "captions": ("captions", "captions on [--to \"<language>\"] | off | save: live captions and translation of anything that plays"),
    "people": ("voiceid", "people [learn|level|forget \"<name>\"]: whose voice he knows"),
    "phone": ("phone", "phone do <tool> name=value … | wait | tools | task \"<what>\" | gemma \"<what>\" | work | stop: act on the user's phone (flashlight, alarms, apps, messages …) | on|off|pair | send \"<text or link>\" | list: handing things over"),
    "setup": ("setup_guide", "setup [show]: what is still to set up, and what each thing is for"),
    "update": ("updates", "update [now|back|auto on|off]: a newer version of MARTIN"),
    "seen": ("seen", "seen find \"<words>\" [--days 7] | on|off | forget hour|today|all: the private timeline of what was on the screen"),
    "habits": ("habits", "habits: what the user does again and again"),
    "teach": ("teach", "teach start \"<name>\" | stop | list | run \"<name>\" [field=value]: the user shows you something once"),
    "plan": ("planner", "plan day|week | protect 09:00-11:00 [days] | list: planning around what matters"),
    "money": ("money", "money list|month|add|import|find: bills, subscriptions, spending; view only, you never pay"),
    "trip": ("outings", "trip list|add|find: journeys"),
    "shop": ("outings", "shop \"<what>\" [--up-to \"300 EUR\"]: compares offers; buying stays with the user"),
    "home": ("smarthome", "home list | on|off|toggle|set \"<name>\" …: lights, heating, scenes"),
    "health": ("wellbeing", "health | breaks 50|off | bed 23:30|off: breaks, sleep, screen time"),
    "music": ("music", "music find|projects|copy|mix|folder: samples, FL Studio projects and copies of them, checking a mix"),
    "code": ("coding", "code list|test|review [\"<name>\"] | add \"<folder>\" --test \"<command>\": builds, failures, review"),
    "invoice": ("business", "invoice new|list|paid|from: invoices as PDF; sending stays with the user"),
    "client": ("business", "client add|list|show: clients"),
    "rival": ("business", "rival add \"<name>\" <page>: says when a competitor's page changes"),
    "study": ("study", "study new|add|ask|cards|talk|plan \"<subject>\": a notebook that answers only from the user's sources"),
    "vault": ("vault", "vault fill \"<name>\" | list | add|new \"<name>\" <site> [<user>]: sign in without ever seeing the password"),
    "find": ("finder", "find \"<words>\": which of your notes, goals, routines, projects and pages fit"),
    "second": ("second", "second \"<claim or question>\": another brain checks it before the user relies on it"),
    "local": ("local", "local ask \"<text>\": the small offline brain on this PC"),
    "parts": ("parts", "parts: downloads that are available and what they add"),
    "practice": ("practice", "practice \"<title>\" \"<instructions>\": a run that only shows what would happen"),
    "shield": ("shield", "shield test: check the protection against hidden instructions"),
}
# Pages only the user reaches: there is no command for them. page -> section of settings.py
SETTINGS = {"set-" + s: s for s in ("voice", "ears", "mind", "screen", "day", "you", "far")}
GROUPS = {
    "Settings": tuple(SETTINGS),
    "Working for you": ("goal", "plan", "routine", "trigger", "template", "teach", "habits", "tool", "project"),
    "Your days": ("money", "trip", "home", "health", "study", "music", "code", "invoice"),
    "This PC": ("windows", "mode", "sound", "capture", "app", "this", "repair", "apps", "tidy", "backup"),
    "Voice and phone": ("dictate", "captions", "people", "phone"),
    "Private and safe": ("notes", "vault", "seen", "signs", "limits", "budget", "record", "setup", "update"),
}
PAGES = tuple(p for g in GROUPS.values() for p in g)
_loaded: dict[str, object] = {}
_busy: set[str] = set()
_failed: dict[str, float] = {}


def module(name: str):
    if name in SETTINGS:
        from martin import settings
        return getattr(settings, SETTINGS[name])
    if name not in ALL:
        return None
    mod = ALL[name][0]
    if mod not in _loaded:
        _loaded[mod] = importlib.import_module("martin." + mod)
    return _loaded[mod]


def _each(what: str):
    """Every module once that has this function."""
    seen = set()
    for name in ALL:
        if ALL[name][0] in seen:
            continue
        seen.add(ALL[name][0])
        try:
            mod = module(name)
        except Exception as e:                       # one broken ability must not take the others along
            _say(name, "import", e)
            continue
        if hasattr(mod, what):
            yield ALL[name][0], getattr(mod, what)


def _say(name, what, e):
    if time.time() - _failed.get(name + what, 0) > 3600:
        _failed[name + what] = time.time()
        print(f"ability {name} {what}: {e!r}\n{traceback.format_exc(limit=-3)}", flush=True)


def tick(m):
    """Each ability in its own thread, never twice at once: a slow one only holds up itself."""
    def run(name, fn):
        try:
            fn(m)
        except Exception as e:
            _say(name, "tick", e)
        finally:
            _busy.discard(name)
    for name, fn in _each("tick"):
        if name not in _busy:
            _busy.add(name)
            threading.Thread(target=run, args=(name, fn), daemon=True, name="tick-" + name).start()


def intent(m, text: str):
    for name, fn in _each("intent"):
        try:
            said = fn(m, text)
        except Exception as e:
            _say(name, "intent", e)
            continue
        if said:
            return said
    return None


def call(m, cmd: dict) -> dict:
    name = str(cmd.get("name", ""))
    mod = module(name)
    try:
        if not hasattr(mod, "call"):
            raise ValueError("MARTIN has no such ability.")
        r = mod.call(m, cmd)
        r = r if isinstance(r, dict) else {"ok": True, "text": str(r)}
    except (ValueError, OSError, KeyError, TypeError) as e:
        r = {"ok": False, "text": str(e) or repr(e)}
    return {"ok": True, "text": "", **r, "type": "ability_result", "name": name}


def pages(m, only=PAGES) -> list[dict]:
    out = []
    for name in only:
        try:
            p = module(name).page(m)
        except Exception as e:
            _say(name, "page", e)
            continue
        if p:
            out.append({"id": name, "group": next(g for g, ps in GROUPS.items() if name in ps), **p})
    return out


def press(m, cmd: dict) -> dict:
    name = str(cmd.get("page", ""))
    try:
        if name not in PAGES:
            raise ValueError("This page is gone.")
        mod = module(name)
        said = mod.say(m, str(cmd.get("text", "")).strip()) if cmd.get("action") == "say" else mod.press(m, str(cmd.get("row", "")), str(cmd.get("action", "")))
        return {"type": "page_result", "ok": True, "text": said or ""}
    except (ValueError, OSError, KeyError, TypeError) as e:
        return {"type": "page_result", "ok": False, "text": str(e) or repr(e)}


def ask(name: str, timeout: float = 60, **k) -> dict:
    """From another process: have the daemon do it."""
    from martin.cli import rpc
    try:
        return asyncio.run(rpc({"cmd": "ability", "name": name, **k}, "ability_result", timeout))
    except TimeoutError:
        return {"ok": False, "text": "MARTIN didn't answer in time."}
    except Exception:
        return {"ok": False, "text": "MARTIN is not running."}


def ask_cli(name: str, timeout: float = 60, **k) -> int:
    r = ask(name, timeout, **k)
    print(r.get("text", ""))
    return 0 if r.get("ok") else 1


def help_text() -> str:
    return "\n".join("  martin " + line for _, line in ALL.values())
