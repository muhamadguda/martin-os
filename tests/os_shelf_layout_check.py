#!/usr/bin/env python3
"""Check integrated shelf placement and real clicks in all seven realms.

Usage: python3 tests/os_shelf_layout_check.py /tmp/mqa-.../run
Requires the isolated desktop from os_nested.py and /tmp/martin-bundle-pointer.
Captures stay inside that desktop's temporary directory.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
runtime = Path(sys.argv[1]).resolve()
assert runtime.name == 'run' and runtime.parent.name.startswith('mqa-')
home = runtime.parent / 'home'
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
           XDG_RUNTIME_DIR=str(runtime), QT_QPA_PLATFORM='wayland')
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)


def run(args):
    return subprocess.check_output(args, env=env, text=True, timeout=15).strip()


instance, = json.loads(run(['hyprctl', 'instances', '-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'], WAYLAND_DISPLAY=instance['wl_socket'])


def ipc(action):
    return run(['quickshell', '-p', str(ROOT / 'os/shell'), 'ipc', 'call', 'shell', action])


out = runtime.parent / 'shelf-layout-captures'
out.mkdir(exist_ok=True)
app = subprocess.Popen(['foot', '--app-id=shelf-layout-qa', '--title=Shelf layout check',
                        '-e', 'sleep', '300'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1)
    for realm in ['halo', 'monolith', 'solace', 'vanguard', 'atlas', 'tide', 'observatory']:
        shutil.copy2(ROOT / 'identity/themes' / realm / 'shell/theme.json', home / '.config/martin/os/theme.json')
        ipc('dismiss')
        time.sleep(1.5)
        control = json.loads(ipc('shelfForm'))['control']
        assert control['realm'] == realm, control
        layers = [layer for output in json.loads(run(['hyprctl', 'layers', '-j'])).values()
                  for group in output['levels'].values() for layer in group]
        assert not any(layer['namespace'] == 'martin-staging-edge' for layer in layers)
        layer = next(layer for layer in layers if layer['namespace'] == control['namespace'])
        x, y = layer['x'] + control['x'], layer['y'] + control['y']
        w, h = control['width'], control['height']
        monitor, = json.loads(run(['hyprctl', 'monitors', '-j']))
        assert 0 <= x and 0 <= y and x + w <= monitor['width'] and y + h <= monitor['height']
        client = next(c for c in json.loads(run(['hyprctl', 'clients', '-j'])) if c['pid'] == app.pid)
        ax, ay = client['at']
        aw, ah = client['size']
        assert x + w <= ax or x >= ax + aw or y + h <= ay or y >= ay + ah, (realm, control, client)
        run(['grim', '-o', monitor['name'], str(out / (realm + '.png'))])
        run(['/tmp/martin-bundle-pointer', 'click', str(round(x + w / 2)), str(round(y + h / 2)),
             str(monitor['width']), str(monitor['height'])])
        time.sleep(.5)
        assert json.loads(ipc('shelfForm'))['open'], realm + ' shelf click failed'
        ipc('dismiss')
        print('PASS', realm, 'shelf stays outside app bounds and opens on click', flush=True)
finally:
    app.terminate()
    ipc('dismiss')
print('Captures:', out)
