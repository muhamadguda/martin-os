"""Bounded, read-only folder browsing for mission portals. JSON stdin/stdout."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from martin.file_operations import local, directory


def handle(request):
    root=local(request.get('root',''))
    path=local(request.get('path',str(root)))
    if not path.is_relative_to(root):raise ValueError('Choose an item within the linked folder.')
    rootfd=directory(root);os.close(rootfd)
    action=request.get('action','list')
    if action=='open':
        parent=directory(path.parent)
        try:
            info=os.fstat(parent) if path==Path('/') else os.stat(path.name,dir_fd=parent,follow_symlinks=False)
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):raise ValueError('Open a regular file or folder. Symlink entries remain unavailable.')
        finally:os.close(parent)
        subprocess.Popen(['xdg-open',str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        return dict(ok=True,text='Opening '+path.name+'.')
    if action!='list':raise ValueError('Unknown portal action.')
    fd=directory(path)
    try:
        entries=[];truncated=False
        with os.scandir(fd) as items:
            for item in items:
                if len(entries)>=200:truncated=True;break
                try:
                    info=item.stat(follow_symlinks=False)
                    kind='folder' if stat.S_ISDIR(info.st_mode) else 'file' if stat.S_ISREG(info.st_mode) else 'unavailable'
                    entries.append(dict(name=item.name,path=str(path/item.name),kind=kind,size=info.st_size,hidden=item.name.startswith('.')))
                except OSError:continue
        entries.sort(key=lambda e:(e['kind']!='folder',e['name'].casefold()))
        return dict(ok=True,root=str(root),path=str(path),entries=entries,truncated=truncated,text='First 200 entries shown. Open the folder app for the full list.' if truncated else 'Read-only folder view. Opening an item uses its default app.')
    finally:os.close(fd)


def main():
    try:
        value=sys.stdin.read(16385)
        if len(value)>16384:raise ValueError('Portal request is too large.')
        reply=handle(json.loads(value))
    except (ValueError,OSError,TypeError,KeyError) as error:reply=dict(ok=False,text=str(error))
    print(json.dumps(reply,ensure_ascii=False))

if __name__=='__main__':main()
