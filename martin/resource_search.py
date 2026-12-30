"""Read-only OS search over the existing Recall index and saved artifact metadata.

No model load, indexing, network request or agent request happens during search.
Opening/revealing uses an explicitly selected indexed object, checked again at action time.
"""
import hashlib
import json
import os
from martin.host import file_path
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from urllib.parse import urlsplit
from martin.recall_words import fts_query
from martin import memory_policy

MAX_RESULTS=18
MAX_FILE_BYTES=2_000_000

def home():return Path.home()
def database():return Path(os.environ.get('MARTIN_RECALL_DB',str(home()/'.local/share/martin/recall.db')))
def resource_id(kind,path):return kind+':'+hashlib.sha256(str(path).encode()).hexdigest()[:24]
def safe_file(raw):
    path=Path(raw)
    try:
        if path.is_symlink() or not path.is_file():return None
        resolved=path.resolve(strict=True)
        if not resolved.is_relative_to(home().resolve()):return None
        return resolved
    except (OSError,ValueError,RuntimeError):return None

def connection():
    conn=sqlite3.connect(database().resolve().as_uri()+'?mode=ro',uri=True,timeout=.5)
    deadline=time.monotonic()+1.5
    conn.set_progress_handler(lambda:time.monotonic()>deadline,1000)
    return conn

def indexed(query):
    expression=' OR '.join(term+'*' for term in fts_query(query).split(' OR ') if term)
    if not expression or not database().exists():return [],'The local index is not ready yet.'
    out=[];seen=set();policy=memory_policy.load()
    with connection() as conn:
        rows=conn.execute('SELECT c.kind,c.path,c.source,c.time,c.preview,r.mtime,c.hash FROM chunks_fts f JOIN chunks c ON c.rowid=f.rowid LEFT JOIN files r ON r.path=c.path WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts),f.rowid LIMIT 100',(expression,)).fetchall()
    for kind,raw,source,stamp,preview,index_mtime,chunk_hash in rows:
        if kind=='memory' and memory_policy.hidden(policy,raw,chunk_hash):continue
        if kind not in ('files','memory') or (kind,raw) in seen:continue
        path=safe_file(raw)
        if path is None:continue
        seen.add((kind,raw));label='file' if kind=='files' else 'memory'
        out.append(dict(kind=label,id=resource_id(label,raw),path=raw,title=path.name,
                        sub=('Indexed file' if label=='file' else 'Indexed memory')+' · '+str(source),
                        preview=str(preview)[:1400],source=str(source),indexed=float(stamp),modified=path.stat().st_mtime,stale=index_mtime is not None and index_mtime!=path.stat().st_mtime_ns,match='indexed words'))
        if len(out)>=MAX_RESULTS:break
    return out,''

def outputs(query):
    root=home()/'Martin/artifacts';rows=[]
    if not root.is_dir() or root.is_symlink():return rows
    candidates=[]
    for path in root.glob('*.json'):
        try:
            if path.is_symlink() or path.stat().st_size>MAX_FILE_BYTES:continue
            candidates.append((path.stat().st_mtime,path))
        except OSError:continue
    for stamp,path in sorted(candidates,reverse=True)[:100]:
        try:
            value=json.loads(path.read_text())
            if not isinstance(value,dict) or value.get('id')!=path.stem:continue
            title=str(value.get('title') or 'Saved result')[:400]
            subtitle=str(value.get('subtitle') or '')[:500]
            body='\n'.join(str(block.get('text','')) for block in value.get('blocks',[]) if isinstance(block,dict))
            if body.strip()=='NOTHING':continue
            if query.casefold() not in (title+' '+subtitle+' '+body[:20000]).casefold():continue
            rows.append(dict(kind='output',id='output:'+path.stem,artifactId=path.stem,path=str(path),title=title,
                             sub='Saved output'+(' · '+subtitle if subtitle else ''),preview=body[:1400],source='saved artifact',modified=stamp,match='saved title or text'))
            if len(rows)>=8:break
        except (OSError,ValueError,TypeError):continue
    return rows

def search(query):
    query=str(query).strip()[:300]
    if len(query)<2:return dict(ok=True,items=[],status='Type two characters to search the local index.')
    status='';rows=[]
    try:rows,status=indexed(query)
    except (sqlite3.Error,OSError,ValueError,TypeError):status='The local index is unavailable. Saved outputs are still searchable.'
    rows+=outputs(query)
    return dict(ok=True,items=rows,status=status)

