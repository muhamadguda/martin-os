"""Named live app pockets that can be pulled into the current mission.

Pocket windows park in private special workspaces, remain running, and remember
their last floating size. Release brings a window back into the current mission.
Names/layout persist; live membership is scoped to the compositor session.
"""
from martin.host import fcntl
import json
import re
import subprocess
import sys
import time
import uuid
from martin import window_bundles as W
from martin.clear_desk import session


def logical(screen):
    w, h = screen['width'], screen['height']
    if screen.get('transform', 0) % 2: w, h = h, w
    return w / screen.get('scale', 1), h / screen.get('scale', 1)


def layout(client, screen):
    w, h = logical(screen)
    return dict(width=min(2, client['size'][0] / w), height=min(2, client['size'][1] / h),
                x=min(1, max(0, (client['at'][0] - screen['x']) / w)), y=min(1, max(0, (client['at'][1] - screen['y']) / h)))


def placement(pocket, screen):
    w, h = logical(screen)
    saved = pocket.get('layout', {})
    width = min(w - 32, max(230, w * saved.get('width', .55)))
    height = min(h - 136, max(120, h * saved.get('height', .6)))
    x = screen['x'] + min(w - width - 16, max(16, w * saved.get('x', .4)))
    y = screen['y'] + min(h - height - 90, max(46, h * saved.get('y', .15)))
    return [x, y], [width, height]


def validate(state):
    if not isinstance(state, dict) or state.get('schema') != 1 or not isinstance(state.get('items'), list) or len(state['items']) > 10:
        raise ValueError('Saved pockets could not be read.')
    for item in state['items']:
        if not isinstance(item, dict) or not re.fullmatch(r'[0-9a-f]{32}', str(item.get('id', ''))) or not isinstance(item.get('name'), str):
            raise ValueError('A saved pocket is invalid.')
        if item.get('member') is not None and (not isinstance(item['member'], dict) or set(item['member']) != {'address', 'pid', 'initialClass'}):
            raise ValueError('A saved pocket window is invalid.')
        if not isinstance(item.get('layout', {}), dict) or any(type(value) not in (int, float) or not 0 <= value <= 2 for value in item.get('layout', {}).values()):
            raise ValueError('A saved pocket layout is invalid.')


def member(item, clients):
    return next((c for c in clients if W.matches(item.get('member'), c)), None)


def result(state, clients, text='', ok=True):
    workspace = json.loads(W.call('activeworkspace', '-j'))
    items = []
    for item in state['items']:
        c = member(item, clients)
        items.append(dict(item, available=bool(c), shown=bool(c and not c['workspace']['name'].startswith('special:')), here=bool(c and c['workspace']['id'] == workspace.get('id')),
                          title=c.get('title', '') if c else 'Choose an open window'))
    return dict(ok=ok, items=items, version=state['version'], text=text,
                clients=[dict(W.identity(c), title=c.get('title', ''), workspace=c['workspace']) for c in clients
                         if not c['workspace']['name'].startswith('special:') or c['workspace']['name'].startswith('special:martin-pocket-')])


def handle(request):
    folder = W.directory(); folder.mkdir(parents=True, exist_ok=True)
    lockpath = folder / 'bundles.lock'
    if folder.is_symlink() or lockpath.is_symlink(): raise ValueError('Pocket storage is unavailable.')
    with lockpath.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return locked(request, folder)


