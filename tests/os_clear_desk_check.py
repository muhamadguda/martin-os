#!/usr/bin/env python3
"""Verify actual tiled/floating clear-desk restoration in an isolated compositor."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
runtime = Path(sys.argv[1]).resolve()
assert runtime.name == 'run' and runtime.parent.name.startswith('mqa-')
home = runtime.parent / 'home'
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'), XDG_RUNTIME_DIR=str(runtime),
           MARTIN_ROOT=str(ROOT), MARTIN_OS_TEST='1', MARTIN_OS_SESSION='0', MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)


def run(args): return subprocess.check_output(args, env=env, text=True, timeout=15).strip()


instance, = json.loads(run(['hyprctl', 'instances', '-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'], WAYLAND_DISPLAY=instance['wl_socket'])


def ipc(action, *args):
    for _ in range(30):
        value = run(['quickshell', '-p', str(ROOT / 'os/shell'), 'ipc', 'call', 'shell', action, *args])
        if 'Not ready' not in value: return value
        time.sleep(.1)
    raise RuntimeError('Test shell not ready')


def form(): return json.loads(ipc('clearDeskForm'))
def clients(): return {c['address']: c for c in json.loads(run(['hyprctl', 'clients', '-j'])) if c['initialClass'] == 'martin-clear-qa'}


def wait(active):
    for _ in range(60):
        f = form()
        if f['active'] == active and not f['busy']: return f
        time.sleep(.1)
    raise AssertionError(form())


def request(action, **kw):
    ipc('clearDeskRequest', json.dumps(dict(action=action, **kw)))
    time.sleep(.3)


procs = []
out = Path.home() / 'diagnostics/martin-clear-desk'
out.mkdir(parents=True, exist_ok=True)
try:
    request('return'); wait(False)
    ipc('dismiss')
    for monitor in json.loads(run(['hyprctl', 'monitors', '-j'])):
        if monitor['name'] == 'BUNDLE-SECOND': run(['hyprctl', 'output', 'remove', monitor['name']])
    run(['hyprctl', 'dispatch', 'workspace', '1'])
    # Test the ordinary tiled layout first.
    ipc('tileWindows')
    for i in range(3):
        procs.append(subprocess.Popen(['foot', '--app-id=martin-clear-qa', '--title=Clear '+str(i), '-e', 'sleep', '600'], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    for _ in range(60):
        if len(clients()) == 3: break
        time.sleep(.1)
    assert len(clients()) == 3
    live = clients()
    for address in live: run(['hyprctl', 'dispatch', 'settiled', 'address:' + address])
    time.sleep(.5)
    original = clients()
    selected = next(iter(original.values()))
    member = {key: selected[key] for key in ('address', 'pid', 'initialClass')}
    run(['hyprctl', 'dispatch', 'focuswindow', 'address:'+member['address']])
    request('start', member=member); wait(True)
    time.sleep(.5)
    during = clients()
    assert during[selected['address']]['fullscreen'] == 2
    assert during[selected['address']]['fullscreenClient'] == selected['fullscreenClient']
    assert all(c['workspace']['id'] == original[a]['workspace']['id'] for a, c in during.items())
    run(['grim', str(out / 'tiled-clear.png')])
    # Click the real Return button using compositor layer coordinates.
    layers = json.loads(run(['hyprctl', 'layers', '-j']))
    panel = next(layer for output in layers.values() for group in output['levels'].values() for layer in group if layer['namespace'] == 'martin-clear-desk')
    monitor = json.loads(run(['hyprctl', 'monitors', '-j']))[0]
    run(['/tmp/martin-bundle-pointer', 'click', str(round(panel['x'] + panel['w'] - 86)), str(round(panel['y'] + panel['h'] / 2)), str(monitor['width']), str(monitor['height'])])
    wait(False); time.sleep(.5)
    restored = clients()
    for a, before in original.items():
        assert restored[a]['floating'] == before['floating']
        assert restored[a]['at'] == before['at'], (a, restored[a]['at'], before['at'])
        assert restored[a]['size'] == before['size']
    assert json.loads(run(['hyprctl', 'activewindow', '-j']))['address'] == selected['address']
    print('PASS tiled clear desk: client state, actual Return click, exact geometry, tiling and focus', flush=True)
    # Bundle members can be cycled without touching the underlying tiling tree.
    bundle = dict(id='clear-qa', name='Clear bundle', members=[{key:c[key] for key in ('address', 'pid', 'initialClass')} for c in original.values()], hidden={})
    bundlefile = home / '.config/martin/os/bundles.json'
    bundlefile.write_text(json.dumps(dict(schema=1, session=env['HYPRLAND_INSTANCE_SIGNATURE'], version='qa', items=[bundle])))
    request('start', bundle='clear-qa'); f = wait(True)
    first = f['current']
    request('next'); time.sleep(.4)
    f = wait(True); assert f['current'] != first
    assert clients()[first]['fullscreen'] == original[first]['fullscreen']
    request('previous'); time.sleep(.4)
    assert wait(True)['current'] == first
    request('return'); wait(False); time.sleep(.4)
    assert all(c['at'] == original[a]['at'] and c['size'] == original[a]['size'] for a, c in clients().items())
    print('PASS bundle cycle: next/previous, prior member state and exact tiled return', flush=True)
    # Floating windows retain their actual positions and sizes as well.
    for i, a in enumerate(original):
        run(['hyprctl', 'dispatch', 'setfloating', 'address:' + a])
        run(['hyprctl', 'dispatch', 'resizewindowpixel', 'exact 320 240,address:' + a])
        run(['hyprctl', 'dispatch', 'movewindowpixel', f'exact {50+i*350} 100,address:' + a])
    time.sleep(.4); original = clients()
    request('start', member=member); wait(True)
    # Read the persisted receipt using a separate process, as a shell restart does.
    reply = json.loads(subprocess.check_output(['env', 'PYTHONPATH='+str(ROOT), 'python3', '-m', 'martin.clear_desk'], input='{}', env=env, text=True))
    assert reply['active'] and reply['current'] == member['address']
    request('return'); wait(False); time.sleep(.4)
    assert all(c['floating'] and c['at'] == original[a]['at'] and c['size'] == original[a]['size'] for a, c in clients().items())
    print('PASS floating return and independently reloaded recovery receipt', flush=True)
    request('start', member=member); wait(True)
    run(['hyprctl', 'dispatch', 'closewindow', 'address:'+member['address']])
    wait(False)
    print('PASS closing the focused window safely exits clear desk', flush=True)
finally:
    request('return')
    for proc in procs:
        if proc.poll() is None: proc.terminate()
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
