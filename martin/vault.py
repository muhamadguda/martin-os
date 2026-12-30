"""Passwords MARTIN can use without seeing them.

  martin vault add "<name>" <site.com> [<user name>]    you type the password into a window of its own
  martin vault new "<name>" <site.com> [<user name>]    a strong new one, made and kept without being shown
  martin vault fill "<name>"                            into the sign-in page that is open in MARTIN's browser; asks you each time
  martin vault list | rm "<name>" | lock

Everything is encrypted with your passphrase (scrypt) and once more by Windows for your account. The passphrase is asked for in a
window of its own and good for fifteen minutes, in the memory of MARTIN's service only. A password is filled in only on the site it
belongs to, over https, into a password field. No command shows one: to see it or copy it, use Copy in mission control.
Your Windows password does not belong in here.
"""
from __future__ import annotations

import base64
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

from martin import store

FILE = Path.home() / ".config/martin/vault.json"
OPEN_FOR = 15 * 60
_key: dict = {}


# ---- small windows and Windows' own store -----------------------------------------------------------------------------------
def window(title: str, text: str, secret: bool = True, twice: bool = False) -> str:
    """The user types into a process of its own; what they typed comes back through a pipe and is never written down."""
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", "-m", "martin.vault", "window", title, text, "1" if secret else "", "1" if twice else ""], capture_output=True, text=True, encoding="utf-8", timeout=900, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        raise ValueError("Nothing was typed in.") from None
    if r.returncode:
        raise ValueError("Nothing was typed in.")
    return r.stdout.rstrip("\r\n")


def _window(title, text, secret, twice):
    import tkinter as tk
    root = tk.Tk()
    root.title(f"MARTIN: {title}")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    root.configure(padx=22, pady=18, bg="#222328")
    look = dict(bg="#222328", fg="#f1f1f3", font=("Segoe UI", 11))
    tk.Label(root, text=text, wraplength=380, justify="left", **look).pack(anchor="w", pady=(0, 10))
    fields = []
    for _ in range(2 if twice else 1):
        e = tk.Entry(root, width=42, show="•" if secret else "", font=("Segoe UI", 12), relief="flat", bg="#33353c", fg="#f1f1f3", insertbackground="#f1f1f3")
        e.pack(ipady=6, pady=4)
        fields.append(e)
    note = tk.Label(root, text="Again, to be sure" if twice else "", **{**look, "fg": "#a0a3aa", "font": ("Segoe UI", 9)})
    note.pack(anchor="w")
    got = []

    def done(_=None):
        v = [e.get() for e in fields]
        if not v[0] or len(set(v)) > 1:
            note.config(text="They aren't the same." if v[0] else "Type something, or close this window.")
            return
        got.append(v[0])
        root.destroy()
    root.bind("<Return>", done)
    root.bind("<Escape>", lambda _: root.destroy())
    tk.Button(root, text="OK", command=done, relief="flat", bg="#79a8ff", fg="#0e1726", font=("Segoe UI", 10, "bold"), padx=18, pady=5).pack(anchor="e", pady=(8, 0))
    root.after(100, lambda: (root.focus_force(), fields[0].focus_set()))
    root.mainloop()
    if not got:
        return 1
    sys.stdout.write(got[0])
    return 0


def _guard(data: bytes) -> bytes:
    import win32crypt
    return win32crypt.CryptProtectData(data, "MARTIN", None, None, None, 0)


def _unguard(data: bytes) -> bytes:
    import win32crypt
    return win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]


def keyring_set(name: str, value: str):
    """For a feature's own token (your home): encrypted by Windows for this account."""
    f = FILE.with_name(f"{name}.key")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(_guard(value.encode()))


def keyring_get(name: str) -> str:
    f = FILE.with_name(f"{name}.key")
    if not f.exists():
        raise ValueError(f"The key for {name} is missing.")
    return _unguard(f.read_bytes()).decode()


