#!/usr/bin/env python3
"""Capture settled realm surfaces in an isolated desktop for visual review.

Usage: python3 tests/os_visual_audit.py /tmp/mqa-.../run [--text-scale 1.25]
The output is evidence for human inspection, not an automated design judgment.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
REALMS = ['halo', 'monolith', 'solace', 'vanguard', 'atlas', 'tide', 'observatory']
SURFACES = ['dismiss', 'missions', 'windows', 'apps', 'controls', 'bundles',
            'pockets', 'displays', 'desktopMap', 'stagingShelf', 'filePeek',
            'intent', 'now', 'work', 'notifications', 'reading', 'memory',
            'results', 'routines', 'clipboard', 'capture', 'guide', 'voiceReview', 'picker']
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('runtime', type=Path)
parser.add_argument('--text-scale', type=float, choices=[1, 1.1, 1.25], default=1.25)
parser.add_argument('--surfaces', nargs='+', choices=SURFACES, default=SURFACES)
parser.add_argument('--resume', action='store_true', help='Reuse complete captures from this checkout at the same resolution and text scale')
args = parser.parse_args()
runtime = args.runtime.resolve()
assert runtime.name == 'run' and runtime.parent.name.startswith('mqa-'), 'Only disposable QA desktops'
config = runtime.parent / 'home/.config/martin/os'
env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime))
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)


def run(command):
    return subprocess.check_output(command, env=env, text=True, timeout=20).strip()


instance, = json.loads(run(['hyprctl', 'instances', '-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'], WAYLAND_DISPLAY=instance['wl_socket'])


def ipc(action):
    return run(['quickshell', '-p', str(ROOT / 'os/shell'), 'ipc', 'call', 'shell', action,
                *([''] if action == 'filePeek' else [])])


out = runtime.parent / ('visual-audit-' + str(args.text_scale))
out.mkdir(exist_ok=True)
monitor, = json.loads(run(['hyprctl', 'monitors', '-j']))


def complete_capture(path):
    if not args.resume or not path.exists():
        return False
    data = path.read_bytes()
    header = data[:24]
    return (len(header) == 24 and header[:8] == b'\x89PNG\r\n\x1a\n'
            and struct.unpack('>II', header[16:24]) == (monitor['width'], monitor['height'])
            and data[-12:] == b'\x00\x00\x00\x00IEND\xaeB`\x82')


preferences = config / 'ui-preferences.json'
previous = preferences.read_bytes() if preferences.exists() else None
try:
    temporary = preferences.with_suffix('.tmp')
    temporary.write_text(json.dumps(dict(textScale=args.text_scale, reducedMotion=True)))
    temporary.replace(preferences)
    for realm in REALMS:
        ipc('dismiss')
        for source, target in [('shell/theme.json', 'theme.json'), ('hypr/theme.conf', 'hypr-theme.conf')]:
            temporary = config / (target + '.tmp')
            shutil.copy2(ROOT / 'identity/themes' / realm / source, temporary)
            temporary.replace(config / target)
        run(['hyprctl', 'reload'])
        time.sleep(1)
        folder = out / realm
        folder.mkdir(exist_ok=True)
        for index, surface in enumerate(args.surfaces):
            capture = folder / (f'{index:02d}-' + surface + '.png')
            if complete_capture(capture):
                print('REUSED', realm, surface, f'{index + 1}/{len(args.surfaces)}', flush=True)
                continue
            ipc('dismiss')
            ipc(surface)
            # Solace has a 600ms layer fade; wait beyond compositor animation.
            time.sleep(1.1)
            run(['grim', '-o', 'MARTIN-QA', str(capture)])
            print('CAPTURED', realm, surface, f'{index + 1}/{len(args.surfaces)}', flush=True)
        print('CAPTURED', realm, len(args.surfaces), 'surfaces', flush=True)
    (out / 'manifest.json').write_text(json.dumps(dict(realms=REALMS, surfaces=args.surfaces,
        textScale=args.text_scale, monitor=json.loads(run(['hyprctl', 'monitors', '-j']))), indent=2))
finally:
    ipc('dismiss')
    if previous is None:
        preferences.unlink(missing_ok=True)
    else:
        temporary = preferences.with_suffix('.tmp')
        temporary.write_bytes(previous)
        temporary.replace(preferences)
print('Captures:', out)
