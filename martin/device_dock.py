"""UDisks2 removable volumes with explicit, expiring mount/unmount review."""
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
import dbus
from martin.file_operations import directory, write

SERVICE = 'org.freedesktop.UDisks2'
BASE = '/org/freedesktop/UDisks2'
BLOCK = SERVICE + '.Block'
DRIVE = SERVICE + '.Drive'
FS = SERVICE + '.Filesystem'


def decode(value):
    return bytes(value).rstrip(b'\0').decode('utf-8', errors='replace')


def snapshot(bus):
    objects = dbus.Interface(bus.get_object(SERVICE, BASE), 'org.freedesktop.DBus.ObjectManager').GetManagedObjects(timeout=5)
    if len(objects) > 2000:
        raise ValueError('Too many storage devices to inspect.')
    rows = []
    for path, props in objects.items():
        if BLOCK not in props or FS not in props:
            continue
        b = props[BLOCK]; drive_path = str(b.get('Drive', '/'))
        d = objects.get(drive_path, {}).get(DRIVE, {})
        removable = bool(d.get('Removable') or d.get('MediaRemovable') or d.get('ConnectionBus') == 'usb')
        if not removable or b.get('HintSystem') or b.get('HintIgnore') or b.get('IdUsage') != 'filesystem':
            continue
        mounts = [decode(m) for m in props[FS].get('MountPoints', [])]
        # System mounts and storage containing the running HOME are never managed.
        protected = any(m == '/' or m in ('/boot', '/boot/efi', '/usr', '/var', '/home') or Path.home().is_relative_to(Path(m)) for m in mounts if m.startswith('/'))
        if protected:
            continue
        row = dict(id=str(path), device=decode(b.get('Device', [])), uuid=str(b.get('IdUUID', '')),
                   label=str(b.get('IdLabel') or d.get('Model') or 'Removable volume'),
                   filesystem=str(b.get('IdType', '')), size=int(b.get('Size', 0)),
                   number=int(b.get('DeviceNumber', 0)), drive=drive_path,
                   serial=str(d.get('Serial', '')), detected=int(d.get('TimeDetected', 0)),
                   mediaDetected=int(d.get('TimeMediaDetected', 0)), mounts=mounts,
                   readOnly=bool(b.get('ReadOnly')), free=None)
        if mounts:
            try:
                usage = os.statvfs(mounts[0]); row['free'] = usage.f_bavail * usage.f_frsize
            except OSError:
                pass
        rows.append(row)
    return sorted(rows, key=lambda r: (r['label'].casefold(), r['id']))


def identity(row):
    return {k: v for k, v in row.items() if k != 'free'}


def find(rows, value):
    row = next((r for r in rows if r['id'] == value), None)
    if not row:
        raise ValueError('That removable volume changed or disappeared. Refresh.')
    return row


def handle(request, bus=None, root=None):
    bus = bus if bus is not None else dbus.SystemBus()
    root = root or Path.home()/'.config/martin/os/device-reviews'
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = directory(root); os.fchmod(fd, 0o700); os.close(fd)
    lock = os.open(root/'lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = snapshot(bus); action = request.get('action', 'list')
        if action == 'list':
            return dict(ok=True, rows=rows, text='Review a volume before mounting or unmounting it.' if rows else 'Connect a USB drive or memory card, then refresh.')
        owner = str(bus.get_name_owner(SERVICE))
        if action == 'apply':
            token = request.get('token', '')
            if not isinstance(token, str) or not re.fullmatch('[a-f0-9]{32}', token):
                raise ValueError('Review a device change first.')
            path = root/(token+'.json'); fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                plan = json.loads(os.read(fd, 16384))
            finally:
                os.close(fd)
            path.unlink(); fd = directory(root); os.fsync(fd); os.close(fd)
            row = find(rows, plan['volume']['id'])
            if owner != plan['owner'] or time.time()-plan['created'] > 120 or identity(row) != plan['volume']:
                raise ValueError('The device or review changed. Refresh and review again.')
            # Address the unique bus owner so a replacement daemon cannot receive it.
            filesystem = dbus.Interface(bus.get_object(owner, row['id']), FS)
            options = dbus.Dictionary({'auth.no_user_interaction': dbus.Boolean(True)}, signature='sv')
            if plan['mode'] == 'mount':
                filesystem.Mount(options, timeout=20)
            elif plan['mode'] == 'unmount':
                filesystem.Unmount(options, timeout=20)
            else:
                raise ValueError('Unknown device operation.')
            current = snapshot(bus); after = find(current, row['id'])
            confirmed = bool(after['mounts']) == (plan['mode'] == 'mount')
            return dict(ok=confirmed, rows=current, text=('Volume mounted.' if after['mounts'] else 'Volume unmounted. Other volumes on this drive may still be in use.') if confirmed else 'The device has not confirmed the change. Refresh to inspect it.')
        row = find(rows, request.get('id'))
        if action == 'open':
            if not row['mounts']:
                raise ValueError('Mount this volume before opening its folder.')
            subprocess.Popen(['xdg-open', row['mounts'][0]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return dict(ok=True, rows=rows, text='Opening the mounted folder.')
        if action != 'preview':
            raise ValueError('Unknown device action.')
        mode = request.get('mode')
        if mode not in ('mount', 'unmount') or bool(row['mounts']) != (mode == 'unmount'):
            raise ValueError('The mount state changed. Refresh and choose the current action.')
        if not row['uuid'] or not row['detected']:
            raise ValueError('This volume has no stable identity. Use your file manager to manage it.')
        plan = dict(mode=mode, owner=owner, volume=identity(row), created=time.time())
        token = uuid.uuid4().hex; write(root/(token+'.json'), plan)
        # Bound abandoned reviews; never perform any automatic device action.
        for old in root.glob('*.json'):
            if old.stat().st_mtime < time.time()-120:
                old.unlink()
        return dict(ok=True, rows=rows, token=token, review=plan,
                    text=('Unmount ' if mode == 'unmount' else 'Mount ')+row['label']+'? Review the device path below, then apply.')
    finally:
        os.close(lock)


def main():
    try:
        raw = sys.stdin.read(16385)
        if len(raw) > 16384:
            raise ValueError('Device request is too large.')
        result = handle(json.loads(raw))
    except dbus.DBusException as error:
        name = error.get_dbus_name()
        text = 'The volume is busy. Close files using it and review again.' if name.endswith('DeviceBusy') else 'Storage service refused the request. Refresh or manage the device in your file manager.'
        result = dict(ok=False, text=text)
    except (OSError, ValueError, TypeError, KeyError):
        result = dict(ok=False, text='The device or review is unavailable. Refresh and review again.')
    print(json.dumps(result, ensure_ascii=False))

if __name__ == '__main__':
    main()
