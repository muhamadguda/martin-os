"""A temporary fullscreen view that leaves the underlying window layout intact.

For bundles, cycle between members in the same mission/display. Only the active
member receives a compositor fullscreen override; its original compositor and
client fullscreen states are restored on switch/return. Durable session receipts
keep Return available after a shell restart. No windows move, close, or relaunch.
"""
from martin.host import fcntl
import json
import os
import subprocess
import sys
import time
from martin import window_bundles as W


def session():
    key = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if key: return key
    instances = json.loads(W.call('instances', '-j'))
    if len(instances) != 1: raise ValueError('The desktop session is ambiguous.')
    return instances[0]['instance']


def fullscreen(client, internal, external):
    if type(internal) is not int or type(external) is not int or internal not in (0, 1, 2, 3) or external not in (0, 1, 2, 3):
        raise ValueError('The saved fullscreen state is invalid.')
    output = W.call('--batch', 'dispatch focuswindow address:' + client['address'] +
                    ';dispatch fullscreenstate ' + str(internal) + ' ' + str(external) + ' set')
    if any(line.strip() not in ('', 'ok') for line in output.splitlines()):
        raise ValueError('The desktop could not change this window view. Return remains available.')
    for _ in range(20):
        time.sleep(.05)
        live = next((c for c in json.loads(W.call('clients', '-j')) if W.matches(W.identity(client), c)), None)
        if not live: return
        if live.get('fullscreen', 0) == internal and live.get('fullscreenClient', 0) == external: return
    raise ValueError('The window view could not be verified. Return remains available.')


def live_entry(entry, clients):
    return next((c for c in clients if W.matches(entry['identity'], c)), None)


def result(receipt, clients, message=''):
    members = [dict(identity=e['identity'], title=c.get('title', c.get('initialClass', 'App')))
               for e in receipt.get('members', []) if (c := live_entry(e, clients))]
    return dict(ok=True, active=receipt.get('active', False), members=members,
                current=receipt.get('current', ''), title=receipt.get('title', ''),
                screen=receipt.get('screen', ''), text=message)


def handle(request):
    folder = W.directory()
    folder.mkdir(parents=True, exist_ok=True)
    lockpath = folder / 'bundles.lock'
    if folder.is_symlink() or lockpath.is_symlink(): raise ValueError('Desktop view storage is unavailable.')
    with lockpath.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return locked(request, folder)


def locked(request, folder):
    path = folder / 'clear-desk.json'
    key = session()
    receipt = W.read(path, {})
    if not isinstance(receipt, dict): raise ValueError('The saved desk view is invalid.')
    if receipt.get('session') != key: receipt = dict(session=key, active=False)
    clients = json.loads(W.call('clients', '-j'))
    current = next((e for e in receipt.get('members', []) if e['identity']['address'] == receipt.get('current')), None)
    if receipt.get('active') and (not current or not live_entry(current, clients)):
        receipt['active'] = False
        W.write(path, receipt)
    action = request.get('action', 'list')
    if action == 'list': return result(receipt, clients)
    if action == 'start':
        if receipt.get('active'): raise ValueError('Return to your desk before starting another clear view.')
        active = json.loads(W.call('activewindow', '-j'))
        if request.get('bundle'):
            state = W.read(folder / 'bundles.json', {})
            W.validate_store(state)
            bundle = next((b for b in state['items'] if b['id'] == request['bundle']), None)
            if not bundle or state.get('session') != key: raise ValueError('That bundle is no longer available.')
            chosen = W.live_members(bundle, clients)
            title = bundle['name']
        else:
            member = request.get('member')
            chosen = [c for c in clients if W.matches(member, c)] if isinstance(member, dict) else [c for c in clients if c['address'] == active.get('address')]
            title = chosen[0].get('title', 'Window') if chosen else ''
        if not chosen: raise ValueError('Select an open window first.')
        if any(c['workspace']['name'].startswith('special:') or c.get('pinned') for c in chosen):
            raise ValueError('Restore these windows into a mission before clearing the desk.')
        if len({(c['workspace']['id'], c['monitor']) for c in chosen}) != 1:
            raise ValueError('Move this bundle into one mission and display before clearing the desk.')
        # Changing one fullscreen window underneath another is ambiguous.
        if any(c.get('fullscreen') for c in clients if c not in chosen and c['workspace']['id'] == chosen[0]['workspace']['id']):
            raise ValueError('Exit the other fullscreen window before clearing this desk.')
        monitors = json.loads(W.call('monitors', '-j'))
        screen = next((m for m in monitors if m['id'] == chosen[0]['monitor']), None)
        focus = active if any(W.matches(W.identity(active), c) for c in clients) else chosen[0]
        receipt = dict(session=key, active=True, title=title, screen=screen['name'] if screen else '', focus=W.identity(focus),
                       current=chosen[0]['address'], members=[dict(identity=W.identity(c), workspace=c['workspace']['id'],
                       monitor=c['monitor'], internal=c.get('fullscreen', 0), external=c.get('fullscreenClient', 0)) for c in chosen])
        # Save before changing the compositor so failed starts still have a Return.
        W.write(path, receipt)
        fullscreen(chosen[0], 2, chosen[0].get('fullscreenClient', 0))
        return result(receipt, json.loads(W.call('clients', '-j')), 'Clear desk is on. Return restores the original layout.')
    if action not in ('return', 'next', 'previous'): raise ValueError('Unknown desk-view action.')
    if not receipt.get('active'): return result(receipt, clients, 'Your original desk is already available.')
    old = live_entry(current, clients)
    if old: fullscreen(old, current['internal'], current['external'])
    if action == 'return':
        focus = next((c for c in clients if W.matches(receipt.get('focus'), c)), None)
        if focus: W.call('dispatch', 'focuswindow', 'address:' + focus['address'])
        receipt['active'] = False
        W.write(path, receipt)
        return result(receipt, json.loads(W.call('clients', '-j')), 'Original desk restored.')
    entries = [e for e in receipt['members'] if live_entry(e, clients)]
    index = next(i for i, e in enumerate(entries) if e['identity']['address'] == receipt['current'])
    entry = entries[(index + (1 if action == 'next' else -1)) % len(entries)]
    target = live_entry(entry, clients)
    if target['workspace']['id'] != entry['workspace'] or target['monitor'] != entry['monitor']:
        receipt['active'] = False
        W.write(path, receipt)
        return result(receipt, clients, 'A bundle window moved. Your original desk is restored.')
    receipt['current'] = target['address']
    W.write(path, receipt)
    fullscreen(target, 2, entry['external'])
    return result(receipt, json.loads(W.call('clients', '-j')))


def main():
    try:
        raw = sys.stdin.read(64001)
        if len(raw) > 64000: raise ValueError('Desk request is too large.')
        request = json.loads(raw or '{}')
        if not isinstance(request, dict): raise ValueError('Invalid desk request.')
        reply = handle(request)
    except (ValueError, OSError, KeyError, TypeError, StopIteration, subprocess.TimeoutExpired) as error:
        reply = dict(ok=False, text=str(error))
    print(json.dumps(reply, ensure_ascii=False))


if __name__ == '__main__': main()
