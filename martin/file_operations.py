"""Reviewed, no-overwrite operations on local regular files, with guarded undo.

JSON stdin: preview {paths, operation: copy|move|rename, destination|prefix},
apply {token}, history, or undoPreview {receipt}. Preview never changes files.
Plans are private, short-lived and consumed before execution; interrupted effects
are recorded as uncertain and are never automatically replayed.
"""
import ctypes
from martin.host import fcntl, file_path
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import subprocess
import time
import uuid
from urllib.parse import urlsplit
from martin.window_bundles import write as atomic_write

MAX_BYTES = 200 * 1024 * 1024


def write(path, value):
    atomic_write(path, value)
    fd = directory(path.parent)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def local(value):
    if not isinstance(value, str) or not value or len(value) > 4096 or '\0' in value:
        raise ValueError('Choose an absolute local file path.')
    if value.startswith('file:'):
        url = urlsplit(value)
        if url.netloc not in ('', 'localhost') or url.query or url.fragment:
            raise ValueError('Choose a local file URL.')
        value = file_path(url.path)
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Choose an absolute path without parent-directory shortcuts.')
    return Path(os.path.normpath(path))


def directory(path):
    """Pin each directory without following symlink components."""
    path = local(str(path))
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def fingerprint(path):
    path = local(str(path))
    parent = directory(path.parent)
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode):
                raise ValueError('Choose regular files; folders and links are not supported here.')
            if before.st_size > MAX_BYTES:
                raise ValueError('A review supports at most 200 MB of file content.')
            digest = hashlib.sha256()
            read_bytes = 0
            while block := os.read(fd, 1024 * 1024):
                read_bytes += len(block)
                if read_bytes > MAX_BYTES:
                    raise ValueError('A file grew beyond the review limit.')
                digest.update(block)
            after = os.fstat(fd)
            keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode')
            if any(getattr(before, k) != getattr(after, k) for k in keys):
                raise ValueError('A file changed while being reviewed. Preview again.')
            return dict(device=after.st_dev, inode=after.st_ino, size=after.st_size,
                        modified=after.st_mtime_ns, changed=after.st_ctime_ns,
                        mode=after.st_mode, digest=digest.hexdigest())
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def parent_identity(path):
    fd = directory(Path(path).parent)
    try:
        info = os.fstat(fd)
        return [info.st_dev, info.st_ino]
    finally:
        os.close(fd)