# ---- the vault ---------------------------------------------------------------------------------------------------------------
def load() -> dict:
    return {"salt": "", "check": "", "items": [], **store.load(FILE, {})}


def derive(phrase: str, salt: bytes):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Fernet(base64.urlsafe_b64encode(Scrypt(salt=salt, length=32, n=2 ** 16, r=8, p=1).derive(phrase.encode())))


def box():
    """The open vault. Asks for the passphrase when it is locked; only MARTIN's service holds it."""
    from cryptography.fernet import InvalidToken
    if _key and time.time() < _key["until"]:
        return _key["box"]
    _key.clear()
    d = load()
    if not d["salt"]:
        phrase = window("Your vault", "Choose a passphrase for your vault. Nobody can bring it back if you forget it. Not your Windows password.", twice=True)
        if len(phrase) < 10:
            raise ValueError("At least ten characters, please. Three or four words are easy to remember.")
        salt = os.urandom(16)
        b = derive(phrase, salt)
        d.update(salt=salt.hex(), check=b.encrypt(b"ok").decode())
        store.save(FILE, d)
    else:
        if time.time() < d.get("wait", 0):
            raise ValueError("Too many wrong tries. Wait a minute.")
        b = derive(window("Your vault", "Your vault's passphrase"), bytes.fromhex(d["salt"]))
        try:
            b.decrypt(d["check"].encode())
        except InvalidToken:
            bad = d.get("bad", 0) + 1
            store.save(FILE, {**d, "bad": bad, "wait": time.time() + 60 if bad % 3 == 0 else 0})
            raise ValueError("That isn't the passphrase.")
        if d.get("bad"):
            store.save(FILE, {**d, "bad": 0, "wait": 0})
    _key.update(box=b, until=time.time() + OPEN_FOR)
    return b


def site_of(text: str) -> str:
    """The bare host: https://www.example.com/login becomes example.com"""
    h = re.sub(r"^[a-z]+://", "", text.strip().lower()).split("/")[0].split("@")[-1].split(":")[0].removeprefix("www.")
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h):
        raise ValueError("Which site is it for? Like example.com")
    return h


def belongs(host: str, site: str) -> bool:
    return host == site or host.endswith("." + site)