def locked(request, folder):
    path = folder / 'pockets.json'; key = session()
    state = W.read(path, dict(schema=1, session=key, version='missing', items=[])); validate(state)
    clients = json.loads(W.call('clients', '-j'))
    changed = False
    if state.get('session') != key:
        state['session'] = key
        for item in state['items']: item['member'] = None
        changed = True
    for item in state['items']:
        if item.get('member') and not member(item, clients): item['member'] = None; changed = True
    if changed:
        state['version'] = uuid.uuid4().hex; W.write(path, state)
    action = request.get('action', 'list')
    if action == 'list': return result(state, clients)
    if request.get('version') != state['version']:
        return result(state, clients, 'Pockets changed. Review the refreshed list and try again.', False)
    desk = W.read(folder / 'clear-desk.json', {})
    if not isinstance(desk, dict): raise ValueError('The desk-view settings are invalid.')
    if desk.get('active') and desk.get('session') == key:
        raise ValueError('Return from clear desk before changing pockets.')
    item = next((p for p in state['items'] if p['id'] == request.get('id')), None)
    if action == 'save':
        name = request.get('name')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40: raise ValueError('Name this pocket with 1–40 characters.')
        if any(p['name'].casefold() == name.strip().casefold() and p is not item for p in state['items']): raise ValueError('That pocket name is already used.')
        c = next((c for c in clients if W.matches(request.get('member'), c)), None)
        if not c: raise ValueError('Select an open window.')
        if c.get('fullscreen') or c.get('pinned'): raise ValueError('Exit fullscreen or unpin this window first.')
        owner = next((p for p in state['items'] if W.matches(p.get('member'), c)), None)
        if owner and owner is not item: raise ValueError('This window already belongs to another pocket.')
        if item and item.get('member') and not W.matches(item['member'], c): raise ValueError('Release this pocket before choosing a different window.')
        if c['workspace']['name'].startswith('special:') and owner is not item: raise ValueError('Restore this window first.')
        bundles = W.read(folder / 'bundles.json', dict(schema=1, items=[])); W.validate_store(bundles)
        if bundles.get('session') == key and any(W.identity(c) in b['members'] for b in bundles['items']): raise ValueError('Remove this window from its bundle before making it a pocket.')
        if not item:
            if len(state['items']) >= 10: raise ValueError('The pocket library supports 10 pockets.')
            item = dict(id=uuid.uuid4().hex, layout=dict(width=.55, height=.6, x=.4, y=.15), originalFloating=c['floating'])
            state['items'].append(item)
        if not item.get('member'): item['originalFloating'] = c['floating']
        item.update(name=name.strip(), member=W.identity(c))
        state['version'] = uuid.uuid4().hex; W.write(path, state)
        reply = result(state, clients, 'Pocket saved. Use its edge button to pull it out or put it away.')
        reply['savedId'] = item['id']; return reply
    if not item: raise ValueError('Choose a pocket.')
    c = member(item, clients)
    commands = []
    if action in ('toggle', 'hide', 'release'):
        if not c:
            if action == 'release':
                state['items'].remove(item)
            else: raise ValueError('This app closed. Edit the pocket to choose an open window.')
        else:
            if c.get('fullscreen'): raise ValueError('Exit fullscreen before using this pocket.')
            monitors = json.loads(W.call('monitors', '-j'))
            workspace = json.loads(W.call('activeworkspace', '-j'))
            screen = next((m for m in monitors if m['id'] == workspace.get('monitorID')), None)
            if not screen: screen = next((m for m in monitors if m.get('focused')), None)
            if not screen: raise ValueError('The current display is unavailable.')
            shown_here = c['workspace']['id'] == workspace['id']
            if action == 'hide' or action == 'toggle' and shown_here:
                previous_screen = next((m for m in monitors if m['id'] == c['monitor']), screen)
                item['layout'] = layout(c, previous_screen)
                commands.append('dispatch movetoworkspacesilent special:martin-pocket-' + item['id'] + ',address:' + c['address'])
                text = 'Pocket put away.'
            else:
                target = W.selector(workspace)
                at, size = placement(item, screen)
                commands.append('dispatch movetoworkspacesilent ' + target + ',address:' + c['address'])
                commands.extend(W.geometry_commands(c, at, size, item.get('originalFloating', True) if action == 'release' else True))
                commands.append('dispatch focuswindow address:' + c['address'])
                text = 'Pocket released into this mission.' if action == 'release' else 'Pocket ready.'
            if action == 'release': state['items'].remove(item)
    else: raise ValueError('Unknown pocket action.')
    state['version'] = uuid.uuid4().hex
    if action != 'release': W.write(path, state)
    if commands:
        output = W.call('--batch', ';'.join(commands))
        if any(line.strip() not in ('', 'ok') for line in output.splitlines()):
            if action == 'release': state = W.read(path, {})
            return result(state, json.loads(W.call('clients', '-j')), 'A pocket operation did not finish. Review the window before retrying.', False)
    if action == 'release': W.write(path, state)
    time.sleep(.12)
    return result(state, json.loads(W.call('clients', '-j')), text if c else 'Empty pocket removed.')


def main():
    try:
        raw = sys.stdin.read(64001)
        if len(raw) > 64000: raise ValueError('Pocket request is too large.')
        request = json.loads(raw or '{}')
        if not isinstance(request, dict): raise ValueError('Invalid pocket request.')
        reply = handle(request)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as error: reply = dict(ok=False, text=str(error))
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == '__main__': main()
