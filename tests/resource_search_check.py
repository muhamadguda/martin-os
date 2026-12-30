"""Real FTS matching and source validation, without encoders or network access."""
import gc
import json,os,sqlite3,tempfile,time
from pathlib import Path
from unittest.mock import patch
from martin import resource_search as r
from martin.recall_words import lexical

def fixture(home):
    db=home/'.local/share/martin/recall.db';db.parent.mkdir(parents=True,exist_ok=True)
    docs=home/'Documents';docs.mkdir(exist_ok=True)
    memory=home/'Martin/memory';memory.mkdir(parents=True,exist_ok=True)
    artifacts=home/'Martin/artifacts';artifacts.mkdir(parents=True,exist_ok=True)
    file=docs/'Aurora project.txt';file.write_text('Aurora launch plan\nCurrent source details <b>remain literal</b>.')
    note=memory/'Aurora preference.md';note.write_text('Aurora prefers calm blue light. الذكريات الجميلة')
    output=artifacts/'qa-aurora.json';output.write_text(json.dumps(dict(id='qa-aurora',title='Aurora delivery',subtitle='Saved test output',blocks=[dict(type='text',text='Aurora delivery is ready.')])) )
    with sqlite3.connect(db) as c:
        c.executescript('DROP TABLE IF EXISTS chunks_fts;DROP TABLE IF EXISTS chunks;DROP TABLE IF EXISTS files;CREATE TABLE chunks(path TEXT,kind TEXT,source TEXT,time REAL,preview TEXT,hash TEXT,text TEXT);CREATE TABLE files(path TEXT PRIMARY KEY,kind TEXT,mtime INTEGER,size INTEGER,hash TEXT);CREATE VIRTUAL TABLE chunks_fts USING fts5(text,path);')
        for p,kind,source in [(file,'files','document'),(note,'memory','note')]:
            text=p.read_text();cur=c.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',(str(p),kind,source,time.time(),text,'fixture',text))
            c.execute('INSERT INTO chunks_fts(rowid,text,path) VALUES (?,?,?)',(cur.lastrowid,lexical(text),lexical(str(p))))
            c.execute('INSERT INTO files VALUES (?,?,?,?,?)',(str(p),kind,p.stat().st_mtime_ns,p.stat().st_size,'fixture'))
    return file,note,output,db

def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        home=Path(temp)
        with patch.object(r,'home',return_value=home),patch.dict(os.environ,{'HOME':str(home),'USERPROFILE':str(home)},clear=False):
            file,note,output,db=fixture(home)
            rows=r.search('Aurora')['items'];assert {x['kind'] for x in rows}=={'file','memory','output'},rows
            assert r.search('auro')['items'];assert r.search('الذكريات')['items']
            for hostile in ['" OR * : NEAR(', 'foo); DROP TABLE chunks;--','*'] :r.search(hostile)
            item=next(x for x in rows if x['kind']=='file');assert '<b>remain literal</b>' in r.inspect(item)['body']
            file.write_text('Aurora has new current source content.');assert next(x for x in r.search('Aurora')['items'] if x['kind']=='file')['stale'];assert 'new current' in r.inspect(item)['body']
            for changed in [dict(item,id='file:forged'),dict(item,path='/etc/passwd')]:
                try:r.resolve(changed);raise AssertionError('Forged source accepted')
                except ValueError:pass
            file.unlink();file.symlink_to(note)
            assert not any(x['kind']=='file' for x in r.search('Aurora')['items'])
            try:r.inspect(item);raise AssertionError('Changed symlink accepted')
            except ValueError:pass
            output.write_text('{broken');assert not any(x['kind']=='output' for x in r.search('Aurora')['items'])
            gc.collect();db.unlink();assert 'not ready' in r.search('Aurora')['status']
    print('PASS real FTS/prefix/Arabic matching, literal/current preview, stale source, forged identity, symlink, malformed output and missing index')
if __name__=='__main__':main()