def strong(n: int = 20) -> str:
    sets = ("abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "-_.!#%+=")
    while True:
        p = "".join(secrets.choice("".join(sets)) for _ in range(n))
        if all(any(c in s for c in p) for s in sets):
            return p


def add(name: str, site: str, user: str = "", new: bool = False) -> str:
    name, site = " ".join(name.split())[:60], site_of(site)
    b = box()
    pw = strong() if new else window(name, f"The password for {name} at {site}" + (f", {user}" if user else ""))
    d = load()
    if any(x["title"].lower() == name.lower() for x in d["items"]):
        raise ValueError(f"There is a {name} already. Remove it first, or use another name.")
    d["items"].append({"id": store.new_id(), "title": name, "site": site, "user": user, "secret": base64.b64encode(_guard(b.encrypt(pw.encode()))).decode(), "at": time.time(), "used": 0})
    store.save(FILE, d)
    return f"{name} is kept, for {site} only."


def _open(x) -> str:
    return box().decrypt(_unguard(base64.b64decode(x["secret"]))).decode()


def fill(m, name: str) -> str:
    """Runs in MARTIN's service. The browser checks the site and the field again, on its own thread, at the moment of filling."""
    d = load()
    x = store.pick(d["items"], name)
    if not m.confirm(f"sign in with your saved password “{x['title']}” on {x['site']}"):
        raise ValueError("The user said no. Leave it.")
    ok, said = m.browser.sign_in(x["site"], x["user"], _open(x))
    m.log({"event": "vault", "what": "fill", "name": x["title"], "ok": ok})
    if not ok:
        raise ValueError(said)
    x["used"] = time.time()
    store.save(FILE, d)
    return said


def copy(m, key: str) -> str:
    """The user pressed Copy. Kept out of the clipboard history, and gone after half a minute."""
    x = next(x for x in load()["items"] if x["id"] == key)
    pw = _open(x)
    import win32clipboard as c
    c.OpenClipboard()
    try:
        c.EmptyClipboard()
        c.SetClipboardText(pw, 13)
        for fmt in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory", "CanUploadToCloudClipboard"):
            c.SetClipboardData(c.RegisterClipboardFormat(fmt), b"\0\0\0\0")
    finally:
        c.CloseClipboard()
    seq = c.GetClipboardSequenceNumber()

    def clear():
        if c.GetClipboardSequenceNumber() == seq:
            c.OpenClipboard()
            c.EmptyClipboard()
            c.CloseClipboard()
    threading.Timer(30, clear).start()
    m.log({"event": "vault", "what": "copy", "name": x["title"], "ok": True})
    return "Copied for 30 seconds."


def remove(name: str) -> str:
    d = load()
    x = store.pick(d["items"], name)
    d["items"].remove(x)
    store.save(FILE, d)
    return f"{x['title']} is removed."


def page(m):
    d, open_ = load(), bool(_key) and time.time() < _key["until"]
    rows = [{"id": "lock", "group": "Vault", "glyph": "key", "title": "Open" if open_ else "Locked", "text": f"Locks by itself in {max(1, int((_key['until'] - time.time()) / 60))} min" if open_ else "It asks for your passphrase when it is needed", "actions": [{"id": "lock", "label": "Lock"}] if open_ else []}]
    rows += [{"id": x["id"], "group": "Kept", "glyph": "key", "title": x["title"], "text": x["site"] + (f" · {x['user']}" if x["user"] else ""), "at": x["used"], "actions": [{"id": "copy", "label": "Copy"}, {"id": "rm", "label": "Remove", "sure": True}]} for x in sorted(d["items"], key=lambda x: x["title"].lower())]
    return {"title": "Passwords", "glyph": "key", "text": f"{len(d['items'])} kept" if d["items"] else "", "rows": rows, "ask": "Add one: name, site.com, user name"}


def press(m, row, action):
    from martin import care
    if action == "lock":
        _key.clear()
        return "Locked."
    if action == "rm":
        d = load()
        store.save(FILE, {**d, "items": [x for x in d["items"] if x["id"] != row]})
        return ""
    return care._behind(m, "Opening your vault", lambda: copy(m, row)) if not (_key and time.time() < _key["until"]) else copy(m, row)


def say(m, text):
    from martin import care
    parts = [p.strip() for p in text.split(",")]
    if len(parts) < 2:
        raise ValueError("Write it like this: Shop, example.com, lena@example.com")
    return care._behind(m, f"Adding {parts[0]}", lambda: add(parts[0], parts[1], parts[2] if len(parts) > 2 else ""))


def call(m, cmd):
    a, name = cmd.get("action"), str(cmd.get("text", ""))
    if a == "fill":
        return {"text": fill(m, name)}
    if a in ("add", "new"):
        return {"text": add(name, str(cmd.get("site", "")), str(cmd.get("user", "")), a == "new")}
    if a == "lock":
        _key.clear()
        return {"text": "Locked."}
    raise ValueError("There is add, new, fill and lock.")


@store.run
def cli(rest):
    from martin import abilities
    a = rest[0] if rest else "list"
    if a in ("add", "new") and len(rest) > 2:
        return abilities.ask_cli("vault", timeout=320, action=a, text=rest[1], site=rest[2], user=" ".join(rest[3:]))
    if a in ("fill", "lock"):
        return abilities.ask_cli("vault", timeout=320, action=a, text=" ".join(rest[1:]))
    if a == "list":
        return print("\n".join(f"{x['title']}: {x['site']} {x['user']}" for x in load()["items"]) or "The vault is empty.")
    if a == "rm":
        return print(remove(" ".join(rest[1:])))
    print(__doc__.strip())
    return 2


if __name__ == "__main__" and sys.argv[1:2] == ["window"]:
    sys.exit(_window(*sys.argv[2:6]))
