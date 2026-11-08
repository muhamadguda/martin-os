"""Explicit Wayland screenshots, private history and no-overwrite PNG export."""
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import time
import uuid
from martin.file_operations import directory, local


def storage():
    root=Path.home()/'.local/share/martin/captures';root.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=directory(root);os.fchmod(fd,0o700);return root,fd


def info(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size>200*1024*1024:raise ValueError('Choose a bounded capture PNG.')
        header=os.read(fd,24)
        if len(header)!=24 or header[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('Capture is not a PNG.')
        width,height=struct.unpack('>II',header[16:24])
        return dict(path=str(path),uri=path.as_uri(),name=path.name,width=width,height=height,size=st.st_size,created=st.st_mtime)
    finally:os.close(fd)


def handle(request):
    root,rootfd=storage()
    try:
        action=request.get('action','history')
        if action=='history':
            items=[]
            for p in root.glob('capture-*.png'):
                try:items.append(info(p))
                except (OSError,ValueError):continue
            items.sort(key=lambda e:e['created'],reverse=True)
            return dict(ok=True,items=items[:50],text='Captures stay local. Choose one to preview or export.')
        if action=='capture':
            mode=request.get('mode','screen');args=['grim']
            if mode=='region':
                selected=subprocess.run(['slurp'],capture_output=True,text=True,timeout=120)
                if selected.returncode!=0:return dict(ok=False,text='Region capture cancelled. No image saved.')
                geometry=selected.stdout.strip()
                if not re.fullmatch(r'-?\d+,-?\d+ \d+x\d+',geometry):raise ValueError('Invalid capture region.')
                args+=['-g',geometry]
            elif mode=='screen':
                output=request.get('output','')
                if not isinstance(output,str) or not output or len(output)>256:raise ValueError('Choose a connected screen.')
                args+=['-o',output]
            else:raise ValueError('Choose screen or region capture.')
            path=root/('capture-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex+'.png')
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            try:
                result=subprocess.run(args+['-'],stdout=fd,stderr=subprocess.PIPE,timeout=15)
                if result.returncode!=0:raise ValueError('Screenshot failed. Check that the screen is available.')
                os.fsync(fd)
            except BaseException:path.unlink(missing_ok=True);raise
            finally:os.close(fd)
            value=info(path);os.fsync(rootfd)
            return dict(ok=True,item=value,text='Capture saved locally. Review before copying or exporting.')
        path=local(request.get('path',''))
        if path.parent!=root or not re.fullmatch(r'capture-[\w-]+\.png',path.name):raise ValueError('Choose a saved studio capture.')
        value=info(path)
        if action=='copy':
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            try:subprocess.run(['wl-copy','--type','image/png'],stdin=fd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
            finally:os.close(fd)
            return dict(ok=True,text='PNG copied. Paste it into another app.')
        if action=='export':
            target=local(request.get('destination',''))
            if target.suffix.lower()!='.png':raise ValueError('Use a destination filename ending in .png.')
            parent=directory(target.parent)
            src=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            dest=None
            try:
                source_info=os.fstat(src)
                if not stat.S_ISREG(source_info.st_mode) or source_info.st_size>200*1024*1024:raise ValueError('Capture changed. Refresh before exporting.')
                dest=os.open(target.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
                total=0
                while True:
                    chunk=os.read(src,1024*1024)
                    total+=len(chunk)
                    if total>200*1024*1024:raise ValueError("Capture grew beyond the export limit.")
                    if not chunk:break
                    while chunk:chunk=chunk[os.write(dest,chunk):]
                os.fsync(dest);os.fsync(parent)
            except BaseException:
                if dest is not None:os.unlink(target.name,dir_fd=parent)
                raise
            finally:
                if dest is not None:os.close(dest)
                os.close(src);os.close(parent)
            return dict(ok=True,text='Exported PNG to '+str(target)+'.')
        raise ValueError('Unknown studio action.')
    finally:os.close(rootfd)


def main():
    try:
        data=sys.stdin.read(16385)
        if len(data)>16384:raise ValueError('Capture request is too large.')
        reply=handle(json.loads(data))
    except FileExistsError:reply=dict(ok=False,text='That destination already exists. Choose another filename.')
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError) as error:reply=dict(ok=False,text=str(error))
    print(json.dumps(reply,ensure_ascii=False))
if __name__=='__main__':main()
