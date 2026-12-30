"""Stopping a turn must never wait for the brain: one that has stopped reading would block the caller for good."""
import os, subprocess, sys, tempfile, threading, time

home = tempfile.TemporaryDirectory(prefix='mqa-interrupt-')
real = {k: os.environ.get(k) for k in ('HOME', 'USERPROFILE')}
os.environ['HOME'] = os.environ['USERPROFILE'] = home.name
from martin import daemon, fast
for k, v in real.items():
    os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)


def stuck(brain):
    """A brain in the middle of a turn whose program doesn't read, with its input already full."""
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         text=True, bufsize=1)
    brain.proc, brain.busy = p, True

    def fill():
        try:
            p.stdin.write('x' * 1_000_000 + '\n')
        except (OSError, ValueError):
            pass
    threading.Thread(target=fill, daemon=True).start()
    time.sleep(.5)
    return p


brains = [daemon.ClaudeBrain.__new__(daemon.ClaudeBrain), daemon.CodexBrain.__new__(daemon.CodexBrain), fast.FastLane.__new__(fast.FastLane)]
brains[1].__dict__.update(_id=0, thread_id='t', turn_id='u')
procs = [stuck(b) for b in brains]
try:
    for b in brains:
        done = threading.Thread(target=b.interrupt, daemon=True)
        done.start(); done.join(1)
        assert not done.is_alive(), f'{type(b).__name__}.interrupt waits for a brain that does not read'
        assert b.interrupted
    end = time.monotonic() + 8
    while any(p.poll() is None for p in procs) and time.monotonic() < end:
        time.sleep(.1)
    assert all(p.poll() is not None for p in procs), 'a brain that ignored the stop was left running'
    # The next turn may already have a new program: the late kill belongs to the old one.
    b = brains[0]
    old = stuck(b); b.interrupt()
    new = stuck(b); time.sleep(5.6)
    assert new.poll() is None, 'the stop of one turn killed the next'
    procs += [old, new]
finally:
    for p in procs:
        p.kill()
print('PASS stopping never waits, a deaf brain is ended, and the next turn is left alone')
