#!/usr/bin/env python3
"""Run this checkout's realms in an isolated nested Hyprland; retain QA logs.

Usage: python3 tests/os_nested.py [--size 1536x864] [--prepare-only]
The temporary HOME contains only test configuration and a checkout symlink.
The nested instance never publishes its display to the user's D-Bus session.
MARTIN_WS points at a closed local port, so intent cannot contact the live daemon.
Requires Hyprland, quickshell, and a working parent Wayland session/GPU.
"""
import argparse
import json
from datetime import date
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


def prepare(size, notifications=False):
    root = Path(__file__).resolve().parents[1]
    dest = Path(tempfile.mkdtemp(prefix='mqa-', dir='/tmp'))
    home = dest / 'home'
    config = home / '.config/martin/os'
    config.mkdir(parents=True)
    (home / 'src').mkdir()
    (home / 'src/martin').symlink_to(root, target_is_directory=True)
    fonts=Path.home()/'.local/share/fonts'
    if fonts.exists():
        (home/'.local/share').mkdir(parents=True)
        (home/'.local/share/fonts').symlink_to(fonts,target_is_directory=True)
    (home/'Martin/logs').mkdir(parents=True)
    (home/'Martin/logs'/f'{date.today()}.jsonl').write_text('')
    (home/'Martin/reminders.json').write_text('[]')
    (home/'.config/martin/missions.json').write_text(json.dumps({
        'Design studio': {'goal':'Make something people love using.','created':1},
        'Reading room': {'goal':'Collect ideas worth returning to.','created':2},
        'Building Martin': {'goal':'A computer that feels like a place.','created':3}}))
    (home/'.config/martin/app-uses.json').write_text('{}')
    applications=home/'.local/share/applications'
    applications.mkdir(parents=True,exist_ok=True)
    (applications/'martin-native-launcher-qa.desktop').write_text(
        '[Desktop Entry]\nType=Application\nName=MARTIN Native Launcher QA\n'
        'Exec=foot --app-id=martin-launcher-qa --title=Launcher-QA -e sleep 180\n'
        'Icon=utilities-terminal\nTerminal=false\n')
    (config / 'theme.json').write_text((root / 'identity/themes/halo/shell/theme.json').read_text())
    (config / 'hypr-theme.conf').write_text((root / 'identity/themes/halo/hypr/theme.conf').read_text())
    (config / 'welcome.json').write_text('{"seen":true}')
    (config / 'atlas-map.json').write_text('{}')
    (config / 'windows.json').write_text('{"missions":{}}')
    runtime = dest / 'run'
    runtime.mkdir(mode=0o700)
    parent_display = os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
    if not parent_display.startswith('/'):
        parent_display = str(Path(os.environ.get('XDG_RUNTIME_DIR', '/run/user/1000')) / parent_display)
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
               XDG_RUNTIME_DIR=str(runtime), WAYLAND_DISPLAY=parent_display,
               MARTIN_OS_SESSION='0', MARTIN_OS_TEST='1', MARTIN_ROOT=str(root), MARTIN_WS='ws://127.0.0.1:1',
               QT_QPA_PLATFORM='wayland')
    env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
    env.pop('XDG_SESSION_ID', None)
    lines = []
    for line in (root / 'os/hypr/hyprland.conf').read_text().splitlines():
        if line.startswith('exec-shutdown') or line.startswith('exec-once = dbus-update-activation-environment'):
            continue
        if line.startswith('source = '):
            line = f'source = {config}/hypr-theme.conf'
        elif line.startswith('exec-once = '):
            line = f'exec-once = {"dbus-run-session -- " if notifications else ""}quickshell -p {root}/os/shell > {dest}/shell.log 2>&1'
        elif line.startswith('monitor = '):
            line = f'monitor = , {size}, auto, 1'
        line = line.replace('~/src/martin', str(root))
        lines.append(line)
    conf = dest / 'hyprland.conf'
    lines.append('misc { disable_watchdog_warning = true }  # the harness launches Hyprland directly')
    conf.write_text('\n'.join(lines) + '\n')
    return dest, conf, env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', choices=['1280x720', '1536x864'], default='1280x720')
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--notifications',action='store_true',help='Test notification delivery only on a private session bus')
    parser.add_argument('--headless',action='store_true',help='Create a virtual test output without a visible preview window')
    args = parser.parse_args()
    dest, conf, env = prepare(args.size,args.notifications)
    if args.notifications:env["MARTIN_OS_NOTIFICATION_TEST"]="1"
    print(f'QA directory: {dest}', flush=True)
    print(f'Nested commands: XDG_RUNTIME_DIR={dest}/run hyprctl instances -j', flush=True)
    if args.prepare_only:
        return
    with (dest / 'hyprland.log').open('w') as log:
        proc = subprocess.Popen(['Hyprland', '-c', str(conf)], env=env,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            if args.headless:
                for _ in range(100):
                    sockets=list((dest/'run/hypr').glob('*/.socket.sock'))
                    if sockets:break
                    if proc.poll() is not None:raise RuntimeError('Test compositor exited before its socket appeared')
                    time.sleep(.1)
                if not sockets:raise RuntimeError('No isolated compositor socket')
                signature=sockets[0].parent.name
                subprocess.run(['hyprctl','-i',signature,'output','create','headless','MARTIN-QA'],env=env,check=True,stdout=subprocess.DEVNULL)
                subprocess.run(['hyprctl','-i',signature,'keyword','monitor',f'MARTIN-QA,{args.size}@60,0x0,1'],env=env,check=True,stdout=subprocess.DEVNULL)
                outputs=json.loads(subprocess.check_output(['hyprctl','-i',signature,'monitors','-j'],env=env,text=True))
                for output in outputs:
                    if output['name']!='MARTIN-QA':
                        subprocess.run(['hyprctl','-i',signature,'output','remove',output['name']],env=env,check=True,stdout=subprocess.DEVNULL)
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
