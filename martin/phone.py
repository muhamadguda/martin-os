"""Your phone: pairing, what is handed from the PC to it and back, doing things on it, and Telegram.

  martin phone on|off                 the phone page on your own network (encrypted, paired phones only)
  martin phone outside on|off         paired phones reach this PC from anywhere, with nothing but the app; this PC gets an address on
                                      the internet for that (Tailscale Funnel), behind which only paired phones get an answer
  martin phone pair                   a code to scan, good for five minutes and one phone
  martin phone send "<text or link>"  it waits on the phone's page under "From your PC"
  martin phone list                   what waits on either side
  martin phone do <tool> [name=value …] | wait | tools | task "<what>" | gemma "<what>" | work | stop
                                      acts on the phone through the MARTIN app there (phonework.py)

On the phone, "Give to PC" sends text or a link back: it waits in mission control and "open what my phone sent" opens it. A
conversation and its tasks are the same on both, so a task begun on one goes on on the other.
"""
from __future__ import annotations

import io
import json
import re
import sys
import threading
import time
from pathlib import Path

from martin import phonework

HOME = Path.home()
CONF = HOME / ".config/martin"
FILE = HOME / ".local/share/martin/handoff.json"
ACTS = ("do", "wait", "tools", "task", "gemma", "work", "stop")
_lock = threading.RLock()
tick = phonework.tick


def load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"phone": [], "pc": []}


def _put(side: str, text: str) -> dict:
    """side: who gets it"""
    text = text.strip()
    if not text or len(text) > 4000:
        raise ValueError("Say what to hand over." if not text else "That is too long to hand over.")
    with _lock:
        d = load()
        x = {"id": f"{time.time_ns()}"[-15:], "text": text, "link": bool(re.fullmatch(r"https?://\S+", text)), "at": time.time()}
        d[side] = (d[side] + [x])[-30:]
        _save(d)
    return x