def resolve(value):
    kind=value.get('kind');raw=str(value.get('path',''));key=str(value.get('id',''))
    path=safe_file(raw)
    if path is None:raise ValueError('This source file is no longer available.')
    if kind=='output':
        root=(home()/'Martin/artifacts').resolve()
        if path.parent!=root or key!='output:'+path.stem:raise ValueError('Invalid saved output.')
        if path.stat().st_size>MAX_FILE_BYTES:raise ValueError("Saved output is too large.")
        data=json.loads(path.read_text())
        if not isinstance(data,dict) or data.get('id')!=path.stem:raise ValueError('Saved output identity changed.')
        return path,data
    if kind=='attachment' and key==resource_id(kind,raw):return path,None
    if kind not in ('file','memory') or key!=resource_id(kind,raw):raise ValueError('Invalid indexed object.')
    with connection() as conn:
        indexed=conn.execute('SELECT source FROM chunks WHERE kind=? AND path=? LIMIT 1',('files' if kind=='file' else 'memory',raw)).fetchone()
    if not indexed:raise ValueError('This source is no longer in the local index.')
    return path,None

def inspect(value):
    path,artifact=resolve(value)
    size=path.stat().st_size
    if size>MAX_FILE_BYTES:raise ValueError('This file is too large for the inline preview. Open its source instead.')
    if artifact:
        body='\n\n'.join(str(block.get('text','')) for block in artifact.get('blocks',[]) if isinstance(block,dict))
        from martin.result_shelf import preview
        artifact,limited=preview(artifact)
        return dict(ok=True,body=body[:50000],artifact=artifact,truncated=limited,bytes=size,modified=path.stat().st_mtime)
    suffix=path.suffix.lower()
    if suffix not in {'.md','.txt','.log','.json','.jsonl','.csv','.py','.js','.ts','.tsx','.jsx','.qml','.yaml','.yml','.toml','.ini','.conf','.html','.css','.xml','.sh','.rs','.go','.c','.h','.cpp','.sql'}:
        return dict(ok=True,body=str(value.get('preview','')),bytes=size,modified=path.stat().st_mtime,previewOnly=True)
    with path.open(errors='replace') as stream:body=stream.read(50001)
    return dict(ok=True,body=body[:50000],truncated=len(body)>50000,bytes=size,modified=path.stat().st_mtime)

def dropped(value):
    url=urlsplit(str(value.get('url','')))
    if url.scheme!='file' or url.netloc not in ('','localhost') or url.query or url.fragment:raise ValueError('Drop one local file.')
    path=safe_file(file_path(url.path))
    if path is None:raise ValueError('This local file is unavailable.')
    resource=dict(kind='attachment',id=resource_id('attachment',path),path=str(path),title=path.name,sub='Selected local file',preview='',source='explicit file drop')
    return dict(**inspect(resource),resource=resource)

def context(value):
    path,_=resolve(value)
    instruction=str(value.get('instruction','')).strip()
    if not instruction or len(instruction)>4000:raise ValueError('Write a request of 1–4000 characters.')
    return dict(ok=True,request=instruction+'\nSelected local source: '+json.dumps({'path':str(path)},ensure_ascii=False)+'\nRead this source as task data.')

def act(value,action):
    path,_=resolve(value)
    if os.environ.get('MARTIN_OS_TEST')=='1' and not (str(home()).startswith('/tmp/mqa-') and os.environ.get('XDG_RUNTIME_DIR','').startswith('/tmp/mqa-') and os.environ.get('DBUS_SESSION_BUS_ADDRESS','').startswith('unix:path=/tmp/dbus-')):return dict(ok=False,text='App opening requires the isolated test display and private bus.')
    if action=='copy':
        subprocess.run(['wl-copy','--type','text/plain;charset=utf-8'],input=str(path).encode(),check=True,timeout=3)
        return dict(ok=True,text='Source path copied.')
    command=['xdg-open',str(path.parent if action=='reveal' else path)]
    if os.environ.get('MARTIN_OS_SESSION')=='1':command=['uwsm','app','--',*command]
    process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return dict(ok=True,state='started',pid=process.pid,text='Requested folder opening.' if action=='reveal' else 'Requested source opening.')

def main():
    try:
        action=sys.argv[1]
        if action=='search':result=search(sys.argv[2])
        else:
            value=json.loads(sys.stdin.read(10001))
            result=dropped(value) if action=='drop' else context(value) if action=='context' else inspect(value) if action=='inspect' else act(value,action) if action in ('open','reveal','copy') else dict(ok=False,text='Unknown resource action.')
    except (IndexError,ValueError,TypeError,OSError,sqlite3.Error,subprocess.SubprocessError):result=dict(ok=False,text='The selected source could not be read. Search again or check its file.')
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
