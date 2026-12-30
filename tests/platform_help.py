"""What the tests need to run on Windows as well."""
import os
import time


def only_mine(path, mode=0o600):
    """Is this file private to its owner? Windows has no mode bits: the home folder's own rights do it there."""
    return os.name == 'nt' or path.stat().st_mode & 0o777 == mode


def home_env(folder):
    """The variables that move the home folder; Windows reads the second."""
    return {'HOME': str(folder), 'USERPROFILE': str(folder)}


def runnable(script):
    """A Python script as a program that can be started by its path."""
    if os.name != 'nt':
        return script
    from pip._vendor.distlib.scripts import ScriptMaker
    script.rename(script.with_suffix('.py'))
    maker = ScriptMaker(str(script.parent), str(script.parent / 'bin'))
    maker.make(script.name + '.py')
    return script.parent / 'bin' / (script.name + '.exe')


def settled(path, text=None, seconds=5):
    """Wait for a program started a moment ago to write its file."""
    end = time.monotonic() + seconds
    while not (path.exists() and (path.read_text() == text if text else path.stat().st_size)) and time.monotonic() < end:
        time.sleep(.02)
