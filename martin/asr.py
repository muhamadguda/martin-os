"""Speech-to-text, loaded once and kept in memory.

Prefers NVIDIA Parakeet TDT 0.6B v2 (int8 ONNX): non-autoregressive, so it costs
roughly the length of what you said, and it is markedly more accurate than
Whisper base. Falls back to whisper.cpp with voxtype's base.en model until the
Parakeet files are present, and switches over automatically when they appear.
"""

import os
import threading
import time
from pathlib import Path

import numpy as np

HOME = Path.home()
PARAKEET = HOME / ".local/share/martin/asr/parakeet-tdt-0.6b-v2"
PARAKEET_FILES = {"encoder-model.int8.onnx": 652_000_000, "decoder_joint-model.int8.onnx": 8_000_000,
                  "nemo128.onnx": 100_000, "vocab.txt": 1_000, "config.json": 10}
WHISPER = HOME / ".local/share/voxtype/models/ggml-base.en.bin"


def parakeet_ready() -> bool:
    return all((PARAKEET / f).exists() and (PARAKEET / f).stat().st_size >= n for f, n in PARAKEET_FILES.items())


class ASR:
    def __init__(self):
        self.name = "none"
        self._engine = None
        self._lock = threading.Lock()
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        if not self._try_parakeet():
            self._try_whisper()
            # Keep checking: the Parakeet download may still be running.
            while self.name != "parakeet":
                time.sleep(30)
                self._try_parakeet()

    def _try_parakeet(self) -> bool:
        if not parakeet_ready():
            return False
        try:
            import onnx_asr
            import onnxruntime as ort
            # Measured on this 4-core laptop: 2 threads transcribe 10 s of speech in 1.5 s, 4 threads in 2.0 s
            # (and 4 also starve the ears and the voice), so pin it.
            so = ort.SessionOptions()
            so.intra_op_num_threads = int(os.environ.get("MARTIN_ASR_THREADS", "2"))
            so.inter_op_num_threads = 1
            m = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", str(PARAKEET), quantization="int8", sess_options=so)
            m.recognize(np.zeros(8000, dtype=np.float32), sample_rate=16000)     # warm-up
            with self._lock:
                self._engine, self.name = m, "parakeet"
            print("asr: parakeet ready", flush=True)
            return True
        except Exception as e:
            print("asr: parakeet failed:", repr(e), flush=True)
            return False

    def _try_whisper(self):
        try:
            from pywhispercpp.model import Model
            m = Model(str(WHISPER), n_threads=4, print_progress=False, print_realtime=False,
                      redirect_whispercpp_logs_to=None)
            with self._lock:
                if self.name != "parakeet":
                    self._engine, self.name = m, "whisper"
            print("asr: whisper ready", flush=True)
        except Exception as e:
            print("asr: whisper failed:", repr(e), flush=True)

    def transcribe(self, pcm16: bytes) -> str:
        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        if len(audio) < 1600:
            return ""
        with self._lock:
            engine, name = self._engine, self.name
        t = time.time()
        if name == "parakeet":
            text = engine.recognize(audio, sample_rate=16000)
        elif name == "whisper":
            text = " ".join(s.text for s in engine.transcribe(audio, single_segment=True, no_context=True))
        else:
            return ""
        print(f"asr: {name} {len(audio)/16000:.1f}s audio -> {time.time()-t:.2f}s", flush=True)
        return (text or "").strip()
