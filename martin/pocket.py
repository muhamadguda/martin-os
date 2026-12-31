"""Voices of Kyutai's Pocket TTS (100M parameters, on the processor), as a small program of their own beside MARTIN.

It needs PyTorch, which MARTIN himself doesn't, so it has an environment of its own next to his (…/martin/pocket) and
talks through a pipe: a line of JSON goes in, pieces of 16-bit sound come out while the rest is still being made.
The model and the voices come from huggingface.co/kyutai (CC BY 4.0) once, with `martin voice set marius`; after that nothing goes online.

  python pocket.py get <voice> | say <voice> [0.3 to 0.8]      what runs in that environment; more is livelier
"""
import json
import os
import queue
import struct
import subprocess
import sys
import threading
from pathlib import Path

PACKAGES = ("pocket-tts==4.0.1", "tokenizers==0.23.3")      # tokenizers 1.0 lost a call that Pocket TTS 4.0.1 makes
ENV = Path(sys.prefix).parent / "pocket"
VOICES = {
    "marius": ("Marius", "Natural male"),
    "javert": ("Javert", "Natural male · slower"),
    "michael": ("Michael", "Natural male · quicker"),
    "alba": ("Alba", "Natural female · casual"),
    "anna": ("Anna", "Natural female"),
}


def python() -> Path:
    return ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ready(voice: str) -> bool:
    return python().exists() and (ENV / "voices" / voice).exists()


def _env(online: bool) -> dict:
    return {**os.environ, "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONUTF8": "1", "HF_HUB_OFFLINE": "" if online else "1"}


def get(voice: str, progress=print):
    if not python().exists():
        progress("setting up the voice engine, about 1 GB…")
        subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    if not (ENV / "installed").exists():
        subprocess.run([str(python()), "-m", "pip", "install", "-q", "--disable-pip-version-check", *PACKAGES], check=True)
        (ENV / "installed").touch()
    progress(f"getting {voice}…")
    subprocess.run([str(python()), str(Path(__file__)), "get", voice], check=True, env=_env(True), stderr=subprocess.DEVNULL)
    (ENV / "voices").mkdir(exist_ok=True)
    (ENV / "voices" / voice).touch()


class Speaker:
    """MARTIN's end of the pipe. A sentence asked for early is made early, so there is no gap before it."""

    def __init__(self, voice: str, lively: float = 0.3, cmd=None):
        self.rate, self.up, self.gone = 24000, threading.Event(), False
        self._n, self._out, self._early = 0, {}, {}
        self._lock = threading.Lock()
        self._p = subprocess.Popen(cmd or [str(python()), str(Path(__file__)), "say", voice, str(lively)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, env=_env(False), creationflags=0x08000000 if os.name == "nt" else 0)
        threading.Thread(target=self._hear, daemon=True, name="pocket").start()

    def _hear(self):
        try:
            while head := self._p.stdout.read(8):
                n, size = struct.unpack("<II", head)
                data = self._p.stdout.read(size)
                if n == 0:
                    self.rate = json.loads(data)["rate"]
                    self.up.set()
                elif q := self._out.get(n):
                    q.put(data or None)
        except (OSError, ValueError, struct.error):
            pass
        self.gone = True
        self.up.clear()
        for q in list(self._out.values()):
            q.put(None)

    def _tell(self, **k):
        with self._lock:
            self._p.stdin.write((json.dumps(k) + "\n").encode())
            self._p.stdin.flush()

    def early(self, text: str):
        if text not in self._early and self.up.is_set():
            self._n += 1
            self._out[self._n] = queue.Queue()
            self._early[text] = self._n
            try:
                self._tell(id=self._n, say=text)
            except OSError:
                self._out[self._n].put(None)

    def say(self, text: str):
        """The pieces of it, as bytes, while they are made."""
        if self._early and text not in self._early:      # left from an answer that was cut off: don't wait behind it
            self.stop()
        self.early(text)
        n = self._early.pop(text, None)
        q = self._out.get(n)
        try:
            while q and (data := q.get(timeout=30)):
                yield data
        except queue.Empty:                          # stuck: the next sentence is spoken by the spare voice
            self.close()
        finally:
            self._out.pop(n, None)

    def stop(self):
        """Nothing of what was asked for is wanted any more."""
        self._early.clear()
        for n in list(self._out):
            if q := self._out.get(n):
                q.put(None)
        if self.up.is_set():
            try:
                self._tell(stop=self._n)
            except OSError:
                pass

    def close(self):
        self.up.clear()
        try:
            self._p.stdin.close()                    # it ends when nobody is there to talk to
        except OSError:
            pass
        try:
            self._p.wait(3)
        except subprocess.TimeoutExpired:
            self._p.kill()


def main(act: str, voice: str, lively: str = "0.3"):
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                                    # whatever a library prints must not end up in the sound
    if os.name == "nt":
        import msvcrt
        msvcrt.setmode(out.fileno(), os.O_BINARY)
    import numpy as np
    from pocket_tts import TTSModel
    model = TTSModel.load_model(language="english", temp=float(lively))
    state = model.get_state_for_audio_prompt(voice)
    if act == "get":
        return
    todo, stop, upto = queue.Queue(), threading.Event(), [0]

    def send(n, data=b""):
        out.write(struct.pack("<II", n, len(data)) + data)
        out.flush()

    def listen():
        for line in sys.stdin.buffer:
            x = json.loads(line)
            if "stop" in x:
                upto[0] = x["stop"]
                stop.set()
            else:
                todo.put(x)
        os._exit(0)
    for _ in model.generate_audio_stream(state, "Hello."):      # the first one is slow, so nobody has to hear it
        pass
    threading.Thread(target=listen, daemon=True).start()
    send(0, json.dumps({"rate": model.sample_rate}).encode())
    while True:
        x = todo.get()
        stop.clear()
        if x["id"] > upto[0]:
            try:
                for piece in model.generate_audio_stream(state, x["say"], stop=stop):
                    if x["id"] <= upto[0]:
                        break
                    send(x["id"], (np.clip(piece.numpy(), -1, 1) * 32767).astype(np.int16).tobytes())
            except ValueError:                       # nothing in it that can be said
                pass
        send(x["id"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