def _save(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    tmp.replace(FILE)


def _take(side: str, key: str) -> dict | None:
    with _lock:
        d = load()
        hit = next((x for x in d[side] if x["id"] == key), None)
        if hit:
            d[side].remove(hit)
            _save(d)
    return hit


def send(m, text: str) -> str:
    _put("phone", text)
    m.push({"type": "handoff"})
    return "It's on your phone's page." if running() else "It waits for your phone. Phone access is off right now."


def running() -> bool:
    from martin.host import supervise
    return bool(supervise.service_process("martin.remote"))


def devices() -> dict:
    from martin import remote
    try:
        with remote.Store(remote.home_path()).transaction() as d:
            return dict(d["devices"])
    except (OSError, ValueError):
        return {}


def telegram() -> str:
    if not (CONF / "telegram.token").exists():
        return "Not set up. It needs a bot token that only you can get, from @BotFather. Then run: martin telegram setup"
    return "Off" if (CONF / "telegram.disabled").exists() else "On"


def switch(on: bool) -> str:
    from martin import remote
    remote.cli(["start" if on else "stop"])
    if on:
        import os
        import socket
        for _ in range(60):                          # say "on" only when it answers
            with socket.socket() as s:
                s.settimeout(0.5)
                if s.connect_ex(("127.0.0.1", int(os.environ.get("MARTIN_REMOTE_PORT", "47801")))) == 0:
                    break
            time.sleep(0.25)
        else:
            raise ValueError("Phone access didn't start. The reason is in " + str(HOME / ".cache/martin/remote.log"))
    return "Phone access is on, for phones you pair, on your own network. If Windows asks about the firewall, allow private networks only." if on else "Phone access is off."


def _wide(code, to: Path):
    """The code in the middle of a wide white card: a card on screen shows pictures across its whole width and cuts what is taller."""
    from PIL import Image
    code.seek(0)
    q = Image.open(code).convert("L")
    page = Image.new("L", (int(q.height * 2.2), q.height), 255)
    page.paste(q, ((page.width - q.width) // 2, 0))
    page.save(to)


def _put_away(m, art, code, known, every=1.0, lasts=305):
    """A code that was used or has run out is no use on screen: its card goes, and a new phone is greeted by name."""
    from martin import remote
    store, mark, end = remote.Store(remote.home_path()), remote.digest(code), time.monotonic() + lasts
    while time.monotonic() < end:
        time.sleep(every)
        with store.transaction() as d:
            waits, new = mark in d["pairs"], [n for n in d["devices"] if n not in known]
        if not waits:
            if new:
                m.notice("info", "Phone paired", new[-1], ttl=8)
            break
    if (m.artifact or {}).get("id") == art["id"]:
        m.close_artifact()


def pair(m) -> str:
    """The code goes on this screen only; it works once, within five minutes."""
    from martin import artifacts, remote
    if not running():
        switch(True)
    addrs = [a for a in remote.addresses() if a != "127.0.0.1"]
    if not addrs:
        raise ValueError("This PC isn't in a network right now.")
    import os
    port = os.environ.get("MARTIN_REMOTE_PORT", "47801")
    known, code = set(devices()), remote.Store(remote.home_path()).pair_code()
    url = f"https://{addrs[0]}:{port}/#pair=" + code + "&fp=" + remote.fingerprint(remote.home_path())
    blocks = [{"type": "text", "text": "Scan it with the MARTIN app, in the same network. Without the app, the phone's camera opens the web page; it warns about the certificate once, because this PC made it itself. Good for five minutes and one phone."}]
    try:
        import segno
        art = artifacts.new("Pair a phone")
        f = HOME / "Martin/artifacts" / art["id"] / "code.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        drawn = io.BytesIO()
        segno.make(url, error="m").save(drawn, kind="png", scale=8, border=4)
        _wide(drawn, f)
        blocks.insert(0, {"type": "image", "src": f.as_uri(), "caption": ""})
        away = threading.Timer(310, lambda: f.unlink(missing_ok=True))
        away.daemon = True
        away.start()
    except ImportError:
        art = artifacts.new("Pair a phone")
        blocks.insert(0, {"type": "text", "text": url})
    art.update(blocks=blocks, live=False, status="", here=True)
    m.show_artifact(art)
    threading.Thread(target=_put_away, args=(m, art, code, known), daemon=True).start()
    return ""


def summary(m) -> dict:
    """What the phone page shows besides the conversation."""
    jobs = [j for j in list(m.jobs.jobs.values()) if j.status in ("running", "queued", "waiting")][-8:]
    out = [{"title": j.title, "status": getattr(j, "activity", "") or j.status, "here": getattr(j, "one", "") == "phone"} for j in jobs]      # here: the phone can stop it
    try:
        from martin import goals
        out += [{"title": g["title"], "status": g["status"]} for g in goals.load() if g["status"] in ("planning", "running", "checking", "waiting")][:5]
    except Exception:
        pass
    out += [{"title": x["title"], "status": x["status"], "here": True} for x in phonework.under_way()]
    return {"items": load()["phone"][::-1], "tasks": out}


def open_it(m, key: str = "") -> str:
    d = load()["pc"]
    if not d:
        return "Your phone sent nothing new."
    x = _take("pc", key or d[-1]["id"])
    if not x:
        raise ValueError("This row is gone.")
    from martin import host
    if x["link"]:
        host.open_target(x["text"])
        return ""
    host.copy_text(x["text"])
    return "It's on the clipboard."


def intent(m, text):
    t = text.strip().rstrip(".!?")
    if re.fullmatch(r"(?:martin\W+)?(?:please )?open (?:what|the (?:link|text)) (?:from )?my phone(?: sent)?(?: me)?|(?:martin\W+)?(?:please )?open the (?:link|text) from my phone", t, re.I):
        return open_it(m) or "Here it is."
    if re.fullmatch(r"(?:martin\W+)?(?:please )?pair (?:my|a) phone", t, re.I):
        return pair(m) or "Scan this with your phone."
    if (on := phonework.lamp(text)) is not None:
        r = phonework.do(m, "flashlight", {"on": on}, turn=str(time.time()))
        return f"Your phone's flashlight is {'on' if on else 'off'}." if r["ok"] and r["text"].startswith("It is") else r["text"]
    return None


def far() -> bool:
    """A paired phone reaches this PC from anywhere."""
    from martin import remote
    return (remote.home_path() / "remote.outside").exists()


def page(m):
    d, on = load(), running()
    rows = [{"id": "on", "group": "Phone", "glyph": "phone", "title": "Phone access", "text": "For phones you pair. " + ("From anywhere" if far() else "At home only"), "on": on},
            {"id": "pair", "group": "Phone", "glyph": "link", "title": "Pair a phone", "text": "Shows a code to scan", "actions": [{"id": "pair", "label": "Show code"}]}]
    rows += [{"id": "d:" + n, "group": "Phone", "glyph": "phone", "title": n, "text": "Paired", "at": x.get("paired", 0), "actions": [{"id": "revoke", "label": "Remove", "sure": True}]} for n, x in devices().items()]
    rows += [{"id": "g:" + x["id"], "group": "Phone", "glyph": "phone", "title": x["title"], "text": x["status"], "actions": [{"id": "halt", "label": "Stop"}]} for x in phonework.under_way()]
    rows.append({"id": "tg", "group": "Phone", "glyph": "chat", "title": "Telegram", "text": telegram()})
    rows += [{"id": "p:" + x["id"], "group": "From your phone", "glyph": "globe" if x["link"] else "text", "title": x["text"][:120], "text": "", "at": x["at"], "actions": [{"id": "open", "label": "Open" if x["link"] else "Copy"}, {"id": "drop", "label": "Remove"}]} for x in d["pc"][::-1]]
    rows += [{"id": "w:" + x["id"], "group": "Waiting for your phone", "glyph": "globe" if x["link"] else "text", "title": x["text"][:120], "text": "", "at": x["at"], "actions": [{"id": "back", "label": "Take back"}]} for x in d["phone"][::-1]]
    return {"title": "Phone", "glyph": "phone", "text": f"{len(d['pc'])} from your phone" if d["pc"] else "On" if on else "Off", "rows": rows, "ask": "Send a text or a link to your phone"}


def press(m, row, action):
    if row == "on":
        return switch(not running())
    if row == "pair":
        return pair(m)
    kind, _, key = row.partition(":")
    if action == "revoke":
        from martin import remote
        return "" if remote.cli(["revoke", key]) == 0 else "That phone is gone already."
    if action == "open":
        return open_it(m, key)
    if action == "halt":
        phonework.stop(m)
        return ""
    _take("pc" if kind == "p" else "phone", key)
    return ""


def say(m, text):
    return send(m, text)


def call(m, cmd):
    """Also what the paired phone may ask for (remote.command names these and no others)."""
    a, text = cmd.get("action"), str(cmd.get("text", ""))
    if a == "list":
        return summary(m)
    if a == "taken":
        _take("phone", text)
        return summary(m)
    if a == "give":
        x = _put("pc", text)
        m.heartbeat.alert("phone-gave", "From your phone", x["text"][:160], urgency="low", ttl=12)
        return summary(m)
    if a == "pair":
        return {"text": pair(m) or "The code is on the screen."}
    if a == "send":
        return {"text": send(m, text)}
    if a == "hands":
        return phonework.heard(m, cmd)
    if a in ACTS:
        return phonework.call(m, cmd)
    raise ValueError("The phone can't ask for that.")


def _tailscale(*a, wait=25):
    import shutil
    import subprocess
    exe = shutil.which("tailscale") or r"C:\Program Files\Tailscale\tailscale.exe"
    try:
        r = subprocess.run([exe, *a], capture_output=True, stdin=subprocess.DEVNULL, timeout=wait, creationflags=0x08000000 if sys.platform == "win32" else 0)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
    except FileNotFoundError:
        raise ValueError("This needs Tailscale on this PC (tailscale.com), signed in.") from None
    except subprocess.TimeoutExpired as e:           # it waits for a yes on its page
        return 1, ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")


def outside(on: bool) -> str:
    """Tailscale passes the encrypted line on without opening it: the app still trusts this PC's own certificate and nothing else."""
    import os
    from martin import remote
    mark = remote.home_path() / "remote.outside"
    port = int(os.environ.get("MARTIN_REMOTE_PORT", "47801")) + 1
    if not on:
        code, said = _tailscale("funnel", "--tcp=443", "off")
        if code and "not" not in said.lower():
            raise ValueError("Tailscale didn't switch it off, so this PC can still be reached: " + said.strip()[-200:])
        mark.unlink(missing_ok=True)
        return "This PC can't be reached from the internet any more."
    if not running():
        switch(True)
    code, said = _tailscale("funnel", "--bg", "--yes", "--proxy-protocol=1", "--tcp=443", f"tcp://127.0.0.1:{port}")
    if code:
        page = re.search(r"https://login\.tailscale\.com/\S+", said)
        if not page:
            raise ValueError("Tailscale refused: " + said.strip()[-300:])
        import webbrowser
        webbrowser.open(page[0])
        raise ValueError(f"Tailscale wants your yes once. Its page is open in your browser: allow Funnel there, then switch this on again. ({page[0]})")
    name = json.loads(_tailscale("status", "--json")[1])["Self"]["DNSName"].strip(".")
    mark.write_text(f"https://{name}:443", encoding="utf-8")
    return "Paired phones reach this PC from anywhere now. The app learns the address the next time it is connected at home."


def cli(rest):
    from martin import abilities
    act, rest = (rest[0] if rest else "list"), list(rest[1:])
    if act in ACTS:
        return phonework.cli(act, rest)
    if act in ("on", "off"):
        print(switch(act == "on"))
    elif act == "outside" and rest in (["on"], ["off"]):
        try:
            print(outside(rest == ["on"]))
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
    elif act == "pair":
        return abilities.ask_cli("phone", action="pair")
    elif act == "send" and rest:
        return abilities.ask_cli("phone", action="send", text=" ".join(rest))
    elif act == "list":
        d = load()
        print("\n".join([f"for the phone: {x['text']}" for x in d["phone"]] + [f"from the phone: {x['text']}" for x in d["pc"]]) or "Nothing waits.")
    else:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    return 0
