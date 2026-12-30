"""Bounded local receipt timeline and user-service state changes, read-only recovery."""
from martin.host import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from martin import file_operations as F
from martin import checkpoint_review as C
from martin import window_bundles as W
from martin.file_operations import directory, write


def failed_units():
    r=subprocess.run(['systemctl','--user','--failed','--no-legend','--plain','--no-pager'],capture_output=True,text=True,timeout=5)
    if r.returncode:raise ValueError('User service status is unavailable.')
    return sorted({parts[0] for line in r.stdout.splitlines() if (parts:=line.split()) and re.fullmatch(r'[A-Za-z0-9_.@:-]+\.(service|socket|timer|target)',parts[0])})


def handle(root=None,checkpoints=None):
    root=root or Path.home()/'.config/martin/os'
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=directory(root);os.close(fd)
    lock=os.open(root/'recovery.lock',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX)
        return timeline(root,checkpoints)
    finally:os.close(lock)


def timeline(root,checkpoints):
    root=root or Path.home()/'.config/martin/os';rows=[];warnings=[]
    file_root=root/'file-operations'
    if file_root.exists():
        try:
            for r in F.history(file_root):
                rows.append(dict(id='file:'+r['id'],at=r['created'],kind='Files',title=r['text'],detail=str(r['count'])+' completed changes · '+r['state'],action='fileUndo' if r['count'] and not r['undone'] and not r['undoOf'] else '',ref=r['id']))
        except (OSError,ValueError,KeyError,TypeError):warnings.append('Some file-operation receipts are unavailable.')
    try:
        for r in (checkpoints if checkpoints is not None else C.recent()):
            rows.append(dict(id='brain:'+r['id'],at=r['at'],kind='Agent files',title='Recorded agent file changes',detail=str(r['files'])+' files · '+('Recovered' if r['undone'] else 'Review in agent work'),action='agentWork',ref=r['id']))
    except (OSError,ValueError,KeyError,TypeError):warnings.append('Agent file checkpoints are unavailable.')
    try:
        trial=W.read(root/'display-trial.json',{})
        if trial:
            rows.append(dict(id='display:'+trial['id'],at=trial.get('deadline',0)-20,kind='Displays',title='Display setup trial',detail=trial.get('error') or ('Returned automatically' if trial.get('reverted') else 'Awaiting confirmation' if trial.get('active') else 'Trial ended'),action='displays',ref=trial['id']))
    except (OSError,ValueError,KeyError,TypeError):warnings.append('Display trial receipt is unavailable.')
    current=None;events=[]
    statepath=root/'service-events.json'
    try:
        current=failed_units();root.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=directory(root);os.close(fd)
        state=W.read(statepath,dict(failed=[],events=[]));events=state.get('events',[])
        if not isinstance(events,list) or len(events)>100:raise ValueError('Invalid service event log.')
        old=set(state.get('failed',[]));new=set(current);at=time.time()
        for unit in sorted(new-old):events.append(dict(unit=unit,failed=True,at=at))
        for unit in sorted(old-new):events.append(dict(unit=unit,failed=False,at=at))
        events=events[-50:]
        if old!=new or not statepath.exists():write(statepath,dict(failed=current,events=events))
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):warnings.append('User service status or its event history is unavailable.')
    for i,e in enumerate(events):
        if not isinstance(e,dict):continue
        rows.append(dict(id='service:'+str(i),at=e.get('at',0),kind='Services',title=str(e.get('unit','Unknown unit')),detail='Failure observed' if e.get('failed') else 'No longer reported failed',action='',ref=''))
    rows.sort(key=lambda r:r['at'],reverse=True)
    return dict(ok=True,rows=rows[:60],failed=current,warnings=warnings,text='Recorded file changes, display trials and observed user-service state changes. This is not a full system backup.')


def main():
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError("Recovery request is too large.")
        reply=handle()
    except (OSError,ValueError,TypeError,KeyError):reply=dict(ok=False,rows=[],text='Recovery timeline is unavailable. Inspect existing receipts before changing files.')
    print(json.dumps(reply,ensure_ascii=False))
if __name__=='__main__':main()
