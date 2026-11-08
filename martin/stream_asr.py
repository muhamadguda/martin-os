"""Streaming speech-to-text: NVIDIA Parakeet realtime EOU 120M (cache-aware FastConformer RNN-T, ONNX).

The batch Parakeet (asr.py) can only start once you stop talking: 10 s of speech then costs ~1.5 s.
This one eats the audio as it arrives, in 1.28 s chunks with its attention cache threaded between them,
so when you finish, only the last chunk is left to do. It also emits an explicit <EOU> token when it
hears the utterance end, which is a better end-of-turn signal than silence alone.

  s = StreamASR()          # loads once (~0.5 s)
  st = s.stream()          # one per utterance
  st.feed(pcm16_bytes)     # any time, any size -> returns the text so far
  st.finish()              # pads the tail, returns (text, eou_seen)

English only, no punctuation or capitals (the batch model supplies those). Files live in
~/.local/share/martin/asr/parakeet-eou-streaming (AIsley/parakeet-realtime-eou-120m-streaming-fp16).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

DIR = Path.home() / ".local/share/martin/asr/parakeet-eou-streaming"
FILES = ("streaming_encoder.fp16.onnx", "decoder_joint-model.int8.onnx", "vocab.txt", "config.json")

SR = 16000
HOP = 160
WIN = 400
NFFT = 512
NMEL = 128
CHUNK = 128                 # mel frames per encoder call (1.28 s)
PRE = 16                    # mel frames of left context carried between chunks
PREEMPH = 0.97
LOG_GUARD = 2.0 ** -24


def available() -> bool:
    return all((DIR / f).exists() for f in FILES)


def _hz_to_mel(f):
    f = np.asarray(f, dtype=np.float64)
    lin = f / (200.0 / 3)
    logstep = np.log(6.4) / 27.0
    return np.where(f >= 1000.0, 15.0 + np.log(np.maximum(f, 1e-9) / 1000.0) / logstep, lin)


def _mel_to_hz(m):
    m = np.asarray(m, dtype=np.float64)
    logstep = np.log(6.4) / 27.0
    return np.where(m >= 15.0, 1000.0 * np.exp(logstep * (m - 15.0)), m * (200.0 / 3))


def _filterbank() -> np.ndarray:
    """Slaney mel filterbank, 128 bands over 0-8 kHz (what NeMo / librosa build), shape (128, 257)."""
    freqs = np.linspace(0, SR / 2, NFFT // 2 + 1)
    pts = _mel_to_hz(np.linspace(_hz_to_mel(0.0), _hz_to_mel(SR / 2), NMEL + 2))
    fb = np.zeros((NMEL, len(freqs)))
    for i in range(NMEL):
        lo, mid, hi = pts[i], pts[i + 1], pts[i + 2]
        up = (freqs - lo) / (mid - lo)
        down = (hi - freqs) / (hi - mid)
        fb[i] = np.maximum(0.0, np.minimum(up, down)) * (2.0 / (hi - lo))
    return fb.astype(np.float32)


_FB = None
_WINDOW = None


def _mel_frames(audio: np.ndarray, first: int, count: int) -> np.ndarray:
    """Log-mel frames [first, first+count) of `audio` (float32, 16 kHz), centred and zero-padded exactly like
    NeMo's FilterbankFeatures (pre-emphasis, 512-point STFT of a 400-sample Hann window, power spectrum)."""
    global _FB, _WINDOW
    if _FB is None:
        _FB = _filterbank()
        w = np.hanning(WIN + 1)[:-1].astype(np.float32)           # periodic Hann
        _WINDOW = np.pad(w, ((NFFT - WIN) // 2, (NFFT - WIN) - (NFFT - WIN) // 2))
    pe = np.empty_like(audio)
    pe[:1] = audio[:1]
    pe[1:] = audio[1:] - PREEMPH * audio[:-1]
    start = first * HOP - NFFT // 2                                # centre=True: frame i is centred on i*HOP
    need = (count - 1) * HOP + NFFT
    seg = np.zeros(need, dtype=np.float32)
    lo, hi = max(start, 0), min(start + need, len(pe))
    if hi > lo:
        seg[lo - start:hi - start] = pe[lo:hi]
    idx = np.arange(count)[:, None] * HOP + np.arange(NFFT)[None, :]
    spec = np.fft.rfft(seg[idx] * _WINDOW, axis=1)
    power = (spec.real ** 2 + spec.imag ** 2).astype(np.float32)
    return np.log(power @ _FB.T + LOG_GUARD).T.astype(np.float32)    # (128 mels, count)


class StreamASR:
    def __init__(self, threads: int | None = None):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads or int(os.environ.get("MARTIN_ASR_THREADS", "2"))
        so.inter_op_num_threads = 1
        so.log_severity_level = 3
        self.enc = ort.InferenceSession(str(DIR / "streaming_encoder.fp16.onnx"), sess_options=so,
                                        providers=["CPUExecutionProvider"])
        self.dec = ort.InferenceSession(str(DIR / "decoder_joint-model.int8.onnx"), sess_options=so,
                                        providers=["CPUExecutionProvider"])
        cfg = json.loads((DIR / "config.json").read_text())
        self.blank, self.eou, self.eob = cfg["blank_id"], cfg["eou_id"], cfg["eob_id"]
        self.max_sym = cfg.get("max_symbols_per_step", 10)
        self.vocab = [ln.rstrip("\n") for ln in open(DIR / "vocab.txt", encoding="utf-8")]
        self.stream().feed(np.zeros(SR // 2, dtype=np.int16).tobytes())          # warm-up

    def stream(self) -> "Stream":
        return Stream(self)


class Stream:
    def __init__(self, m: StreamASR):
        self.m = m
        self.audio = np.zeros(0, dtype=np.float32)
        self.chunk = 0                                   # next chunk to encode
        self.pre = np.zeros((1, NMEL, PRE), dtype=np.float32)
        self.lc = np.zeros((17, 1, 70, 512), dtype=np.float32)
        self.lt = np.zeros((17, 1, 512, 8), dtype=np.float32)
        self.ll = np.zeros((1,), dtype=np.int32)
        self.tokens: list[int] = []
        self.prev = m.blank
        self.s1 = np.zeros((1, 1, 640), dtype=np.float32)
        self.s2 = np.zeros((1, 1, 640), dtype=np.float32)
        self.eou_seen = False
        self.since_eou = 0                               # encoder frames since <EOU> (80 ms each)

    def feed(self, pcm16: bytes) -> str:
        x = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        self.audio = np.concatenate([self.audio, x])
        # A chunk's last mel frame needs half a window of audio after it.
        while (self.chunk + 1) * CHUNK * HOP + NFFT // 2 <= len(self.audio):
            self._encode(CHUNK)
        return self.text()

    def finish(self):
        """Encode whatever is left (zero-padded) and return (text, eou_seen)."""
        have = len(self.audio) // HOP + 1 - self.chunk * CHUNK
        if have > 0:
            self._encode(min(have, CHUNK))
        return self.text(), self.eou_seen

    def text(self) -> str:
        pieces = [self.m.vocab[t] for t in self.tokens if t < len(self.m.vocab) and t not in (self.m.eou, self.m.eob)]
        return "".join(pieces).replace("▁", " ").strip()

    def _encode(self, valid: int):
        mel = _mel_frames(self.audio, self.chunk * CHUNK, CHUNK)
        if valid < CHUNK:
            mel[:, valid:] = 0.0
        out = self.m.enc.run(None, {
            "audio_signal": mel[None], "audio_length": np.array([valid], dtype=np.int32),
            "pre_cache": self.pre, "cache_last_channel": self.lc, "cache_last_time": self.lt,
            "cache_last_channel_len": self.ll})
        enc, enc_len, self.pre, self.lc, self.lt, self.ll = out
        self.chunk += 1
        for t in range(int(enc_len[0])):
            self._decode_frame(enc[:, :, t:t + 1])

    def _decode_frame(self, frame: np.ndarray):
        m = self.m
        self.since_eou += 1
        for _ in range(m.max_sym):
            logits, n1, n2 = m.dec.run(None, {
                "encoder_outputs": frame, "targets": np.array([[self.prev]], dtype=np.int32),
                "input_states_1": self.s1, "input_states_2": self.s2})
            tok = int(np.argmax(logits[0, 0, 0]))
            if tok == m.blank:
                return
            self.s1, self.s2 = n1, n2
            if tok == m.eou:
                self.eou_seen, self.since_eou = True, 0
                self.tokens.append(tok)
                self.prev = m.blank                      # a new utterance starts from a clean decoder
                self.s1 = np.zeros_like(self.s1)
                self.s2 = np.zeros_like(self.s2)
                return
            self.tokens.append(tok)
            self.prev = tok
            self.eou_seen = False
