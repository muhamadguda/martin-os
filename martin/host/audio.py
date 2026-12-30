"""Playing and recording raw sound, as something that looks like the pw-play / pw-record process it was.

Windows has no such programs, so `Player` and `Recorder` run a PortAudio stream inside the daemon and answer
to the parts of Popen the callers use: `stdin.write/close`, `stdout.read`, `poll`, `wait`, `kill`. They sit on
the "Sound Mapper" device, which converts any sample rate and follows the default the user picks in Windows.
"""

from __future__ import annotations

import subprocess
import threading

from martin.host import WINDOWS

RAW = ("--raw", "--channels", "1", "--format", "s16")


def play_stream(rate: int, target: list[str] = ()):
    """A sink for 16-bit mono sound: write to `.stdin`, close it, `.wait()` until it has been heard."""
    if WINDOWS:
        return Player(rate)
    return subprocess.Popen(["pw-play", *target, *RAW, "--rate", str(rate), "-"],
                            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=None)


def record_stream(rate: int, target: list[str] = ()):
    """The microphone as 16-bit mono sound on `.stdout`."""
    if WINDOWS:
        return Recorder(rate)
    return subprocess.Popen(["pw-record", *target, *RAW, "--rate", str(rate), "-"],
                            stdout=subprocess.PIPE, stderr=None)


def play_file(path, volume: float = 1.0, target: list[str] = ()):
    """A short sound, without waiting for it."""
    if WINDOWS:
        threading.Thread(target=_play_file, args=(str(path), volume), daemon=True).start()
        return
    subprocess.Popen(["pw-play", *target, "--volume", str(volume), str(path)],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _play_file(path: str, volume: float):
    try:
        import soundfile
        sound, rate = soundfile.read(path, dtype="float32", always_2d=True)
        p = Player(rate)
        p.stdin.write((sound.mean(axis=1) * volume * 32767).astype("int16").tobytes())
        p.stdin.close()
        p.wait()
    except (BrokenPipeError, RuntimeError, OSError) as e:       # a cue nobody hears is no reason to stop
        print("sound:", repr(e), flush=True)


def _mapper(kind: str):
    """The device that stands for "whatever is the default now" (kind: input or output)."""
    import sounddevice as sd
    for i, d in enumerate(sd.query_devices()):
        if "Sound Mapper" in d["name"] and d[f"max_{kind}_channels"]:
            return i
    return None


class _Stream:
    def __init__(self):
        self.returncode = None
        self.cond = threading.Condition()
        self.buf = bytearray()
        self.stream = None

    def poll(self):
        return self.returncode

    def _end(self, code: int):
        """Once: the stream is done with, whoever noticed first."""
        with self.cond:
            if self.returncode is not None:
                return
            self.returncode = code
            self.buf.clear()
            self.cond.notify_all()
        if self.stream:                             # not under the lock: closing waits for the callback
            try:
                self.stream.close()
            except Exception as e:
                print("sound:", repr(e), flush=True)

    def kill(self):
        self._end(-9)


class Player(_Stream):
    def __init__(self, rate: int):
        super().__init__()
        self.stdin = self
        self.closed = False
        self.idle = 0                               # empty blocks played after the end
        try:
            import sounddevice as sd
            self.stream = sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16", device=_mapper("output"),
                                             latency="low", callback=self._fill)
            self.stream.start()
        except Exception as e:                      # no speakers: behaves like a player that quit
            print("sound: can't play:", repr(e), flush=True)
            self._end(1)

    def _fill(self, out, frames, _time, _status):
        with self.cond:
            n = min(len(out), len(self.buf))
            out[:n] = self.buf[:n]
            del self.buf[:n]
            if n < len(out):
                out[n:] = bytes(len(out) - n)
                if self.closed:
                    self.idle += 1                  # let the last real block leave the driver
                    self.cond.notify_all()

    def write(self, data: bytes):
        with self.cond:
            if self.returncode is not None or self.closed:
                raise BrokenPipeError("the sound stream has ended")
            self.buf += data

    def flush(self):
        pass

    def close(self):
        with self.cond:
            self.closed = True

    def wait(self, timeout: float | None = None):
        with self.cond:
            self.cond.wait_for(lambda: self.returncode is not None or self.idle >= 3, timeout or 600)
        self._end(0)
        return self.returncode


class Recorder(_Stream):
    SILENT = 5.0                                    # a live mic sends something many times a second

    def __init__(self, rate: int):
        super().__init__()
        self.stdout = self
        try:
            import sounddevice as sd
            self.stream = sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", device=_mapper("input"),
                                            blocksize=512, callback=self._take)
            self.stream.start()
        except Exception as e:
            print("sound: can't record:", repr(e), flush=True)
            self._end(1)

    def _take(self, data, _frames, _time, _status):
        with self.cond:
            self.buf += bytes(data)
            if len(self.buf) > 32000 * 20:          # nobody reads: keep the newest seconds
                del self.buf[:-32000 * 5]
            self.cond.notify_all()

    def read(self, n: int) -> bytes:
        """`n` bytes, or nothing once the microphone is gone (unplugged devices just go quiet)."""
        with self.cond:
            ok = self.cond.wait_for(lambda: self.returncode is not None or len(self.buf) >= n, self.SILENT)
            if ok and self.returncode is None:
                data = bytes(self.buf[:n])
                del self.buf[:n]
                return data
        self._end(1)
        return b""
