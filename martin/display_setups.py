"""Saved display layouts with workspace/window placement and independent rollback.

Layouts are captured from the running compositor, never synthesized by a model.
Only matching connected output identities can receive a saved layout. Each trial
has a detached watchdog; confirmation marks a setup eligible for opt-in hotplug
restoration. Runtime monitor rules leave user Hyprland config files untouched.
"""
from martin.host import fcntl
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import uuid
from martin import window_bundles as W
from martin.clear_desk import session


def topology(monitors):
    identities = [{key: m.get(key, '') for key in ('name', 'make', 'model', 'serial', 'description')} for m in monitors]
    return hashlib.sha256(json.dumps(sorted(identities, key=lambda m: m['name']), sort_keys=True).encode()).hexdigest()


def capture():
    monitors = json.loads(W.call('monitors', '-j'))
    clients = json.loads(W.call('clients', '-j'))
    screens = {m['id']: m['name'] for m in monitors}
    return dict(session=session(), topology=topology(monitors), monitors=monitors,
                windows=[dict(identity=W.identity(c), monitor=screens[c['monitor']], workspace=c['workspace'],
                              at=c['at'], size=c['size'], floating=c['floating']) for c in clients
                         if c['monitor'] in screens and not c['workspace']['name'].startswith('special:') and not c.get('fullscreen')],
                workspaces=json.loads(W.call('workspaces', '-j')))


def monitor_rule(m):
    if not re.fullmatch(r'[\w.-]+', m['name']): raise ValueError('This display name is unsupported.')
    for key in ('width', 'height', 'x', 'y', 'transform'):
        if type(m.get(key)) is not int: raise ValueError('The saved display geometry is invalid.')
    if not 320 <= m['width'] <= 16384 or not 240 <= m['height'] <= 16384 or not 0 <= m['transform'] <= 7:
        raise ValueError('The saved display mode is invalid.')
    scale, rate = m.get('scale'), m.get('refreshRate')
    if type(scale) not in (int, float) or not .5 <= scale <= 4 or type(rate) not in (int, float) or not 20 <= rate <= 1000:
        raise ValueError('The saved display scale or refresh rate is invalid.')
    return f"{m['name']},{m['width']}x{m['height']}@{rate:.5f},{m['x']}x{m['y']},{scale},transform,{m['transform']}"


def restore(snapshot):
    validate_snapshot(snapshot)
    current = json.loads(W.call('monitors', 'all', '-j'))
    names = {m['name'] for m in current}
    # Restore every still-connected output even if topology changed during a trial.
    for monitor in snapshot['monitors']:
        if monitor['name'] in names: W.call('keyword', 'monitor', monitor_rule(monitor))
    time.sleep(.15)
    available = {m['name'] for m in json.loads(W.call('monitors', '-j'))}
    commands = []
    existing = {w['name'] for w in json.loads(W.call('workspaces', '-j'))}
    for workspace in snapshot.get('workspaces', []):
        if workspace.get('monitor') in available and workspace['name'] in existing and not workspace['name'].startswith('special:'):
            commands.extend(['dispatch workspace ' + W.selector(workspace),
                             'dispatch movecurrentworkspacetomonitor ' + workspace['monitor']])
    if snapshot.get('session') == session():
        clients = json.loads(W.call('clients', '-j'))
        for saved in snapshot.get('windows', []):
            c = next((c for c in clients if W.matches(saved['identity'], c)), None)
            if c and saved['monitor'] in available and saved['floating'] and not c.get('fullscreen'):
                commands.append('dispatch movetoworkspacesilent ' + W.selector(saved['workspace']) + ',address:' + c['address'])
                commands.extend(W.geometry_commands(c, saved['at'], saved['size']))
    for monitor in snapshot['monitors']:
        if monitor['name'] in available:
            commands.extend(['dispatch focusmonitor ' + monitor['name'], 'dispatch workspace ' + W.selector(monitor['activeWorkspace'])])
    focused = next((m for m in snapshot['monitors'] if m.get('focused') and m['name'] in available), None)
    if focused: commands.append('dispatch focusmonitor ' + focused['name'])
    if commands:
        output = W.call('--batch', ';'.join(commands))
        if any(line.strip() not in ('', 'ok') for line in output.splitlines()): raise ValueError('Display placement only partially completed. Review the layout.')


