"""Sound from phones and messengers into what the ears take, and back: with ffmpeg where it is installed, else with PyAV, which brings
its own copy of the same decoders. Either way in a process of its own: the bytes come from outside, and it can be ended when it hangs.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys

QUIET = {"creationflags": 0x08000000} if sys.platform == "win32" else {}


def ready() -> bool:
    return bool(shutil.which("ffmpeg") or importlib.util.find_spec("av"))


def decode(data: bytes, seconds: int, kind: str = "", timeout: float = 40) -> bytes:
    """16 kHz mono PCM16, at most so many seconds. kind: only this container is accepted ("matroska" for WebM)."""
    if shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe", *(["-f", kind] if kind else []), "-i", "pipe:0", "-t", str(seconds), "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"]
    else:
        cmd = [sys.executable, "-m", "martin.codec", "decode", str(seconds), kind]
    r = subprocess.run(cmd, input=data, capture_output=True, timeout=timeout, **QUIET)
    if r.returncode or not r.stdout:
        raise ValueError("couldn't decode that audio")
    return r.stdout


def opus(wav: str, ogg: str):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", wav, "-c:a", "libopus", "-b:a", "32k", ogg] if shutil.which("ffmpeg") else [sys.executable, "-m", "martin.codec", "opus", wav, ogg]
    subprocess.run(cmd, check=True, timeout=40, capture_output=True, **QUIET)


def _decode(seconds: int, kind: str):
    import io

    import av
    left = seconds * 16000
    with av.open(io.BytesIO(sys.stdin.buffer.read()), format=kind or None) as box:
        to = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in [*box.decode(audio=0), None]:
            for f in to.resample(frame):
                x = f.to_ndarray().ravel()[:left]
                left -= len(x)
                sys.stdout.buffer.write(x.tobytes())
            if left <= 0:
                return


def _opus(wav: str, ogg: str):
    import av
    with av.open(wav) as a, av.open(ogg, "w", format="ogg") as b:
        s = b.add_stream("libopus", rate=48000, layout="mono", bit_rate=32000)
        to = av.AudioResampler(format=s.format, layout="mono", rate=48000, frame_size=960)
        for frame in [*a.decode(audio=0), None]:
            for f in to.resample(frame):
                b.mux(s.encode(f))
        b.mux(s.encode(None))


if __name__ == "__main__":
    _decode(int(sys.argv[2]), sys.argv[3]) if sys.argv[1] == "decode" else _opus(*sys.argv[2:4])
