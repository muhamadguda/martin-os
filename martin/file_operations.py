"""Reviewed, non-overwriting regular-file batches with durable receipts and undo."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from martin import window_bundles as W
from martin.staging_shelf import file_path


def folder():
    root=W.directory()/'file-operations';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    if root.is_symlink():raise ValueError('File-operation storage is unavailable.')
    return root


def identity(path):
    s=path.stat();return dict(device=s.st_dev,inode=s.st_ino,size=s.st_size,modified=s.st_mtime_ns,changed=s.st_ctime_ns)


def checksum(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(1024*1024):value.update(chunk)
    return value.hexdigest()


def receipt_path(key):
    if not isinstance(key,str) or not re.fullmatch(r'[a-f0-9]{32}',key):raise ValueError('Choose a reviewed operation.')
    return folder()/(key+'.json')


def read(key):
    value=W.read(receipt_path(key),{})
    if value.get('schema')!=1 or value.get('id')!=key:raise ValueError('The operation receipt is unavailable.')
    return value


def alive(value):
    if not value.get('running'):return False
    pid=value.get('pid')
    if not pid:return time.time()-value.get('started',0)<10
    try:os.kill(pid,0);return True
    except ProcessLookupError:return False


def status(value):
    result=dict(value)
    if result.get('running') and not alive(result):result.update(running=False,state='interrupted',text='The operation stopped. Review completed files before undoing them.')
    return result


def reviewed(request):
    mode=request.get('mode','copy');urls=request.get('urls');pattern=request.get('pattern','{name}');skip=request.get('skip',False)
    if mode not in ('copy','move','rename') or type(skip) is not bool:raise ValueError('Choose copy, move or rename.')
    if not isinstance(urls,list) or not 1<=len(urls)<=100:raise ValueError('Select 1–100 regular files.')
    if not isinstance(pattern,str) or not 1<=len(pattern)<=200:raise ValueError('Choose a filename pattern.')
    if re.search(r'\{(?!n\}|name\}|stem\}|ext\})',pattern):raise ValueError('Patterns support {n}, {name}, {stem} and {ext}.')
    destination=None
    if mode!='rename':
        raw=request.get('destination')
        if not isinstance(raw,str) or not Path(raw).is_absolute():raise ValueError('Choose an absolute destination folder.')
        destination=Path(raw).resolve(strict=True)
        if not destination.is_dir():raise ValueError('Choose an existing destination folder.')
    rows=[];seen=set();sources=list(dict.fromkeys(file_path(url) for url in urls))
    for number,raw in enumerate(sources,1):
        source=Path(raw);name=re.sub(r'\{(n|name|stem|ext)\}',lambda match:dict(n=str(number).zfill(3),name=source.name,stem=source.stem,ext=source.suffix)[match.group(1)],pattern)
        row=dict(source=str(source),name=source.name,target='',state='ready',reason='',snapshot=identity(source))
        if source.is_symlink() or not source.is_file():row.update(state='blocked',reason='Select regular files; use the file manager for folders or links.')
        elif not name or name in ('.','..') or '/' in name or '\0' in name or len(name.encode())>255:row.update(state='blocked',reason='The target filename is invalid.')
        else:
            target=(destination or source.parent)/name;row['target']=str(target)
            if target==source:row.update(state='skip',reason='Already at the requested path.')
            elif str(target) in seen:row.update(state='blocked',reason='Two selected files produce the same target name.')
            elif target.exists() or target.is_symlink():row.update(state='blocked',reason='A destination item already exists.')
            seen.add(str(target))
        rows.append(row)
    ready=[r for r in rows if r['state']=='ready'];blocked=[r for r in rows if r['state']=='blocked']
    total=sum(r['snapshot']['size'] for r in ready);free=shutil.disk_usage(destination or Path(sources[0]).parent).free
    # Renames across directories can use different devices; every transfer uses
    # a verified temporary copy before removal, so reserve actual copy space.
    if mode=='rename':
        insufficient=any(r['snapshot']['size']>shutil.disk_usage(Path(r['target']).parent).free for r in ready)
    elif mode=='move':
        device=destination.stat().st_dev
        required=sum(r['snapshot']['size'] for r in ready if r['snapshot']['device']!=device)+max([r['snapshot']['size'] for r in ready if r['snapshot']['device']==device] or [0])
        insufficient=required>free
    else:insufficient=total>free
    if insufficient:
        for row in ready:row.update(state='blocked',reason='The destination has insufficient free space.')
        ready=[]
    key=uuid.uuid4().hex
    value=dict(schema=1,id=key,mode=mode,rows=rows,skip=skip,bytes=total,free=free,canApply=bool(ready) and (skip or not blocked),entries=[],running=False,state='review',text='Review each source and target before applying.',created=time.time(),pid=None)
    W.write(receipt_path(key),value);W.write(folder()/'recent.json',dict(id=key));return value


def verify_rows(value):
    if not value.get('canApply'):raise ValueError('Resolve blocked items or explicitly skip them, then review again.')
    for row in value['rows']:
        if row['state']!='ready':continue
        source=Path(row['source']);target=Path(row['target'])
        if source.is_symlink() or not source.is_file() or identity(source)!=row['snapshot']:raise ValueError('A source changed since review. Review this batch again.')
        if target.exists() or target.is_symlink():raise ValueError('A target appeared since review. Review this batch again.')
        if not target.parent.is_dir():raise ValueError('The destination folder is no longer available.')


def sync_directory(path):
    descriptor=os.open(path,os.O_DIRECTORY)
    try:os.fsync(descriptor)
    finally:os.close(descriptor)


def copied(source,target,snapshot,cancel):
    descriptor,raw=tempfile.mkstemp(prefix='.martin-transfer-',dir=target.parent);temporary=Path(raw);digest=hashlib.sha256()
    try:
        with os.fdopen(descriptor,'wb') as output,source.open('rb') as stream:
            if identity(source)!=snapshot:raise ValueError('A source changed before transfer.')
            while chunk:=stream.read(1024*1024):
                if cancel.exists():raise InterruptedError('Batch canceled. Completed files remain in the receipt.')
                output.write(chunk);digest.update(chunk)
            output.flush();os.fsync(output.fileno())
        if identity(source)!=snapshot:raise ValueError('A source changed while copying. Its original remains available.')
        shutil.copystat(source,temporary,follow_symlinks=False)
        os.link(temporary,target);sync_directory(target.parent)
        return digest.hexdigest(),identity(target)
    finally:temporary.unlink(missing_ok=True)


def run_job(key,undo=False):
    value=read(key);path=receipt_path(key);cancel=folder()/(key+'.cancel')
    value.update(pid=os.getpid(),running=True);W.write(path,value)
    try:
        if undo:
            for entry in reversed(value['entries']):
                if entry.get('undone'):continue
                if cancel.exists():raise InterruptedError('Undo canceled. Review the receipt.')
                target=Path(entry['target']);source=Path(entry['source'])
                if target.is_symlink():raise ValueError('A completed target changed. Undo stopped to preserve it.')
                actual=identity(target)
                if any(actual[k]!=entry['output'][k] for k in ('device','inode','size','modified')) or checksum(target)!=entry['checksum']:
                    raise ValueError('A completed target changed. Undo stopped to preserve it.')
                if value['mode']!='copy' and (entry.get('sourceRemoved') or not source.exists()):
                    if source.exists() or source.is_symlink():raise ValueError('An original path is occupied. Undo stopped to preserve it.')
                    copied(target,source,actual,cancel)
                target.unlink();sync_directory(target.parent);entry['undone']=True;W.write(path,value)
            value.update(state='undone',text='Completed changes undone.')
        else:
            verify_rows(value)
            for row in value['rows']:
                if row['state']!='ready':continue
                if cancel.exists():raise InterruptedError('Batch canceled. Completed files remain in the receipt.')
                source=Path(row['source']);target=Path(row['target'])
                digest,snapshot=copied(source,target,row['snapshot'],cancel)
                entry=dict(source=str(source),target=str(target),checksum=digest,output=snapshot,sourceRemoved=False,undone=False);value['entries'].append(entry);W.write(path,value)
                if value['mode']!='copy':
                    if identity(source)!=row['snapshot']:raise ValueError('A source changed after transfer. Its original remains available.')
                    source.unlink();sync_directory(source.parent);entry['sourceRemoved']=True;W.write(path,value)
                value['text']=str(len(value['entries']))+' files completed.';W.write(path,value)
            value.update(state='complete',text=str(len(value['entries']))+' changes completed.')
    except (OSError,ValueError) as error:value.update(state='canceled' if isinstance(error,InterruptedError) else 'failed',text=str(error))
    finally:value['running']=False;W.write(path,value)


def handle(request):
    action=request.get('action','recent')
    if action=='review':return dict(ok=True,operation=reviewed(request))
    key=request.get('id')
    if action=='recent':
        key=W.read(folder()/'recent.json',{}).get('id')
        return dict(ok=True,operation=status(read(key)) if key else {})
    path=receipt_path(key);lockpath=folder()/(key+'.lock')
    if lockpath.is_symlink():raise ValueError('The operation receipt is unavailable.')
    with lockpath.open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);value=read(key)
        if action=='status':return dict(ok=True,operation=status(value))
        if action=='cancel':
            if not alive(value):raise ValueError('This batch has already stopped.')
            (folder()/(key+'.cancel')).touch();return dict(ok=True,operation=status(value),text='Stopping after the current transfer chunk.')
        if action not in ('apply','undo'):raise ValueError('Unknown file-operation action.')
        if alive(value):raise ValueError('Wait for the current batch to finish.')
        if action=='apply':
            if value['state']!='review':raise ValueError('Review a new batch before applying again.')
            verify_rows(value)
        elif not any(not e.get('undone') for e in value['entries']):raise ValueError('No completed changes remain to undo.')
        (folder()/(key+'.cancel')).unlink(missing_ok=True)
        value.update(running=True,started=time.time(),pid=None,state='undoing' if action=='undo' else 'running',text='Starting reviewed changes.');W.write(path,value)
        subprocess.Popen([sys.executable,'-m','martin.file_operations','worker',key,action],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        return dict(ok=True,operation=value)


def main():
    if len(sys.argv)==4 and sys.argv[1]=='worker':return run_job(sys.argv[2],sys.argv[3]=='undo')
    try:
        raw=sys.stdin.read(64001)
        if len(raw)>64000:raise ValueError('File-operation request is too large.')
        request=json.loads(raw or '{}')
        if not isinstance(request,dict):raise ValueError('Invalid file-operation request.')
        value=handle(request)
    except (ValueError,OSError,KeyError,TypeError) as error:value=dict(ok=False,text=str(error))
    print(json.dumps(value,ensure_ascii=False))


if __name__=='__main__':main()
