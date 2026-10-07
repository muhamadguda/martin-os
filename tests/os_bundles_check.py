#!/usr/bin/env python3
"""Real bundle controls and window operations, confined to os_nested.py's desktop."""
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
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'), XDG_RUNTIME_DIR=str(runtime),
           MARTIN_ROOT=str(ROOT), MARTIN_OS_TEST='1', MARTIN_OS_SESSION='0', MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)


def run(args):
    return subprocess.check_output(args, env=env, text=True, timeout=15).strip()


instances = json.loads(run(['hyprctl', 'instances', '-j']))
assert len(instances) == 1
env.update(HYPRLAND_INSTANCE_SIGNATURE=instances[0]['instance'], WAYLAND_DISPLAY=instances[0]['wl_socket'])


def ipc(action, *args):
    for _ in range(30):
        value = run(['quickshell', '-p', str(ROOT / 'os/shell'), 'ipc', 'call', 'shell', action, *args])
        if 'Not ready' not in value: return value
        time.sleep(.1)
    raise RuntimeError('The test shell did not become ready.')


def form():
    return json.loads(ipc('bundleForm'))


def wait(predicate, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        current = form()
        if predicate(current): return current
        time.sleep(.15)
    raise AssertionError(form())


def clients():
    return json.loads(run(['hyprctl', 'clients', '-j']))


def point(p):
    monitor = json.loads(run(['hyprctl', 'monitors', '-j']))[0]
    run(['/tmp/martin-bundle-pointer', 'click', str(round(p['x'])), str(round(p['y'])), str(monitor['width']), str(monitor['height'])])
    time.sleep(.25)


def request(action, **kw):
    f = wait(lambda f: not f.get('busy', True) and not f.get('loading', True))
    previous = f['version']
    ipc('bundleRequest', json.dumps(dict(action=action, version=previous, **kw)))
    return wait(lambda f: not f.get('busy', True) and f.get('version') != previous)


out = Path.home() / 'diagnostics/martin-window-bundles'
out.mkdir(parents=True, exist_ok=True)
subprocess.run(['cc', str(ROOT / 'tests/wayland_pointer.c'), '-o', '/tmp/martin-bundle-pointer', '-lwayland-client'], check=True)
procs = []
try:
    ipc('bundles')
    existing = wait(lambda f: not f.get('busy', True) and not f.get('loading', True)).get('items', [])
    for old in existing: request('delete', id=old['id'])
    ipc('dismiss')
    outputs = json.loads(run(['hyprctl', 'monitors', '-j']))
    if any(m['name'] == 'BUNDLE-SECOND' for m in outputs):
        run(['hyprctl', 'output', 'remove', 'BUNDLE-SECOND'])
    run(['hyprctl', 'dispatch', 'workspace', '1'])
    for index in range(3):
        procs.append(subprocess.Popen(['foot', '--app-id=martin-bundle-qa', '--title=Bundle '+str(index), '-e', 'sleep', '600'],
                                    env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    for _ in range(60):
        live = [c for c in clients() if c['initialClass'] == 'martin-bundle-qa']
        if len(live) == 3: break
        time.sleep(.1)
    assert len(live) == 3
    ipc('freeWindows'); time.sleep(.8)
    for i, c in enumerate(live):
        address = 'address:' + c['address']
        run(['hyprctl', 'dispatch', 'resizewindowpixel', 'exact 300 220,' + address])
        run(['hyprctl', 'dispatch', 'movewindowpixel', f'exact {80+i*330} 90,' + address])
    time.sleep(.3)
    before = {c['address']: c for c in clients() if c['initialClass'] == 'martin-bundle-qa'}
    ipc('bundles')
    f = wait(lambda f: not f.get('busy', True) and len(f.get('choices', [])) == 3)
    point(f['name']); run(['wtype', 'Build kit'])
    for p in f['choices'][:2]: point(p)
    run(['grim', str(out / 'selection.png')])
    assert len(form()['selected']) == 2, form()
    point(form()['save'])
    f = wait(lambda f: len(f.get('items', [])) == 1 and not f['busy'])
    item = f['items'][0]; bundle_id = item['id']
    assert item['name'] == 'Build kit' and item['count'] == 2, f
    run(['grim', str(out / 'created.png')])
    print('PASS real pointer: name, multi-selection and create', flush=True)
    # End scrolls the flickable via focus reveal when tabbing onto bundle actions.
    # Operations use the same QML service as the actual action buttons.
    request('hide', id=bundle_id)
    f = wait(lambda f: f['items'][0]['hiddenCount'] == 2)
    after = {c['address']: c for c in clients()}
    selected = {m['address'] for m in item['members']}
    assert all(after[a]['workspace']['name'] == 'special:martin-hidden' for a in selected)
    assert all(after[a]['workspace']['id'] == before[a]['workspace']['id'] for a in before if a not in selected)
    request('restore', id=bundle_id)
    wait(lambda f: f['items'][0]['hiddenCount'] == 0)
    time.sleep(.5)
    after = {c['address']: c for c in clients()}
    for a in selected:
        assert after[a]['workspace']['id'] == before[a]['workspace']['id']
        assert after[a]['at'] == before[a]['at'], (after[a]['at'], before[a]['at'])
        assert after[a]['size'] == before[a]['size']
    print('PASS hide/restore: group membership, untouched outsider, original placement', flush=True)
    (home / '.config/martin/missions.json').write_text(json.dumps({'Bundle destination': {'goal': '', 'created': 1}}))
    ipc('previewReloadMissions'); time.sleep(.3)
    request('move', id=bundle_id, mission='Bundle destination')
    time.sleep(.5)
    after = {c['address']: c for c in clients()}
    assert all(after[a]['workspace']['name'] == 'Bundle destination' for a in selected)
    assert all(after[a]['at'] == before[a]['at'] and after[a]['size'] == before[a]['size'] for a in selected)
    print('PASS mission move: both windows move and retain arrangement', flush=True)
    # Add a second isolated headless display and verify proportional group movement.
    run(['hyprctl', 'output', 'create', 'headless', 'BUNDLE-SECOND'])
    run(['hyprctl', 'keyword', 'monitor', 'BUNDLE-SECOND,1280x720@60,1536x0,1'])
    time.sleep(.5)
    request('monitor', id=bundle_id, monitor='BUNDLE-SECOND')
    time.sleep(.5)
    after = {c['address']: c for c in clients()}
    second = next(m for m in json.loads(run(['hyprctl', 'monitors', '-j'])) if m['name'] == 'BUNDLE-SECOND')
    assert all(after[a]['monitor'] == second['id'] for a in selected)
    ordered = list(selected)
    assert abs((after[ordered[0]]['at'][0] - after[ordered[1]]['at'][0]) - (before[ordered[0]]['at'][0] - before[ordered[1]]['at'][0])) <= 2, {'before': [before[a]['at'] for a in ordered], 'after': [after[a]['at'] for a in ordered], 'sizes': [after[a]['size'] for a in ordered], 'form': form()}
    print('PASS monitor move: target display and relative placement', flush=True)
    # Render the shared bundle sheet with each realm's actual theme.
    for realm in ['halo', 'monolith', 'solace', 'vanguard', 'atlas', 'tide', 'observatory']:
        config = home / '.config/martin/os'
        shutil.copy2(ROOT / 'identity/themes' / realm / 'shell/theme.json', config / 'theme.json')
        ipc('dismiss'); ipc('bundles'); time.sleep(.6)
        assert form()['open']
        run(['grim', str(out / (realm + '.png'))])
    run(['wtype', '-k', 'Escape']); time.sleep(.3)
    assert not form()['open'] or not json.loads(ipc('bundleForm'))['open']
    print('PASS seven realm renders and keyboard dismissal', flush=True)
    # Re-open to refresh the form, then close a member and verify pruning.
    ipc('bundles')
    closed = next(m['address'] for m in item['members'])
    run(['hyprctl', 'dispatch', 'closewindow', 'address:' + closed])
    wait(lambda f: f['items'][0]['count'] == 1)
    request('delete', id=bundle_id)
    wait(lambda f: not f['items'])
    assert len([c for c in clients() if c['initialClass'] == 'martin-bundle-qa']) == 2
    print('PASS closed-member pruning and dissolve leaves windows open', flush=True)
finally:
    ipc('dismiss')
    for proc in procs:
        if proc.poll() is None: proc.terminate()
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