def validate_snapshot(snapshot):
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('monitors'), list) or not 1 <= len(snapshot['monitors']) <= 16:
        raise ValueError('The saved display snapshot is invalid.')
    for m in snapshot['monitors']:
        monitor_rule(m); W.selector(m['activeWorkspace'])
    for workspace in snapshot.get('workspaces', []):
        if not workspace['name'].startswith('special:'): W.selector(workspace)
    for window in snapshot.get('windows', []):
        W.selector(window['workspace'])
        if type(window.get('floating')) is not bool or any(not isinstance(window.get(k), list) or len(window[k]) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in window[k]) for k in ('at', 'size')):
            raise ValueError('The saved window placement is invalid.')


def validate(state):
    if not isinstance(state, dict) or state.get('schema') != 1 or type(state.get('automatic')) is not bool or not isinstance(state.get('items'), list) or len(state['items']) > 20:
        raise ValueError('Saved display setups could not be read.')
    for item in state['items']:
        if not isinstance(item, dict) or not re.fullmatch(r'[a-f0-9]{32}', str(item.get('id', ''))) or not isinstance(item.get('name'), str) or not isinstance(item.get('snapshot'), dict): raise ValueError('A saved setup is invalid.')
        validate_snapshot(item['snapshot'])


def folder():
    path = W.directory(); path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or (path / 'displays.lock').is_symlink(): raise ValueError('Display setup storage is unavailable.')
    return path


def status(state, pending, monitors, text='', ok=True):
    signature = topology(monitors)
    return dict(ok=ok, items=[dict(id=p['id'], name=p['name'], confirmed=p.get('confirmed', False),
                matches=p['snapshot']['topology'] == signature,
                displays=[dict(name=m['name'], width=m['width'], height=m['height'], x=m['x'], y=m['y'], scale=m['scale'], transform=m['transform']) for m in p['snapshot']['monitors']]) for p in state['items']],
                automatic=state['automatic'], version=state['version'], topology=signature,
                pending=pending if pending.get('active') else {}, monitors=monitors, text=text or pending.get('error', ''))


