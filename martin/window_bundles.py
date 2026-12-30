"""Named groups of live Hyprland windows, independent of the Martin daemon.

Membership is scoped to a compositor session and checked against address, PID and
initial application class before every operation. No application is reopened.
The shell sends one bounded JSON request on stdin; stdout is one JSON response.
"""
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

HIDDEN = 'special:martin-hidden'


def directory():
    return Path.home() / '.config/martin/os'


def call(*args):
    result = subprocess.run(['hyprctl', *args], capture_output=True, text=True, timeout=5)
    if result.returncode:
        raise ValueError('The window manager could not complete this request.')
    return result.stdout


def read(path, default):
    if path.is_symlink():
        raise ValueError('Window settings must be regular files.')
    try:
        if path.stat().st_size > 1_000_000:
            raise ValueError('Window settings are too large.')
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def write(path, value):
    if path.is_symlink():
        raise ValueError('Window settings must be regular files.')
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as out:
            json.dump(value, out, ensure_ascii=False, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def identity(client):
    return {key: client.get(key) for key in ('address', 'pid', 'initialClass')}


def matches(member, client):
    return identity(client) == member and bool(client.get('pid')) and bool(re.fullmatch(r'0x[0-9a-fA-F]+', client.get('address', '')))


def selector(workspace):
    name = str(workspace.get('name', ''))
    if name.isdigit() and int(name) > 0:
        return name
    if not name or name.startswith('special:') or re.search(r'[\r\n,;]', name):
        raise ValueError('Choose an ordinary mission.')
    return 'name:' + name


def live_members(bundle, clients):
    return [client for member in bundle['members'] for client in clients if matches(member, client)]


def validate_store(state):
    if not isinstance(state, dict) or state.get('schema') != 1 or not isinstance(state.get('items'), list) or len(state['items']) > 30:
        raise ValueError('Saved bundles could not be read.')
    for item in state['items']:
        if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not isinstance(item.get('name'), str) or not isinstance(item.get('members'), list) or len(item['members']) > 30 or not isinstance(item.get('hidden', {}), dict):
            raise ValueError('A saved bundle is invalid.')
        if any(not isinstance(member, dict) or set(member) != {'address', 'pid', 'initialClass'} for member in item['members']):
            raise ValueError('A saved window identity is invalid.')


def geometry_commands(client, at=None, size=None, floating=None):
    address = 'address:' + client['address']
    at, size = at or client['at'], size or client['size']
    commands = ['dispatch setfloating ' + address,
                'dispatch resizewindowpixel exact ' + ' '.join(str(round(v)) for v in size) + ',' + address,
                'dispatch movewindowpixel exact ' + ' '.join(str(round(v)) for v in at) + ',' + address]
    if floating is False:
        commands.append('dispatch settiled ' + address)
    return commands


def translated(clients, screen):
    """Fit the entire group's bounding box without changing relative placement."""
    left = min(c['at'][0] for c in clients)
    top = min(c['at'][1] for c in clients)
    width = max(c['at'][0] + c['size'][0] for c in clients) - left
    height = max(c['at'][1] + c['size'][1] for c in clients) - top
    available_w, available_h = screen['width'] / screen.get('scale', 1) - 32, screen['height'] / screen.get('scale', 1) - 136
    factor = min(1, available_w / width, available_h / height)
    if any(c['size'][0] * factor < 160 or c['size'][1] * factor < 90 for c in clients):
        raise ValueError('This bundle is too large for that display. Resize its windows first.')
    x = screen['x'] + (screen['width'] / screen.get('scale', 1) - width * factor) / 2
    y = screen['y'] + 46 + (available_h - height * factor) / 2
    return [(c, [x + (c['at'][0] - left) * factor, y + (c['at'][1] - top) * factor],
             [c['size'][0] * factor, c['size'][1] * factor]) for c in clients]


def response(state, clients, monitors, text='', ok=True):
    items = []
    for bundle in state['items']:
        members = live_members(bundle, clients)
        items.append(dict(bundle, count=len(members), hiddenCount=sum(c['workspace']['name'] == HIDDEN for c in members)))
    return dict(ok=ok, items=items, clients=[dict(identity(c), title=c.get('title', ''), workspace=c['workspace'],
                hidden=c['workspace']['name'] == HIDDEN, floating=c.get('floating', False)) for c in clients
                if not c['workspace']['name'].startswith('special:') or c['workspace']['name'] == HIDDEN],
                monitors=monitors, version=state['version'], text=text)


def handle(request):
    folder = directory()
    folder.mkdir(parents=True, exist_ok=True)
    lockpath = folder / 'bundles.lock'
    if folder.is_symlink() or lockpath.is_symlink():
        raise ValueError('Bundle storage is unavailable.')
    with lockpath.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return locked(request, folder)


def locked(request, folder):
    clients = json.loads(call('clients', '-j'))
    monitors = json.loads(call('monitors', '-j'))
    session = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not session:
        instances = json.loads(call('instances', '-j'))
        if len(instances) != 1:
            raise ValueError('The active desktop session is ambiguous.')
        session = instances[0]['instance']
    path = folder / 'bundles.json'
    state = read(path, dict(schema=1, session=session, version='missing', items=[]))
    validate_store(state)
    changed = False
    if state.get('session') != session:
        state.update(session=session)
        for bundle in state['items']:
            bundle.update(members=[], hidden={})
        changed = True
    for bundle in state['items']:
        members = [identity(c) for c in live_members(bundle, clients)]
        hidden = {key: value for key, value in bundle.get('hidden', {}).items() if any(c['address'] == key and c['workspace']['name'] == HIDDEN for c in live_members(bundle, clients))}
        if bundle['members'] != members or bundle.get('hidden', {}) != hidden:
            bundle.update(members=members, hidden=hidden)
            changed = True
    if changed:
        state['version'] = uuid.uuid4().hex
        write(path, state)
    action = request.get('action', 'list')
    if action == 'list':
        return response(state, clients, monitors)
    if request.get('version') != state['version']:
        return response(state, clients, monitors, 'Windows or bundles changed. Review the refreshed list and try again.', False)
    bundle = next((item for item in state['items'] if item['id'] == request.get('id')), None)
    if action in ('save', 'delete'):
        if action == 'delete':
            if not bundle:
                raise ValueError('Choose a bundle.')
            state['items'].remove(bundle)
            text = 'Bundle dissolved. Its windows remain open.'
        else:
            name = request.get('name', '')
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
                raise ValueError('Name this bundle with 1–60 characters.')
            if any(b['name'].casefold() == name.strip().casefold() and b is not bundle for b in state['items']):
                raise ValueError('A bundle already has that name.')
            selected = request.get('members')
            if not isinstance(selected, list) or not 1 <= len(selected) <= 30:
                raise ValueError('Select 1–30 live windows.')
            members = [c for c in clients if any(matches(m, c) for m in selected)]
            if len(members) != len(selected):
                raise ValueError('A selected window closed or changed. Refresh the list.')
            if any(c['workspace']['name'].startswith('special:') and c['workspace']['name'] != HIDDEN for c in members):
                raise ValueError('Scratch windows cannot join a bundle.')
            occupied = [m for b in state['items'] if b is not bundle for m in b['members']]
            if any(identity(c) in occupied for c in members):
                raise ValueError('A window can belong to one bundle. Remove it from its current bundle first.')
            pockets = read(folder / 'pockets.json', {})
            if not isinstance(pockets, dict) or not isinstance(pockets.get('items', []), list):
                raise ValueError('Pocket settings could not be read.')
            if pockets.get('session') == session and any(identity(c) == p.get('member') for p in pockets.get('items', []) for c in members):
                raise ValueError('Release this app from its pocket before adding it to a bundle.')
            if not bundle:
                if len(state['items']) >= 30:
                    raise ValueError('The bundle library supports 30 bundles.')
                bundle = dict(id=uuid.uuid4().hex, hidden={})
                state['items'].append(bundle)
            bundle.update(name=name.strip(), members=[identity(c) for c in members])
            text = 'Saved ' + bundle['name'] + '.'
        state['version'] = uuid.uuid4().hex
        write(path, state)
        reply = response(state, clients, monitors, text)
        if action == 'save':
            reply['savedId'] = bundle['id']
        return reply
    if not bundle:
        raise ValueError('Choose a bundle.')
    members = live_members(bundle, clients)
    if not members:
        raise ValueError('This bundle has no live windows. Edit it to select windows.')
    settingspath = folder / 'windows.json'
    settings = read(settingspath, {})
    if not isinstance(settings, dict) or not isinstance(settings.get('minimized', {}), dict) or not isinstance(settings.get('missions', {}), dict):
        raise ValueError('Window settings could not be read.')
    minimized = settings.setdefault('minimized', {})
    commands = []
    if action == 'hide':
        for c in members:
            if c['workspace']['name'] == HIDDEN:
                continue
            if c.get('fullscreen') or c['workspace']['name'].startswith('special:'):
                raise ValueError('Exit fullscreen before hiding this bundle.')
            target = selector(c['workspace'])
            bundle['hidden'][c['address']] = dict(identity(c), workspace=target, at=c['at'], size=c['size'], floating=c['floating'])
            minimized['address:' + c['address']] = target
            commands.append('dispatch movetoworkspacesilent ' + HIDDEN + ',address:' + c['address'])
        text = 'Put away ' + bundle['name'] + '.'
    elif action == 'restore':
        for c in members:
            if c['workspace']['name'] != HIDDEN:
                continue
            old = bundle['hidden'].get(c['address'])
            target = minimized.get('address:' + c['address'], old['workspace'] if old else '1')
            # Validate even stored selectors before composing a batch.
            target = selector({'name': target[5:] if target.startswith('name:') else target})
            commands.append('dispatch movetoworkspacesilent ' + target + ',address:' + c['address'])
            if old:
                commands.extend(geometry_commands(c, old['at'], old['size'], old['floating']))
            minimized.pop('address:' + c['address'], None)
        bundle['hidden'] = {}
        text = 'Restored ' + bundle['name'] + ' to its original missions.'
    elif action in ('move', 'monitor'):
        if any(c['workspace']['name'].startswith('special:') or c.get('fullscreen') for c in members):
            raise ValueError('Restore the bundle and exit fullscreen before moving it.')
        if action == 'move':
            target = selector({'name': request.get('mission', '')})
            if target.startswith('name:'):
                metadata = read(Path.home() / '.config/martin/missions.json', {})
                if target[5:] not in metadata and not any(c['workspace']['name'] == target[5:] for c in clients):
                    raise ValueError('That mission is no longer available.')
            screens = {c['monitor'] for c in members}
            if len(screens) != 1:
                raise ValueError('Bring the bundle onto one display before moving it to a mission.')
            label = 'Home' if target == '1' else 'Space ' + target if target.isdigit() else target[5:]
            settings['missions'][label] = 'free'
            for c in members:
                commands.append('dispatch movetoworkspacesilent ' + target + ',address:' + c['address'])
                commands.extend(geometry_commands(c))
            text = 'Moved ' + bundle['name'] + '. Destination uses free windows to preserve the arrangement.'
        else:
            screen = next((s for s in monitors if s['name'] == request.get('monitor')), None)
            if not screen:
                raise ValueError('That display disconnected. Choose another display.')
            for c, at, size in translated(members, screen):
                commands.append('dispatch movetoworkspacesilent ' + str(screen['activeWorkspace']['id']) + ',address:' + c['address'])
                commands.extend(geometry_commands(c, at, size))
            ws = screen['activeWorkspace']
            target = selector(ws)
            label = 'Home' if target == '1' else 'Space ' + target if target.isdigit() else target[5:]
            settings['missions'][label] = 'free'
            text = 'Moved ' + bundle['name'] + ' to ' + screen['name'] + '.'
    else:
        raise ValueError('Unknown bundle action.')
    # Persist return locations before hiding. Failed/partial dispatches remain recoverable.
    state['version'] = uuid.uuid4().hex
    write(path, state)
    write(settingspath, settings)
    if commands:
        output = call('--batch', ';'.join(commands))
        if any(line.strip() not in ('', 'ok') for line in output.splitlines()):
            return response(state, json.loads(call('clients', '-j')), monitors, 'Some windows could not be moved. Review their positions before retrying.', False)
    time.sleep(.12)
    reply = response(state, json.loads(call('clients', '-j')), monitors, text)
    reply['windowSettings'] = settings
    return reply


def main():
    try:
        raw = sys.stdin.read(64_001)
        if len(raw) > 64_000:
            raise ValueError('Bundle request is too large.')
        request = json.loads(raw or '{}')
        if not isinstance(request, dict):
            raise ValueError('Invalid bundle request.')
        reply = handle(request)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        reply = dict(ok=False, text=str(error))
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == '__main__':
    main()
