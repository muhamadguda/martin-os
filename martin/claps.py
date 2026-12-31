"""Triple-clap detector.

A clap is a sharp, broadband transient: energy jumps within a few milliseconds,
carries a lot of high-frequency content (unlike vowels) and dies away quickly:
within ~120 ms close by, ~350 ms from across a room with echo. Three of them at a steady, human rhythm (0.15-0.6 s apart) with silence
around them wake MARTIN. Speech, typing and music fail at least one of these tests; the ears also
ignore claps while somebody talks (daemon.py). In 73 hours of a real room the looser rules before
fired 131 times on their own, these would have 27 times, 26 of them while people talked.
"""

import numpy as np

RATE = 16000
SUB = 128                      # 8 ms analysis blocks


class ClapDetector:
    def __init__(self, count=3, onset_abs=0.012, onset_ratio=6.0, hf_min=0.40, decay_ratio=0.3, decay_max=0.35):
        self.count = count
        # Tunable by `martin calibrate` (saved in ~/.config/martin/calibration.json).
        self.onset_abs = onset_abs      # minimum clap energy (after MARTIN's input gain)
        self.onset_ratio = onset_ratio  # how far above the room's floor a clap must jump
        self.hf_min = hf_min            # how "sharp"/bright it must be (voice ~0.2, clap ~0.6-1.2)
        self.decay_ratio = decay_ratio  # a clap must fall to this fraction of its peak...
        self.decay_max = decay_max      # ...within this many seconds (rooms with echo need longer)
        self.floor = 0.004          # running background energy
        self.prev = 0.0
        self.onsets = []            # times (s) of accepted claps
        self.t = 0.0                # stream clock (s)
        self.hold = None            # (onset time, peak) of a transient being checked
        self.cooldown = 0.0
        self.log = None             # optional callback(onset time) for diagnostics
        self.history = []           # every sharp hit in the last few seconds (claps or not)
        self.pending = None         # (first, last) of a triple waiting to prove it was isolated
        # High-pass by first difference: claps survive, voice energy mostly doesn't.

    def feed(self, pcm_int16: np.ndarray) -> bool:
        x = pcm_int16.astype(np.float32) / 32768.0
        fired = False
        for i in range(0, len(x) - SUB + 1, SUB):
            blk = x[i:i + SUB]
            e = float(np.sqrt(np.mean(blk * blk)))
            hf = float(np.sqrt(np.mean(np.diff(blk) ** 2))) / (e + 1e-9)   # ~0.2 voice, ~1 clap
            self.t += SUB / RATE
            if self.cooldown > 0:
                self.cooldown -= SUB / RATE

            if self.hold is None:
                # Onset: a sudden jump well above the floor, high-frequency rich.
                if e > max(self.floor * self.onset_ratio, self.onset_abs) and e > self.prev * 3 and hf > self.hf_min:
                    self.hold = (self.t, e)
                    self.history = [h for h in self.history if self.t - h < 3.0] + [self.t]
                    if self.pending and self.t - self.pending[1] > 0.12:
                        self.pending = None      # more hits right after: typing or music, not claps
            else:
                t0, peak = self.hold
                peak = max(peak, e)
                self.hold = (t0, peak)
                age = self.t - t0
                if e < peak * self.decay_ratio or age > self.decay_max:
                    # Decayed fast enough -> a clap. Lingering energy -> not a clap.
                    if age <= self.decay_max and e < peak * self.decay_ratio:
                        self._accept(t0)
                        if self._complete():
                            fired = True
                    self.hold = None
            if self.hold is None:
                self.floor = self.floor * 0.995 + min(e, 0.05) * 0.005
            self.prev = e
            # A steady triple only counts if it stood alone: quiet for 1.2 s before the first
            # clap and 0.8 s after the last. Typing and drum beats are streams of hits.
            if self.pending and self.t - self.pending[1] >= self.pending[2]:
                first, last, _ = self.pending
                self.pending = None
                before = [h for h in self.history if first - 1.2 <= h < first - 0.05]
                if not before:
                    fired = True
                    self.cooldown = 1.2
        return fired

    def _accept(self, t0):
        if self.onsets and t0 - self.onsets[-1] < 0.12:
            return                       # same clap's ringing
        if self.onsets and t0 - self.onsets[-1] > 0.7:
            self.onsets = []             # too slow: start a new sequence
        self.onsets.append(t0)
        self.onsets = self.onsets[-6:]
        if self.log:
            self.log(t0)

    def _complete(self):
        """A steady triple anywhere among the recent hits: an echo or a knock between
        claps can add a stray onset without breaking the pattern."""
        if len(self.onsets) < self.count or self.cooldown > 0:
            return False
        from itertools import combinations
        latest = self.onsets[-1]
        for combo in combinations(self.onsets, self.count):
            if combo[-1] != latest:
                continue                 # the pattern must end with the clap just heard
            gaps = np.diff(combo)
            if gaps.min() < 0.15 or gaps.max() > 0.6:
                continue
            if gaps.max() / gaps.min() < 1.4:     # a rhythm, not random knocks
                self.onsets = []
                # Confirm it was isolated (see feed): wait one more beat of the same rhythm;
                # music keeps the beat going, a person clapping stops.
                self.pending = (combo[0], combo[-1], 0.8)
                return False
        return False
