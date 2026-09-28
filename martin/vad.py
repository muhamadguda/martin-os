"""Silero VAD v5 (ONNX): "is this 32 ms frame a human voice?" -> probability.

Level-independent enough to tell quiet speech from silence, which a loudness
threshold cannot do on a laptop mic kept low to avoid hiss.
"""

from pathlib import Path

import numpy as np
import onnxruntime as ort

MODEL = Path.home() / ".local/share/martin/models/silero_vad.onnx"
RATE = 16000
FRAME = 512
CONTEXT = 64


class VAD:
    def __init__(self):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self.sess = ort.InferenceSession(str(MODEL), sess_options=opts, providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self):
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros(CONTEXT, dtype=np.float32)

    def __call__(self, frame_int16: np.ndarray) -> float:
        x = frame_int16.astype(np.float32) / 32768.0
        if len(x) != FRAME:
            x = np.pad(x, (0, max(0, FRAME - len(x))))[:FRAME]
        inp = np.concatenate([self.context, x])[None, :]
        out, self.state = self.sess.run(None, {"input": inp, "state": self.state, "sr": np.array(RATE, dtype=np.int64)})
        self.context = x[-CONTEXT:]
        return float(out[0][0])