def vacant(path):
    fd = directory(Path(path).parent)
    try:
        try:
            os.stat(Path(path).name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        raise ValueError('Destination already exists. Nothing will be overwritten.')
    finally:
        os.close(fd)


def check(row):
    if fingerprint(row['source']) != row['before']:
        raise ValueError('A source changed since review. Preview again.')
    if parent_identity(row['source']) != row['sourceParent']:
        raise ValueError('The source folder changed. Preview again.')
    if row['operation'] != 'remove-copy':
        if parent_identity(row['target']) != row['targetParent']:
            raise ValueError('The destination folder changed. Preview again.')
        vacant(row['target'])
        if row['operation'] == 'move' and row['before']['device'] != row['targetParent'][0]:
            raise ValueError('Moves must stay on one filesystem. Use Copy for another drive.')


def prepare(request):
    paths = request.get('paths')
    operation = request.get('operation')
    if operation not in ('copy', 'move', 'rename'):
        raise ValueError('Choose Copy, Move, or Add a prefix.')
    if not isinstance(paths, list) or not 1 <= len(paths) <= 100:
        raise ValueError('Choose 1–100 local files.')
    paths = list(dict.fromkeys(str(local(p)) for p in paths))
    prefix = request.get('prefix', '')
    if operation == 'rename' and (not isinstance(prefix, str) or not prefix or len(prefix) > 80 or any(c in prefix for c in '/\0\n\r')):
        raise ValueError('Enter a filename prefix without slashes or line breaks.')
    destination = local(request.get('destination', '')) if operation != 'rename' else None
    rows, seen, total = [], set(), 0
    for source in map(Path, paths):
        row = dict(source=str(source), target='', operation='move' if operation == 'rename' else operation, error='')
        try:
            target = source.with_name(prefix + source.name) if operation == 'rename' else destination / source.name
            row['target'] = str(target)
            if len(os.fsencode(target.name)) > 255:
                raise ValueError('The resulting filename is too long.')
            if str(target).casefold() in seen:
                raise ValueError('Two selected files would use the same destination name.')
            seen.add(str(target).casefold())
            row.update(before=fingerprint(source), sourceParent=parent_identity(source), targetParent=parent_identity(target))
            total += row['before']['size']
            if total > MAX_BYTES:
                raise ValueError('A review supports at most 200 MB of file content.')
            check(row)
        except (OSError, ValueError) as error:
            row['error'] = str(error)
        rows.append(row)
    return rows


def execute(row):
    check(row)
    source, target = Path(row['source']), Path(row['target']) if row['target'] else None
    src = directory(source.parent)
    dst = directory(target.parent) if target else None
    try:
        if row['operation'] == 'remove-copy':
            os.unlink(source.name, dir_fd=src)
        elif row['operation'] == 'move':
            libc = ctypes.CDLL(None, use_errno=True)
            rename = libc.renameat2
            rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
            rename.restype = ctypes.c_int
            if rename(src, os.fsencode(source.name), dst, os.fsencode(target.name), 1) != 0:
                code = ctypes.get_errno()
                raise OSError(code, os.strerror(code))
        else:
            fd = os.open(source.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=src)
            output = None
            created = None
            try:
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (row['before']['device'], row['before']['inode'], row['before']['size'], row['before']['modified'], row['before']['changed']):
                    raise ValueError('The source changed before copying. Preview again.')
                output = os.open(target.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dst)
                created = os.fstat(output)
                digest = hashlib.sha256()
                copied = 0
                while block := os.read(fd, 1024 * 1024):
                    copied += len(block)
                    if copied > row['before']['size']:
                        raise ValueError('The source grew during copying.')
                    digest.update(block)
                    view = memoryview(block)
                    while view:
                        view = view[os.write(output, view):]
                after = os.fstat(fd)
                if any(getattr(info, k) != getattr(after, k) for k in ('st_size', 'st_mtime_ns', 'st_ctime_ns')):
                    raise ValueError('The source changed during copying.')
                if digest.hexdigest() != row['before']['digest']:
                    raise ValueError('The source changed during copying.')
                os.fchmod(output, stat.S_IMODE(info.st_mode) & 0o777)
                os.fsync(output)
            except BaseException:
                if created:
                    current = os.stat(target.name, dir_fd=dst, follow_symlinks=False)
                    if (current.st_dev, current.st_ino) == (created.st_dev, created.st_ino):
                        os.unlink(target.name, dir_fd=dst)
                raise
            finally:
                os.close(fd)
                if output is not None:
                    os.close(output)
        os.fsync(src)
        if dst is not None:
            os.fsync(dst)
    finally:
        os.close(src)
        if dst is not None:
            os.close(dst)


def load(path):
    return json.loads(path.read_text())


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        raise ValueError('That review is unavailable. Preview again.')
    return value


def history(root):
    items = []
    for path in sorted(root.glob('receipt-*.json'), key=lambda p: p.stat().st_mtime, reverse=True)[:10]:
        receipt = load(path)
        items.append(dict(id=receipt['id'], state='interrupted' if receipt['state']=='running' else receipt['state'], text='Interrupted. Inspect unconfirmed rows; completed changes can be reviewed for undo.' if receipt['state']=='running' else receipt['text'], created=receipt['created'],
                          count=sum(r.get('phase') == 'done' for r in receipt['rows']), undoOf=receipt.get('undoOf', ''), undone=receipt.get('undone',False),
                          rows=receipt['rows']))
    return items


def handle(request, root=None):
    if not isinstance(request, dict):
        raise ValueError('Invalid file-operation request.')
    root = root or Path.home() / '.config/martin/os/file-operations'
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root, 0o700)
    with (root / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        action = request.get('action', 'history')
        if action == 'clipboard':
            value = subprocess.check_output(['wl-paste', '--type', 'text/uri-list', '--no-newline'], timeout=3)
            if len(value) > 64000:
                raise ValueError('The clipboard file list is too large.')
            urls = [s for s in value.decode('utf-8').splitlines() if s and not s.startswith('#')]
            if not 1 <= len(urls) <= 100:
                raise ValueError('Copy 1–100 local files in your file manager first.')
            paths = list(dict.fromkeys(str(local(s)) for s in urls))
            return dict(ok=True, token='', paths=paths, text='Copied file paths added. Choose a change and preview.')
        if action == 'history':
            return dict(ok=True, receipts=history(root))
        if action in ('preview', 'undoPreview'):
            undo_of = ''
            if action == 'preview':
                rows = prepare(request)
            else:
                undo_of = identifier(request.get('receipt'))
                receipt = load(root / ('receipt-' + undo_of + '.json'))
                if receipt.get('undoOf') or receipt.get('undone'):
                    raise ValueError('This receipt cannot be undone again.')
                rows = []
                for old in reversed(receipt['rows']):
                    if old.get('phase') != 'done':
                        continue
                    row = dict(source=old['target'], target=old['source'] if old['operation'] == 'move' else '',
                               operation='move' if old['operation'] == 'move' else 'remove-copy',
                               before=old['after'], sourceParent=old['targetParent'], error='')
                    if row['target']:
                        row['targetParent'] = old['sourceParent']
                    try:
                        check(row)
                    except (OSError, ValueError) as error:
                        row['error'] = str(error)
                    rows.append(row)
                if not rows:
                    raise ValueError('There are no confirmed completed changes to undo.')
            token = uuid.uuid4().hex if all(not r['error'] for r in rows) else ''
            if token:
                write(root / ('plan-' + token + '.json'), dict(created=time.time(), rows=rows, undoOf=undo_of))
            return dict(ok=True, token=token, rows=rows, text='Review every path, then apply.' if token else 'Resolve the marked conflicts and preview again.')
        if action != 'apply':
            raise ValueError('Unknown file-operation action.')
        token = identifier(request.get('token'))
        path = root / ('plan-' + token + '.json')
        plan = load(path)
        path.unlink()  # One-use even when stale, failing, or interrupted.
        fd = directory(root)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if time.time() - plan['created'] > 600:
            raise ValueError('This review expired. Preview again.')
        for row in plan['rows']:
            check(row)
        receipt = dict(id=uuid.uuid4().hex, created=time.time(), rows=plan['rows'], state='running', text='Applying reviewed changes.', undoOf=plan.get('undoOf', ''))
        receipt_path = root / ('receipt-' + receipt['id'] + '.json')
        write(receipt_path, receipt)
        for row in receipt['rows']:
            row['phase'] = 'running'
            write(receipt_path, receipt)
            try:
                execute(row)
                row['after'] = fingerprint(row['target']) if row['target'] else None
                row['phase'] = 'done'
                write(receipt_path, receipt)
            except (OSError, ValueError) as error:
                row['error'] = str(error)
                row['phase'] = 'uncertain'
                receipt.update(state='partial', text='Stopped. Inspect the receipt; completed changes can be reviewed for undo.')
                write(receipt_path, receipt)
                return dict(ok=False, receipt=receipt, receipts=history(root), text=receipt['text'])
        receipt.update(state='complete', text=f"Completed {len(receipt['rows'])} reviewed changes.")
        write(receipt_path, receipt)
        if receipt['undoOf']:
            original_path = root / ('receipt-' + receipt['undoOf'] + '.json')
            original = load(original_path)
            original['undone'] = True
            write(original_path, original)
        return dict(ok=True, receipt=receipt, receipts=history(root), text=receipt['text'])


def main():
    try:
        raw = sys.stdin.read(64001)
        if len(raw) > 64000:
            raise ValueError('The file-operation request is too large.')
        result = handle(json.loads(raw or '{}'))
    except (OSError, ValueError, KeyError, TypeError, UnicodeError, subprocess.SubprocessError) as error:
        result = dict(ok=False, token='', text=str(error))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
