"""Pinned recall weights: four bounded HTTPS range downloads, resumable on retry.

Only model assets go over the network. Completed 4 MiB parts survive interrupted
runs; a SHA-256 check precedes atomic publication. No optional packages needed.
"""
from martin.host import fcntl
import hashlib
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PART_BYTES = 4 * 1024 * 1024


def download(target, url, size, checksum):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(str(target) + '.download.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.exists():
            return
        parts = []
        for start in range(0, size, PART_BYTES):
            end = min(start + PART_BYTES, size) - 1
            parts.append((start, end, Path(str(target) + f'.part-{start}')))

        def fetch(part):
            start, end, path = part
            length = end - start + 1
            if path.exists() and path.stat().st_size == length:
                return
            for attempt in range(3):
                try:
                    request = urllib.request.Request(url + f'?download=true&recall_part={start}',
                                                     headers={'Range': f'bytes={start}-{end}'})
                    with urllib.request.urlopen(request, timeout=45) as response:
                        ranged = response.status == 206 and response.headers.get('Content-Range') == f'bytes {start}-{end}/{size}'
                        whole = response.status == 200 and start == 0 and length == size
                        if not (ranged or whole):
                            raise OSError('Model host did not honor the requested byte range')
                        with path.open('wb') as output:
                            remaining = length
                            while remaining:
                                block = response.read(min(256 * 1024, remaining))
                                if not block:
                                    raise OSError('Incomplete model download')
                                output.write(block)
                                remaining -= len(block)
                    return
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(attempt + 1)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(fetch, parts))
        temporary = Path(str(target) + '.assembling')
        digest = hashlib.sha256()
        try:
            with temporary.open('wb') as output:
                for _, _, path in parts:
                    with path.open('rb') as source:
                        while block := source.read(1024 * 1024):
                            digest.update(block)
                            output.write(block)
            if checksum and digest.hexdigest() != checksum:
                for _, _, path in parts:
                    path.unlink(missing_ok=True)
                raise ValueError(f'Recall model checksum mismatch: {target.name}; retry download')
            os.replace(temporary, target)
            for _, _, path in parts:
                path.unlink(missing_ok=True)
        finally:
            temporary.unlink(missing_ok=True)
