"""Bounded, private notification metadata; app action objects stay in the live shell."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

MAX_ITEMS = 100
MAX_AGE = 14 * 86400

def path():
    return Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config'))) / 'martin/os/notification-history.json'

def clean(value):
    if not isinstance(value, dict):
        raise ValueError('Invalid notification history')
    items=value.get('items', [])
    if not isinstance(items,list):
        raise ValueError('Invalid notification list')
    output=[]
    for row in items:
        if not isinstance(row,dict) or not isinstance(row.get('key'),str):
            continue
        stamp=row.get('created',0)
        if not isinstance(stamp,(int,float)) or not time.time()-MAX_AGE <= stamp <= time.time()+60:
            continue
        try:
            notice_id=int(row.get('noticeId',0));urgency=int(row.get('urgency',1))
        except (ValueError,TypeError,OverflowError):
            continue
        output.append(dict(key=row['key'][:160], noticeId=notice_id,
                           created=stamp, app=str(row.get('app','Application'))[:180],
                           appKey=str(row.get('appKey','Application'))[:180],
                           title=str(row.get('title','Notification'))[:400],
                           body=str(row.get('body',''))[:4000],
                           icon=str(row.get('icon',''))[:500],
                           active=bool(row.get('active')), urgency=max(0,min(2,urgency))))
    return dict(quiet=bool(value.get('quiet')),items=output[-MAX_ITEMS:])

def read():
    try:
        with path().open() as stream:
            raw=stream.read(1_000_001)
        if len(raw)>1_000_000:
            raise ValueError('Notification history is too large')
        return clean(json.loads(raw))
    except (OSError,ValueError,TypeError,OverflowError):
        return dict(quiet=False,items=[])

def write(value):
    data=clean(value);target=path();target.parent.mkdir(parents=True,exist_ok=True)
    fd,temporary=tempfile.mkstemp(prefix='.notifications-',dir=target.parent)
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(data,stream,ensure_ascii=False);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,target)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)
    return dict(ok=True)

def main():
    try:
        result=read() if sys.argv[1]=='read' else write(json.loads(sys.stdin.read(1_000_001))) if sys.argv[1]=='write' else dict(ok=False)
    except (OSError,ValueError,TypeError,OverflowError,IndexError):
        result=dict(ok=False)
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
