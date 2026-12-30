"""Music makes room: what is playing on this PC pauses while MARTIN listens or speaks, and goes on when he is done.

Only players that Windows' media keys reach, and only those that were playing: what he didn't pause he doesn't start. "Pause the music"
said in between is obeyed: it then stays paused. Off under Sound in mission control, or `pause_music = false` in config.toml.
"""
from __future__ import annotations

import asyncio
import queue
import sys
import threading
import time
from pathlib import Path

ASKED = Path.home() / ".cache/martin/media-asked"    # written by desktop.media, from whatever process the user's wish came through
THINK = 8                                            # seconds of thinking until the music may go on
PLAYING, PAUSED = 4, 5


def asked(action: str):
    """The user wants it so; it counts for more than what was playing before."""
    try:
        ASKED.parent.mkdir(parents=True, exist_ok=True)
        ASKED.write_text(action)
    except OSError:
        pass


class Hush:
    def __init__(self, on=lambda: True, sessions=None):
        self.on, self.sessions = on, sessions or _sessions
        self.held: set[str] = set()                  # the players he paused
        self.at = 0.0
        self.q: queue.Queue = queue.Queue()
        if sys.platform == "win32" or sessions:
            threading.Thread(target=self._work, daemon=True, name="hush").start()

    def state(self, s: str):
        """From set_state; returns at once."""
        self.q.put(s)

    def _work(self):
        loop, now = asyncio.new_event_loop(), "idle"
        while True:
            try:
                now = self.q.get(timeout=THINK if now == "thinking" and self.held else None)
                while now not in ("listening", "speaking"):      # "idle" for a blink between speaking and listening is no end
                    try:
                        now = self.q.get(timeout=0.25)
                    except queue.Empty:
                        break
                long_thought = False
            except queue.Empty:
                long_thought = True
            try:
                if now in ("listening", "speaking"):
                    if self.on():
                        loop.run_until_complete(self._pause())
                elif self.held and (now != "thinking" or long_thought):
                    loop.run_until_complete(self._go_on())
            except Exception as e:                   # a player that just closed; the next state tries again
                print("music:", repr(e)[:120], flush=True)
            if not self.held and now == "thinking":
                now = "idle"

    async def _pause(self):
        for s in await self.sessions():
            i = s.get_playback_info()
            if i.playback_status == PLAYING and i.controls.is_pause_enabled and await s.try_pause_async():
                if not self.held:
                    self.at = time.time()
                self.held.add(s.source_app_user_model_id)

    async def _go_on(self):
        try:
            asked = ASKED.read_text() if ASKED.stat().st_mtime >= self.at else ""
        except OSError:
            asked = ""
        held, self.held = self.held, set()
        if asked == "pause":
            return
        for s in await self.sessions():
            if s.source_app_user_model_id in held and s.get_playback_info().playback_status == PAUSED:
                await s.try_play_async()


async def _sessions():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
    return list((await Manager.request_async()).get_sessions())
