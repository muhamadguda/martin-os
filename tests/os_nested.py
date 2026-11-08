#!/usr/bin/env python3
"""Run this checkout's realms in an isolated nested Hyprland; retain QA logs.

Usage: python3 tests/os_nested.py [--size 1536x864] [--prepare-only]
The temporary HOME contains only test configuration and a checkout symlink.
The nested instance never publishes its display to the user's D-Bus session.
MARTIN_WS points at a closed local port, so intent cannot contact the live daemon.
Requires Hyprland, quickshell, and a working parent Wayland session/GPU.
"""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import tempfile


def prepare(size):
    root = Path(__file__).resolve().parents[1]
    dest = Path(tempfile.mkdtemp(prefix='mqa-', dir='/tmp'))
    home = dest / 'home'
    config = home / '.config/martin/os'
    config.mkdir(parents=True)
    (home / 'src').mkdir()
    (home / 'src/martin').symlink_to(root, target_is_directory=True)
    (config / 'theme.json').write_text((root / 'identity/themes/halo/shell/theme.json').read_text())
    (config / 'hypr-theme.conf').write_text((root / 'identity/themes/halo/hypr/theme.conf').read_text())
    runtime = dest / 'run'
    runtime.mkdir(mode=0o700)
    parent_display = os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    if not parent_display.startswith('/'):
        parent_display = str(Path(os.environ.get('XDG_RUNTIME_DIR', '/run/user/1000')) / parent_display)
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
               XDG_RUNTIME_DIR=str(runtime), WAYLAND_DISPLAY=parent_display,
               MARTIN_OS_SESSION='0', MARTIN_WS='ws://127.0.0.1:1',
               QT_QPA_PLATFORM='wayland')
    env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
    lines = []
    for line in (root / 'os/hypr/hyprland.conf').read_text().splitlines():
        if line.startswith('exec-once = dbus-update-activation-environment'):
            continue
        if line.startswith('source = '):
            line = f'source = {config}/hypr-theme.conf'
        elif line.startswith('monitor = '):
            line = f'monitor = , {size}, auto, 1'
        line = line.replace('~/src/martin', str(root))
        if line.startswith('exec-once = quickshell'):
            line += f' > {dest}/shell.log 2>&1'
        lines.append(line)
    conf = dest / 'hyprland.conf'
    conf.write_text('\n'.join(lines) + '\n')
    return dest, conf, env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', choices=['1280x720', '1536x864'], default='1280x720')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    dest, conf, env = prepare(args.size)
    print(f'QA directory: {dest}', flush=True)
    print(f'Nested commands: XDG_RUNTIME_DIR={dest}/run hyprctl instances -j', flush=True)
    if args.prepare_only:
        return
    with (dest / 'hyprland.log').open('w') as log:
        proc = subprocess.Popen(['Hyprland', '-c', str(conf)], env=env,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = proc.wait()
        except KeyboardInterrupt:
            code = 130
        finally:
            # Only the process group created above; never any existing compositor/service.
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    raise SystemExit(code)


if __name__ == '__main__':
    main()
