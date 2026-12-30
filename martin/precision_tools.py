"""Session-scoped cursor magnification with guarded exact return."""
from martin.host import fcntl
import json
import math
import os
from pathlib import Path
import sys
from martin import window_bundles as W
from martin.clear_desk import session
from martin.file_operations import directory, write
from martin.network_profiles import read


def zoom():
    value=json.loads(W.call('getoption','cursor:zoom_factor','-j')).get('float')
    if type(value) not in (float,int) or not math.isfinite(value) or not 1<=value<=10:
        raise ValueError('Cursor magnification is unavailable in this compositor.')
    return value


def handle(request,root=None):
    root=root or Path.home()/'.config/martin/os/precision';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=directory(root);os.fchmod(fd,0o700);os.close(fd);lock=os.open(root/'lock',os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX);path=root/'zoom.json';current=zoom();sid=session()
        try:receipt=read(path)
        except FileNotFoundError:receipt=None
        if receipt and receipt.get('session')!=sid:receipt=None
        action=request.get('action','list')
        if action=='set':
            value=request.get('value')
            if type(value) not in (float,int) or value not in (1,1.5,2,3):raise ValueError('Choose 1×, 1.5×, 2× or 3× magnification.')
            before=receipt['before'] if receipt and current==receipt['after'] else current
            receipt=dict(session=sid,before=before,after=value);write(path,receipt)
            W.call('keyword','cursor:zoom_factor',str(value));current=zoom()
            if current!=value:raise ValueError('The compositor did not confirm magnification. Refresh.')
        elif action=='restore':
            if not receipt or current!=receipt['after']:raise ValueError('Magnification changed elsewhere. Choose a new setting before returning it.')
            W.call('keyword','cursor:zoom_factor',str(receipt['before']));current=zoom()
            if current!=receipt['before']:raise ValueError('The compositor did not confirm the return. Refresh.')
            path.unlink();receipt=None
        elif action!='list':raise ValueError('Unknown precision action.')
        return dict(ok=True,zoom=current,canRestore=bool(receipt and current==receipt['after']),before=receipt['before'] if receipt else None,text='Cursor magnification '+str(current)+'×. Runtime only; no compositor configuration file is changed.')
    finally:os.close(lock)


def main():
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError('Precision request is too large.')
        reply=handle(json.loads(raw))
    except ValueError as error:reply=dict(ok=False,text=str(error))
    except (OSError,TypeError,KeyError):reply=dict(ok=False,text='Cursor magnification or its return receipt is unavailable.')
    print(json.dumps(reply))
if __name__=='__main__':main()