def handle(request):
    root = folder()
    with (root / 'displays.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return locked(request, root)


def locked(request, root):
    path, trialpath = root / 'displays.json', root / 'display-trial.json'
    state = W.read(path, dict(schema=1, version='missing', automatic=False, items=[])); validate(state)
    pending = W.read(trialpath, {})
    if not isinstance(pending, dict): raise ValueError('The display trial receipt is invalid.')
    monitors = json.loads(W.call('monitors', '-j'))
    if pending.get('session') != session(): pending = {}
    action = request.get('action', 'list')
    if action == 'list': return status(state, pending, monitors)
    if request.get('version') != state['version']: return status(state, pending, monitors, 'Display setups changed. Review the refreshed list and try again.', False)
    item = next((p for p in state['items'] if p['id'] == request.get('id')), None)
    if action in ('keep', 'revert'):
        if not pending.get('active') or request.get('trial') != pending['id']: raise ValueError('That display trial is no longer active.')
        if action == 'revert':
            restore(pending['before']); text = 'Previous display setup restored.'
        else:
            if time.time() >= pending['deadline']: raise ValueError('The trial expired; restoring the previous setup.')
            item = next((p for p in state['items'] if p['id'] == pending['setup']), None)
            if not item: raise ValueError('The tested setup is no longer available.')
            item['confirmed'] = True; text = 'Display setup kept.'
        pending['active'] = False; W.write(trialpath, pending)
    elif pending.get('active'):
        raise ValueError('Keep or revert the current display trial first.')
    elif action == 'save':
        name = request.get('name')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60: raise ValueError('Name this setup with 1–60 characters.')
        if any(p['name'].casefold() == name.strip().casefold() and p is not item for p in state['items']): raise ValueError('That setup name is already used.')
        if not item:
            if len(state['items']) >= 20: raise ValueError('The setup library supports 20 layouts.')
            item = dict(id=uuid.uuid4().hex); state['items'].append(item)
        item.update(name=name.strip(), snapshot=capture(), confirmed=False)
        text = 'Saved the current display layout. Apply and keep it once to enable automatic restore.'
    elif action == 'delete':
        if not item: raise ValueError('Choose a setup.')
        state['items'].remove(item); text = 'Saved setup removed. Current displays stay as they are.'
    elif action == 'automatic':
        if type(request.get('enabled')) is not bool: raise ValueError('Choose automatic restoration on or off.')
        state['automatic'] = request['enabled']; text = 'Automatic restore ' + ('enabled.' if state['automatic'] else 'disabled.')
    elif action in ('apply', 'hotplug'):
        desk = W.read(root / 'clear-desk.json', {})
        if desk.get('active') and desk.get('session') == session(): raise ValueError('Return from clear desk before changing display setups.')
        if action == 'hotplug':
            if not state['automatic']: return status(state, pending, monitors)
            item = next((p for p in reversed(state['items']) if p.get('confirmed') and p['snapshot']['topology'] == topology(monitors)), None)
            if not item: return status(state, pending, monitors, 'No confirmed setup matches these displays.')
        if not item or item['snapshot']['topology'] != topology(monitors): raise ValueError('Connect the displays used by this setup first.')
        before = capture()
        pending = dict(id=uuid.uuid4().hex, setup=item['id'], session=session(), active=True,
                       deadline=time.time()+20, before=before)
        W.write(trialpath, pending)
        # The watchdog runs outside the shell process and always receives the same
        # compositor environment. It owns no user applications.
        subprocess.Popen([sys.executable, '-m', 'martin.display_setups', 'watchdog', pending['id']],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try: restore(item['snapshot'])
        except (ValueError, OSError, subprocess.TimeoutExpired):
            restore(before); pending['active'] = False; W.write(trialpath, pending)
            raise ValueError('The saved setup could not be applied. Previous layout restored.')
        text = 'Keep this setup within 20 seconds, or it will revert automatically.'
    else: raise ValueError('Unknown display-setup action.')
    state['version'] = uuid.uuid4().hex; W.write(path, state)
    return status(state, pending, json.loads(W.call('monitors', '-j')), text)


def watchdog(trial):
    root = folder()
    for _ in range(50):
        time.sleep(.5)
        with (root / 'displays.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            pending = W.read(root / 'display-trial.json', {})
            if not pending.get('active') or pending.get('id') != trial or pending.get('session') != session(): return
            if time.time() < pending['deadline']: continue
            try:
                restore(pending['before'])
                pending['active'] = False; pending['reverted'] = True; W.write(root / 'display-trial.json', pending)
            except (ValueError, OSError, subprocess.TimeoutExpired):
                pending['error'] = 'Automatic rollback could not finish; use Revert in display setups.'
                W.write(root / 'display-trial.json', pending)
            return


def main():
    if len(sys.argv) == 3 and sys.argv[1] == 'watchdog': return watchdog(sys.argv[2])
    try:
        raw = sys.stdin.read(64001)
        if len(raw) > 64000: raise ValueError('Display request is too large.')
        request = json.loads(raw or '{}')
        if not isinstance(request, dict): raise ValueError('Invalid display request.')
        reply = handle(request)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as error: reply = dict(ok=False, text=str(error))
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == '__main__': main()
