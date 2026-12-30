"""Music pauses while MARTIN listens or speaks and goes on afterwards. No real player is touched."""
import sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from martin import hush as H

H.ASKED = Path(tempfile.mkdtemp()) / "asked"
H.THINK = 0.6


class Player:
    def __init__(self, name, status, can=True): self.source_app_user_model_id, self.s, self.can, self.log = name, status, can, []
    def get_playback_info(self): return NS(playback_status=self.s, controls=NS(is_pause_enabled=self.can))
    async def try_pause_async(self): self.s = 5; self.log.append("pause"); return True
    async def try_play_async(self): self.s = 4; self.log.append("play"); return True


def setup(on=True):
    a, b = Player("music", 4), Player("other", 5)
    async def sessions(): return [a, b]
    return a, b, H.Hush(lambda: on, sessions)


def steps(h, *states):
    for s in states:
        h.state(s); time.sleep(0.05)


a, b, h = setup()
steps(h, "listening"); time.sleep(0.1); assert a.s == 5, "pauses at once"
steps(h, "thinking", "speaking", "idle", "listening", "idle"); time.sleep(0.5)
assert a.log == ["pause", "play"] and not b.log, (a.log, b.log)          # one pause, one resume, and what was paused stays so
steps(h, "listening", "thinking"); time.sleep(1.2); assert a.s == 4, "a long thought gives the music back"
steps(h, "speaking"); time.sleep(0.1); assert a.s == 5
steps(h, "idle"); time.sleep(0.5); assert a.s == 4
steps(h, "listening"); time.sleep(0.1); H.asked("pause"); steps(h, "speaking", "idle"); time.sleep(0.5)
assert a.s == 5, "'pause the music' is obeyed"
a.s = 4; time.sleep(0.05); steps(h, "listening"); time.sleep(0.1); steps(h, "idle"); time.sleep(0.5); assert a.s == 4, "an old wish doesn't count"
a, b, h = setup(on=False); steps(h, "listening", "idle"); time.sleep(0.4); assert not a.log
print("hush: ok")
