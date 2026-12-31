"""Every setting has a page, takes only what is offered, is kept in the file, and works at once where it says so. Nothing real is touched."""
import re, sys, tempfile, threading, tomllib
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import abilities, daemon as D, phone, settings as S

tmp = Path(tempfile.mkdtemp()); D.CONFIG = tmp / "config.toml"
D.CONFIG.write_text('[martin]\nuser_name = "Sam"\nwake_word = true   # stays\nvoice = "pocket-anna"\n', encoding="utf-8")
did = []
phone.running, phone.far = lambda: True, lambda: False
phone.switch = lambda on: did.append(("phone", on)) or "ok"; phone.outside = lambda on: did.append(("outside", on)) or "ok"
m = NS(cfg={**D.DEFAULTS, "voice": "pocket-anna", "user_name": "Sam"}, brains={"claude": NS(label="Claude")}, push=lambda *a: did.append("push"), ears=NS(ensure=lambda: did.append("ears")),
       brain_options=lambda: {"model": "sonnet", "effort": "low", "models": [{"id": "sonnet", "name": "Sonnet"}, {"id": "opus", "name": "Opus"}], "efforts": ["low", "high"]},
       set_brain_option=lambda k, v: (did.append((k, v)) or True, ""), switch_brain=lambda v, announce: did.append(("brain", v)), change_voice=lambda v, p: did.append(("voice", v)))
saved = lambda: tomllib.loads(D.CONFIG.read_text(encoding="utf-8"))["martin"]
press = lambda page, row, action="": abilities.press(m, {"page": page, "row": row, "action": action})
say = lambda page, text: abilities.press(m, {"page": page, "action": "say", "text": text})

pages = {p["id"]: p for p in abilities.pages(m, abilities.SETTINGS)}
assert set(pages) == set(abilities.SETTINGS) and all(p["group"] == "Settings" and p["rows"] and p["glyph"] for p in pages.values())
rows = [r for p in pages.values() for r in p["rows"]]
assert len({r["id"] for r in rows}) == len(rows) and all(r["title"] and ("on" in r or "options" in r or "actions" in r or r["id"] == "user_name") for r in rows)
for r in rows:                                          # what is set is always among the choices, and named
    if "options" in r: assert r["value"] in [o["id"] for o in r["options"]] and all(o["label"] for o in r["options"]), r
# What a user would want to change and has no place here: say so in this list, or give it one.
INSIDE = {"say_as", "persona", "wake_phrases", "day_model", "codex_model", "codex_effort", "context_compact_at", "context_urgent_pct", "context_fast_reset_at",
          "brain_deny_tools", "brain_skill_budget", "decision_route"}
assert set(D.DEFAULTS) - {s.key for _, _, all_ in S.SECTIONS.values() for s in all_} == INSIDE, set(D.DEFAULTS) ^ INSIDE

assert press("set-ears", "wake_word")["ok"] and m.cfg["wake_word"] is False and saved()["wake_word"] is False and "ears" in did
assert press("set-day", "heartbeat_think_minutes", "240")["ok"] and saved()["heartbeat_think_minutes"] == 240 and isinstance(m.cfg["heartbeat_think_minutes"], int)
assert press("set-screen", "presence", "stage")["ok"] and saved()["presence"] == "stage" and not press("set-screen", "presence", "huge")["ok"]
assert press("set-mind", "model", "opus")["ok"] and ("model", "opus") in did and press("set-mind", "brain", "claude")["ok"]
assert "next time" in press("set-mind", "connectors")["text"] and saved()["connectors"] is True
press("set-voice", "voice_lively", "0.5"); [t.join(5) for t in threading.enumerate() if t is not threading.current_thread() and "change_voice" in t.name or "lambda" in t.name]
assert saved()["voice_lively"] == 0.5 and ("voice", "pocket-anna") in did and not press("set-voice", "speech_rate", "1.3")["ok"]
for text, key, want in (("quiet hours 9:30 to 11:00", "quiet_hours", "09:30-11:00"), ("Quiet hours: 23:00 \u2013 07:00", "quiet_hours", "23:00-07:00"), ("work off", "shift", ""), ("Work days sat, sun", "shift_days", "sat,sun")):
    assert say("set-day", text)["ok"] and saved()[key] == want, (text, saved())
for text in ("quiet hours 25:00-07:00", "quiet hours late", "quiet hours off", "shoe size 44", ""): assert not say("set-day", text)["ok"], text
assert say("set-you", 'your name Jos\u00e9')["ok"] and saved()["user_name"] == "Jos\u00e9" and not say("set-you", 'your name "x"')["ok"]
assert say("set-you", "say Siobhan as Shivawn")["ok"] and saved()["say_as"] == {"Siobhan": "Shivawn"} and press("set-you", "say:Siobhan", "drop")["ok"] and saved()["say_as"] == {}
assert press("set-far", "phone")["ok"] and press("set-far", "outside", "on")["ok"] and did[-2:] == [("phone", False), ("outside", True)]
assert next(r for r in pages["set-far"]["rows"] if r["id"] == "outside")["actions"][0]["sure"]      # the internet takes two presses
assert not set(abilities.SETTINGS) & set(abilities.ALL) and not abilities.call(m, {"name": "set-voice"})["ok"] and "set-" not in abilities.help_text().replace("set-setting", "")
print("settings: ok,", len(rows), "settings on", len(pages), "pages")
