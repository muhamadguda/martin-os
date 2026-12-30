"""Lights, plugs, heating and scenes, through your own Home Assistant.

  martin home setup                       you give its address and a token, in a window of its own (Home Assistant: profile, security, long-lived tokens)
  martin home list ["<words>"]            what there is and how it is
  martin home on|off|toggle "<name>"      lights, switches, fans, scenes, scripts
  martin home set "<name>" 40%|21°        brightness or temperature

Locks, alarms, garage doors and cameras are never switched by voice or by MARTIN alone: each asks first. The token stays in Windows'
own store for your account and is never shown.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from martin import store

FILE = Path.home() / ".config/martin/home.json"
EASY = {"light", "switch", "fan", "scene", "script", "input_boolean", "climate", "media_player", "cover", "vacuum", "humidifier"}
CAREFUL = {"lock", "alarm_control_panel", "camera", "siren", "valve", "button", "automation"}


def _config() -> tuple[str, str]:
    from martin import vault
    c = store.load(FILE, {})
    if not c.get("url"):
        raise ValueError("Your home isn't connected yet. Run: martin home setup")
    return c["url"], vault.keyring_get("home")


def ask(path: str, data: dict | None = None):
    url, token = _config()
    r = urllib.request.Request(url + "/api/" + path, None if data is None else json.dumps(data).encode(), {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=8) as f:
            return json.loads(f.read() or b"null")
    except urllib.error.HTTPError as e:
        raise ValueError("Home Assistant doesn't accept the token any more." if e.code == 401 else f"Home Assistant refused ({e.code}).")
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Home Assistant doesn't answer.")


def things(all_=False) -> list[dict]:
    out = []
    for s in ask("states"):
        kind = s["entity_id"].split(".")[0]
        if kind in EASY | CAREFUL | ({"sensor", "binary_sensor"} if all_ else set()):
            a = s.get("attributes", {})
            out.append({"id": s["entity_id"], "title": str(a.get("friendly_name") or s["entity_id"]), "kind": kind, "state": s["state"], "unit": a.get("unit_of_measurement", ""), "level": a.get("brightness"), "temp": a.get("current_temperature"), "class": a.get("device_class", "")})
    return out


def careful(t) -> bool:
    return t["kind"] in CAREFUL or t["kind"] == "cover" and t["class"] in ("garage", "gate", "door")


def act(m, what: str, name: str, value: str = "") -> str:
    t = store.pick([x for x in things() if x["kind"] not in ("automation",)], name)
    k, data, service = t["kind"], {"entity_id": t["id"]}, {"on": "turn_on", "off": "turn_off", "toggle": "toggle"}.get(what, "")
    if what == "set":
        n = re.search(r"-?\d+(?:[.,]\d+)?", value)
        if not n:
            raise ValueError("Set it to what?")
        n = float(n[0].replace(",", "."))
        if k == "light":
            service, data["brightness_pct"] = "turn_on", max(0, min(100, round(n)))
        elif k == "climate":
            if not 5 <= n <= 30:
                raise ValueError("Between 5 and 30 degrees, please.")
            service, data["temperature"] = "set_temperature", n
        elif k == "cover":
            service, data["position"] = "set_cover_position", max(0, min(100, round(n)))
        else:
            raise ValueError(f"{t['title']} can only be on or off.")
    elif k in ("scene", "script"):
        service = "turn_on"
    elif k == "cover":
        service = {"on": "open_cover", "off": "close_cover"}.get(what, "toggle")
    elif k == "lock":
        service = "lock" if what == "on" else "unlock"
    elif k == "alarm_control_panel":
        raise ValueError("Alarms stay with you: use the alarm's own app.")
    if careful(t) and not m.confirm(f"{service.replace('_', ' ')} {t['title']}"):
        raise ValueError("Then I leave it.")
    ask(f"services/{k}/{service}", data)
    m.log({"event": "home", "what": service, "thing": t["title"]})
    return f"{t['title']}: {'set to ' + value if what == 'set' else 'done' if k in ('scene', 'script') else what}."


def setup() -> str:
    """The user types both into a window of its own; MARTIN sees neither."""
    from martin import vault
    url = vault.window("Your home", "The address of Home Assistant, such as http://homeassistant.local:8123", secret=False).strip().rstrip("/")
    if not re.fullmatch(r"https?://[\w.:\[\]-]+", url):
        raise ValueError("That isn't an address.")
    token = vault.window("Your home", "A long-lived access token from your Home Assistant profile", secret=True).strip()
    if not token:
        raise ValueError("Nothing was changed.")
    vault.keyring_set("home", token)
    store.save(FILE, {"url": url})
    return f"Connected: {len(things())} things."


def intent(m, text):
    if not FILE.exists():
        return None
    x = re.fullmatch(r"(?:martin\W+)?(?:please )?turn (on|off) (?:the )?(.{3,40})|(?:martin\W+)?(?:please )?turn (?:the )?(.{3,40}?) (on|off)", text.strip().rstrip(".!?"), re.I)
    if not x:
        return None
    try:
        return act(m, (x[1] or x[4]).lower(), x[2] or x[3])
    except ValueError as e:
        return None if "don't have that" in str(e) else str(e)


_seen = {"at": 0.0, "rows": [], "bad": ""}


def tick(m):
    if FILE.exists():
        try:
            _seen.update(rows=things(), bad="")
        except (ValueError, OSError) as e:
            _seen.update(bad=str(e))


def page(m):
    if not FILE.exists():
        return {"title": "Home", "glyph": "home", "text": "Not connected", "rows": [{"id": "setup", "glyph": "home", "title": "Connect Home Assistant", "text": "You type its address and a token into a window of its own", "actions": [{"id": "setup", "label": "Connect"}]}]}
    rows = [{"id": t["id"], "group": t["kind"].replace("_", " ").title(), "glyph": "warn" if careful(t) else "home", "title": t["title"], "text": f"{t['temp']}°" if t["temp"] else "" if t["state"] in ("on", "off") else t["state"],
             **({"on": t["state"] == "on"} if t["kind"] in ("light", "switch", "fan", "input_boolean") else {"actions": [{"id": "on", "label": {"scene": "Start", "script": "Run", "cover": "Open", "lock": "Lock"}.get(t["kind"], "On")}, *([{"id": "off", "label": "Close" if t["kind"] == "cover" else "Unlock" if t["kind"] == "lock" else "Off"}] if t["kind"] not in ("scene", "script") else [])]})} for t in _seen["rows"] if t["kind"] not in ("alarm_control_panel", "camera", "automation")]
    return {"title": "Home", "glyph": "home", "text": _seen["bad"] or f"{len(rows)} things", "rows": rows, "empty": "Looking…"}


def press(m, row, action):
    if action == "setup":
        import threading
        from martin import care
        return care._behind(m, "Connecting your home", setup)
    said = act(m, action or "toggle", row)
    for t in _seen["rows"]:
        if t["id"] == row and t["state"] in ("on", "off"):
            t["state"] = "off" if t["state"] == "on" else "on"
    return said


def call(m, cmd):
    return {"text": act(m, str(cmd.get("action", "")), str(cmd.get("text", "")), str(cmd.get("value", "")))}


@store.run
def cli(rest):
    from martin import abilities
    a = rest[0] if rest else ""
    if a == "setup":
        return print(setup())
    if a == "list":
        q = " ".join(rest[1:]).lower()
        return print("\n".join(f"{t['title']}: {t['state']}{t['unit']} ({t['kind']})" for t in things(True) if q in t["title"].lower()) or "Nothing like that.")
    if a in ("on", "off", "toggle") and len(rest) > 1:
        return abilities.ask_cli("home", action=a, text=" ".join(rest[1:]))
    if a == "set" and len(rest) > 2:
        return abilities.ask_cli("home", action="set", text=" ".join(rest[1:-1]), value=rest[-1])
    print(__doc__.strip())
    return 2
