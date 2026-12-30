"""What MARTIN still needs from you, one thing after another, and what each is for.

  martin setup           the list, with what is done
  martin setup show      the same in mission control
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from martin import store

HOME = Path.home()
STATE = HOME / ".local/share/martin"
SKIPPED = STATE / "setup.json"


def steps(m=None) -> list[dict]:
    """[{id, group, title, text, done, action?}] — looks at files only, so it costs nothing."""
    from martin import backup, parts, remote, smarthome, vault

    def part(name, title, group):
        p = parts.PARTS[name]
        return {"id": "part:" + name, "group": group, "title": title, "text": f"{p['for'].capitalize()}. {p['mb']} MB from {p['from']}", "done": parts.here(name), "action": "Download", "sure": True}
    claude = shutil.which("claude") or (HOME / ".local/bin/claude.exe").exists()
    signed = (HOME / ".claude/.credentials.json").exists() or sys.platform == "darwin"
    rows = [
        {"id": "brain", "group": "First", "title": "Claude Code, signed in", "text": "His brain. Run “claude” once in a terminal and sign in", "done": bool(claude and signed)},
        {"id": "hear", "group": "First", "title": "Hearing and speaking", "text": "The models for your voice and his. 770 MB from Hugging Face, GitHub and alphacephei.com", "done": (STATE / "asr/parakeet-tdt-0.6b-v2/encoder-model.int8.onnx").exists(), "action": "Download", "sure": True},
        {"id": "mic", "group": "First", "title": "Your microphone", "text": "Half a minute: a quiet moment, “Hey Martin” three times, and claps. Then he hears you from further away", "done": (HOME / ".config/martin/calibration.json").exists(), "action": "Start"},
        part("obsidian", "Obsidian", "Memory"), part("recall", "Search by meaning", "Memory"),
        {"id": "backup", "group": "Safety", "title": "A place for backups", "text": "martin backup to \"<drive or folder>\": your files and his memory, encrypted", "done": bool(backup.load().get("to"))},
        {"id": "vault", "group": "Safety", "title": "Your vault", "text": "Passwords he can use without seeing them. Add the first one under Passwords", "done": vault.FILE.exists()},
        part("voice", "Knowing your voice", "Voice"), part("arabic", "Egyptian Arabic", "Voice"), part("local", "A small brain for offline", "More"),
        {"id": "phone", "group": "More", "title": "Your phone", "text": "martin phone pair: show the code to your phone's camera. Nothing to install", "done": (remote.home_path() / "remote.json").exists()},
        {"id": "home", "group": "More", "title": "Your home", "text": "Lights and heating through your own Home Assistant", "done": smarthome.FILE.exists()},
    ]
    skipped = store.load(SKIPPED, [])
    return [r for r in rows if r["done"] or r["id"] not in skipped]


def page(m):
    rows = steps(m)
    left = [r for r in rows if not r["done"]]
    if not left:
        return {"title": "Setup", "glyph": "check", "text": "All done", "rows": [], "empty": "Nothing is left to set up"}
    shown = [{"id": r["id"], "group": r["group"], "glyph": "download" if r.get("action") else "info" if r["id"] == "mic" else "edit", "title": r["title"], "text": r["text"], "actions": ([{"id": "go", "label": r["action"], "sure": bool(r.get("sure"))}] if r.get("action") else []) + [{"id": "skip", "label": "Not needed"}]} for r in left]
    return {"title": "Setup", "glyph": "check", "text": f"{len(rows) - len(left)} of {len(rows)} done", "rows": shown + [{"id": r["id"], "group": "Done", "glyph": "check", "title": r["title"], "text": "", "actions": []} for r in rows if r["done"]]}


def press(m, row, action):
    if action == "skip":
        store.save(SKIPPED, list(dict.fromkeys(store.load(SKIPPED, []) + [row])))
        return ""
    from martin import care, parts
    if row == "mic":
        import subprocess
        subprocess.Popen(["cmd.exe", "/k", sys.executable, "-X", "utf8", "-m", "martin.cli", "calibrate"], cwd=Path(__file__).resolve().parents[1], creationflags=0x10)   # a window of its own
        return "It goes on in the window that just opened."
    if row == "hear":
        import subprocess

        def go():
            r = subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).resolve().parents[1] / "tools/install_windows.py"), "--speech"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
            if r.returncode:
                raise ValueError((r.stderr.strip().splitlines() or ["The download stopped."])[-1])
            return "I can hear and speak after my next start."
        return care._behind(m, "Downloading my voice", go)
    name = row.removeprefix("part:")
    return care._behind(m, f"Downloading {parts.PARTS[name]['mb']} MB", lambda: parts.get(name))


def intent(m, text):
    import re
    if re.fullmatch(r"(?:martin\W+)?(?:open |show |start )?(?:the |your )?set ?up", text.strip().rstrip(".!?"), re.I):
        return call(m, {})["text"]
    return None


def call(m, cmd):
    m.push({"type": "open_page", "page": "setup"})
    left = sum(not r["done"] for r in steps(m))
    return {"text": f"{left} things are left. They are in mission control, under More." if left else "Everything is set up."}


@store.run
def cli(rest):
    if rest[:1] == ["show"]:
        from martin import abilities
        return abilities.ask_cli("setup")
    for r in steps():
        print(f"{'✓' if r['done'] else ' '} {r['title']:<26} {'' if r['done'] else r['text']}")
