"""The small brain on this PC: answers without the internet and without using your Claude limit.

  martin local                 is it there, and what it has done
  martin local ask "<text>"    ask it something
  martin local get             download it (asks first; about 1.4 GB in all)

A small open model (Qwen3 1.7B) run by llama.cpp on the processor. It is for small things: a short question while you are
offline or the limit is used up, a summary, a label, a rewrite. It has no tools and can't look anything up, and says so.
An Ollama that is already installed is used instead when it has a model. The server starts when needed and stops after ten
quiet minutes. Everything stays on this PC.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path.home() / ".local/share/martin/local"
PORT = 47811
IDLE = 600
SYSTEM = ("You are MARTIN's small local brain. You run on the user's own PC without internet, files or tools. Answer in one to three short, "
          "plain sentences. If the question needs the internet, the user's files or an action on the PC, say in one sentence that you can't do "
          "that right now. Never invent facts, news, prices or things you did.")
_proc: subprocess.Popen | None = None
_used = 0.0
_lock = threading.Lock()


def server() -> Path | None:
    import shutil
    found = shutil.which("llama-server")
    if found or os.name != "nt":
        return Path(found) if found else None
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"       # a running program's PATH is older than the install
    return next(iter(sorted(packages.glob("ggml.llamacpp*/**/llama-server.exe"))), None)


def _plain(exe: Path) -> Path:
    """The same server without its graphics part, which hangs forever on old Intel drivers; he only uses the processor."""
    import shutil
    if not (exe.parent / "ggml-vulkan.dll").exists():
        return exe
    here = ROOT / "bin" / exe.name
    if not here.exists() or here.stat().st_mtime != exe.stat().st_mtime:
        here.parent.mkdir(parents=True, exist_ok=True)
        for f in [*exe.parent.glob("*.dll"), *exe.parent.glob("llama-server*.exe"), *exe.parent.glob("LICENSE*")]:
            if f.name not in ("ggml-vulkan.dll", "ggml-rpc.dll", exe.name):
                shutil.copy2(f, here.parent / f.name)
        shutil.copy2(exe, here)                      # last, so that a copy that was cut short is made again
    return here


def model() -> Path | None:
    return next(iter(sorted((ROOT / "models").glob("*.gguf"))), None)


def _get(url, body=None, timeout=5):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _ollama() -> str:
    try:
        names = [x["name"] for x in _get("http://127.0.0.1:11434/api/tags", timeout=0.4).get("models", []) if "embed" not in x["name"]]
        return min(names, key=len) if names else ""
    except (OSError, ValueError, KeyError):
        return ""


def available() -> bool:
    return bool(server() and model()) or bool(_ollama())


def _start() -> bool:
    global _proc
    if _proc and _proc.poll() is None:
        return True
    exe, gguf = server(), model()
    if not exe or not gguf:
        return False
    from martin import host
    exe = _plain(exe)
    threads = max(1, (os.cpu_count() or 2) // 2)
    _proc = subprocess.Popen([str(exe), "-m", str(gguf), "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-t", str(threads), "-dev", "none"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=host.LOW_PRIORITY | host.NO_WINDOW)
    end = time.monotonic() + 60
    while time.monotonic() < end and _proc.poll() is None:
        try:
            if _get(f"http://127.0.0.1:{PORT}/health", timeout=1).get("status") == "ok":
                return True
        except (OSError, ValueError):
            pass
        time.sleep(0.3)
    stop()
    return False


def stop():
    global _proc
    if _proc and _proc.poll() is None:
        _proc.kill()
        _proc.wait()
    _proc = None


def ask(text: str, system: str = SYSTEM, most: int = 220, timeout: float = 120) -> str | None:
    """Its answer, or None when it isn't there or didn't manage."""
    global _used
    with _lock:
        name, base = "local", f"http://127.0.0.1:{PORT}"
        if not (server() and model()):
            name, base = _ollama(), "http://127.0.0.1:11434"
            if not name:
                return None
        elif not _start():
            return None
        _used = time.monotonic()
        try:
            r = _get(base + "/v1/chat/completions", {"model": name, "max_tokens": most, "temperature": 0.3, "messages": [
                {"role": "system", "content": system}, {"role": "user", "content": text[-6000:] + "\n/no_think"}]}, timeout)
            said = r["choices"][0]["message"]["content"]
        except (OSError, ValueError, KeyError, IndexError):
            return None
        finally:
            _used = time.monotonic()
        return re.sub(r"<think>.*?(</think>|$)", "", said, flags=re.S).strip() or None


def stand_in(text: str) -> str | None:
    """For the daemon, when no big brain can be reached."""
    said = ask(text) if available() else None
    return f"{said} (From my small brain on this PC, so take it as a rough answer.)" if said else None


def tick(m):
    if _proc and _lock.acquire(blocking=False):
        try:
            if time.monotonic() - _used > IDLE:
                stop()
        finally:
            _lock.release()


def call(m, cmd):
    text = str(cmd.get("text", "")).strip()
    if not text:
        raise ValueError("Ask it something.")
    said = ask(text)
    if not said:
        raise ValueError("The small brain isn't on this PC yet: `martin local get`." if not available() else "The small brain didn't manage that.")
    m.log({"event": "local", "chars": len(said)})
    return said


def cli(rest):
    from martin import abilities
    if rest[:1] == ["ask"] and len(rest) > 1:
        return abilities.ask_cli("local", 150, text=" ".join(rest[1:]))
    if rest[:1] == ["get"]:
        from martin import parts
        return parts.cli(["get", "local"])
    print(f"Server: {server() or 'not here'}\nModel: {model() or _ollama() or 'not here'}")
    if not available():
        print("Get it with: martin local get")
    return 0
