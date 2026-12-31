"""Offline correctness checks: python tests/recall_check.py (venv numpy required)."""
from martin.host import fcntl
import hashlib
import io
from unittest.mock import patch
import json
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from platform_help import only_mine
from martin.recall import Recall, MODEL, MODELS, fuse, fts_query, configured_model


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
        r = Recall(home=home, db=home / 'test.db', model=MODEL)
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
        other = Recall(home=home, db=r.db, model=MODEL)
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
        assert only_mine(r.db)
        print('PASS: incremental reuse, append, deletion, filters, context, exclusions, external commits, private database, budget resume, DOCX/ODT, writer lock, resumable download')


def hybrid_checks():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp)
        memory = home / 'Martin/memory'
        memory.mkdir(parents=True)
        note = memory / 'BUG-1234.md'
        note.write_text('cat ' + 'filler ' * 70 + 'tailword المكتبة كِتَاب')
        plans = memory / 'plans.md'
        plans.write_text('# plans\nLisbon in March with Omar.')
        w = Recall(home=home, db=home / 'words.db', model='words')         # no model, no download
        assert w.index('memory')['complete'] and w.stats()['vectors'] == 0
        assert w.search('lisbon')[0]['match'] == 'words' and not w.search('Portugal')
        assert w.refresh()['complete']
        with w.connect() as c:                                             # a damaged word index is made again by itself
            c.execute("UPDATE chunks_fts_data SET block=x'0102' WHERE id>1"); c.commit()
        plans.write_text(plans.read_text(encoding='utf-8') + '\nzanzibar\n', encoding='utf-8')
        assert w.index('memory').get('repaired') and w.index('memory')['complete']
        assert w.search('zanzibar') and w.search('lisbon')
        plans.unlink()
        r = Recall(home=home, db=home / 'hybrid.db', model='all-MiniLM-L6-v2')
        r.encoder = FakeEncoder()
        r.index('memory')
        assert r.search('tailword')[0]['match'] == 'both'
        assert r.search('BUG-1234')[0]['match'] == 'both'
        for q in ['مكتبة', 'المكتبة', 'كتاب', 'الكتاب']:
            assert r.search(q)[0]['match'] == 'both', q
        # unicode61 alone cannot bridge the Arabic definite article.
        with r.connect() as conn:
            conn.execute("CREATE VIRTUAL TABLE baseline USING fts5(text, tokenize='unicode61 remove_diacritics 2')")
            conn.execute("INSERT INTO baseline VALUES ('المكتبة')")
            assert conn.execute("SELECT count(*) FROM baseline WHERE baseline MATCH 'مكتبة'").fetchone()[0] == 0
            assert conn.execute('SELECT count(*) FROM chunks_fts').fetchone()[0] == 1
            # FTS updates and rollback are atomic with the source row.
            conn.execute("UPDATE chunks SET text='rollbackmarker'")
            assert conn.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'rollbackmarker'").fetchone()[0] == 1
            assert r.search('tailword')[0]['match'] == 'both'
            conn.rollback()
            assert conn.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'rollbackmarker'").fetchone()[0] == 0
        for q in ['"', '-', ':', '*', 'NEAR', '((cat', 'cat NOT dog', '" OR 1=1 --', 'cat:dog*', '\x00', '"cat" AND (dog)', 'word ' * 1000]:
            r.search(q)
        note.write_text('dog replacement')
        r.index('memory')
        with r.connect() as conn:
            assert conn.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'tailword'").fetchone()[0] == 0
            assert conn.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'replacement'").fetchone()[0] == 1
        note.unlink()
        empty = memory / 'empty.md'
        empty.write_text('')
        r.index('memory')
        empty.unlink()
        assert r.index('memory')['removed'] == 1
        with r.connect() as conn:
            assert conn.execute('SELECT count(*) FROM chunks_fts').fetchone()[0] == 0
        # Lexical-only candidate outside the vector top 50 must survive fusion.
        for i in range(60):
            (memory / f'{i:02}.md').write_text(f'cat common {i}')
        (memory / 'z.md').write_text('dog rareidentifier')
        r.index('memory')
        hits = r.search('cat rareidentifier', k=60)
        assert next(h for h in hits if Path(h['path']).name == 'z.md')['match'] == 'words'
        assert r.search('unseen')[0]['match'] == 'meaning'
        assert r.search('cat')[0]['match'] == 'both'
        # Switching models suppresses stale vectors until explicit indexing, then reuses new ones.
        other = Recall(home=home, db=r.db, model='paraphrase-multilingual-MiniLM-L12-v2')
        other.encoder = FakeEncoder()
        assert other.search('rareidentifier')[0]['match'] == 'words'
        assert other.index('memory')['embedded'] == 61
        assert other.index('memory')['embedded'] == 0
        assert other.search('dog rareidentifier')[0]['match'] == 'both'
        assert r.search('rareidentifier')[0]['match'] == 'words'
        # Build an actual legacy schema, retaining the exact vector bytes during migration.
        legacy_model = 'all-MiniLM-L6-v2'
        legacy = home / 'legacy.db'
        vector = FakeEncoder().encode(['cat'])[0].tobytes()
        with sqlite3.connect(legacy) as conn:
            conn.executescript('CREATE TABLE chunks(path TEXT,kind TEXT,source TEXT,time REAL,preview TEXT,hash TEXT); CREATE TABLE vectors(hash TEXT PRIMARY KEY,vector BLOB); CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT);')
            conn.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?)', ('legacy.md','memory','note',1,'cat legacyword','h'))
            conn.execute('INSERT INTO vectors VALUES (?,?)', ('h',vector))
            conn.execute('INSERT INTO meta VALUES (?,?)', ('model',f'{legacy_model}:{MODELS[legacy_model]["revision"]}:windows800:v2'))
        old = Recall(db=legacy, home=home, model=legacy_model)
        old.encoder = FakeEncoder()
        with old.connect() as conn:
            assert conn.execute('SELECT vector FROM vectors').fetchone()[0] == vector
            assert conn.execute('SELECT text FROM chunks').fetchone()[0] == 'cat legacyword'
        assert old.encoder.calls == 0
        assert old.search('legacyword')[0]['match'] == 'both'
        with old.connect() as conn:
            assert conn.execute('SELECT count(*) FROM chunks_fts').fetchone()[0] == 1
        config = home / '.config/martin/config.toml'
        config.parent.mkdir(parents=True)
        config.write_text('[martin]\nrecall_model = "all-MiniLM-L6-v2"\n')
        with patch('martin.recall.Path.home', return_value=home):
            assert configured_model() == 'all-MiniLM-L6-v2'
            assert Recall(db=home / 'config.db').model == 'all-MiniLM-L6-v2'
        try:
            Recall(model='unsupported')
        except ValueError:
            pass
        else:
            raise AssertionError('unsupported model accepted')
    ranked = fuse([1, 2, 3], [3, 2, 4])
    assert [r[0] for r in ranked] == [3, 2, 1, 4]
    assert abs(ranked[0][1] - (1/63 + 1/61)) < 1e-12
    assert [r[2] for r in ranked] == ['both', 'both', 'meaning', 'words']
    assert fts_query('NEAR (BUG-1234):*') == '"near" OR "bug" OR "1234"'
    print('PASS: FTS add/update/delete/rollback, full text/path, Arabic article (0 -> 1 match), hostile queries, legacy migration without embedding, RRF order/scores/labels, model switching')


if __name__ == '__main__':
    run()
    hybrid_checks()
