"""Offline correctness checks: python tests/recall_check.py (venv numpy required)."""
import fcntl
import hashlib
import io
from unittest.mock import patch
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from martin.recall import Recall


class FakeEncoder:
    calls = 0
    def prepare(self, download=False):
        pass
    def encode(self, texts):
        self.calls += len(texts)
        result = []
        for text in texts:
            v = np.zeros(384, dtype='<f4')
            v[0] = 1 if 'cat' in text else 0
            v[1] = 1 if 'dog' in text else 0
            v[2] = 0.1
            result.append(v / np.linalg.norm(v))
        return np.array(result)
    def query(self, text):
        return self.encode([text])[0]


def run():
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as tmp:
        home = Path(tmp)
        memory = home / 'Martin/memory'
        logs = home / 'Martin/logs'
        memory.mkdir(parents=True)
        logs.mkdir()
        note = memory / 'pets.md'
        note.write_text('# cat\nThe cat likes fish.')
        log = logs / '2026-01-01.jsonl'
        entry = dict(ts='2026-01-01T12:00:00Z', heard='dog', reply='dog walks')
        log.write_text(json.dumps(entry) + '\ninvalid\n' + json.dumps({'event': 'notice', 'heard': 'private', 'reply': 'private'}))
        r = Recall(home=home, db=home / 'test.db')
        r.encoder = FakeEncoder()
        assert r.index('memory')['changed'] == 2
        assert r.stats()['chunks'] == 2
        assert r.search('cat')[0]['source'] == 'note'
        assert not r.search('cat', since='2099-01-01')
        assert r.context_for('cat', min_score=0.9)
        assert not r.context_for('unrelated', min_score=0.9)
        assert r.index('memory')['embedded'] == 0
        log.write_text(log.read_text() + '\n' + json.dumps({**entry, 'heard': 'cat', 'reply': 'cat naps'}))
        assert r.index('memory')['embedded'] == 1
        note.unlink()
        assert r.index('memory')['removed'] == 1
        docs = home / 'Documents'
        docs.mkdir()
        (docs / 'cats.txt').write_text('cat adoption')
        (docs / 'passwords.txt').write_text('private')
        (docs / '.hidden.txt').write_text('private')
        (docs / 'link.txt').symlink_to(log)
        (docs / 'node_modules').mkdir()
        (docs / 'node_modules/no.txt').write_text('private')
        assert list(r.paths('files')) == [docs / 'cats.txt']
        assert not r.index('files', budget_s=0)['complete']
        assert r.index('files')['changed'] == 1
        assert len(r.search('cat', kind='files')) == 1
        # A separate instance must see subsequent commits and invalidations.
        other = Recall(home=home, db=r.db)
        other.encoder = FakeEncoder()
        assert other.search('cat', kind='files')
        (docs / 'cats.txt').unlink()
        r.index('files')
        assert other.search('cat', kind='files') == []
        # Time-limited passes retain cached batches and eventually publish whole files.
        long_note = memory / 'long.md'
        long_note.write_text('\n'.join(f'# Section {i}\ncat {i}' for i in range(30)))
        original = r.encoder.encode
        def slow(texts):
            time.sleep(0.015)
            return original(texts)
        r.encoder.encode = slow
        outcome = r.index('memory', budget_s=0.02)
        assert not outcome['complete']
        for _ in range(20):
            if r.index('memory', budget_s=0.04)['complete']:
                break
        else:
            raise AssertionError('budgeted pass did not resume')
        assert any(h['path'] == str(long_note) for h in r.search('cat', k=100))
        for suffix, member in [('docx', 'word/document.xml'), ('odt', 'content.xml')]:
            path = docs / ('office.' + suffix)
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr(member, '<document><p>cat office document</p></document>')
            assert 'cat office document' in list(r.extract(path, 'files', path.read_bytes(), 0))[0][2]
        with open(str(r.db) + '.index.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert other.index('memory') == {'busy': True}
        from martin import recall_download as download
        payload = b'a small deterministic model fixture'
        target = home / 'fixture.onnx'
        Path(str(target) + '.part-0').write_bytes(payload[:8])
        requests = []
        def response(request, timeout):
            first, last = map(int, request.get_header('Range')[6:].split('-'))
            requests.append(first)
            stream = io.BytesIO(payload[first:last + 1])
            stream.status = 206
            stream.headers = {'Content-Range': f'bytes {first}-{last}/{len(payload)}'}
            return stream
        with patch.object(download, 'PART_BYTES', 8), patch.object(download.urllib.request, 'urlopen', response):
            download.download(target, 'https://example.invalid/model', len(payload), hashlib.sha256(payload).hexdigest())
        assert target.read_bytes() == payload and 0 not in requests
        assert not list(home.glob('fixture.onnx.part-*'))
        assert r.db.stat().st_mode & 0o777 == 0o600
        print('PASS: incremental reuse, append, deletion, filters, context, exclusions, external commits, private database, budget resume, DOCX/ODT, writer lock, resumable download')


if __name__ == '__main__':
    run()
