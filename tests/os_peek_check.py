#!/usr/bin/env python3
"""Real themed file previews and shelf keyboard entry, without opening an app."""
import struct
import zlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import wave
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from file_peek_check import make_pdf
runtime=Path(sys.argv[1]).resolve();assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home'
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),MARTIN_ROOT=str(ROOT),MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(action,*args):
    for _ in range(50):
        value=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in value:return value
        time.sleep(.2)
    raise RuntimeError('Shell not ready')
def form():return json.loads(ipc('peekForm'))
def wait(predicate):
    for _ in range(100):
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())
def pointer(p):
    m=json.loads(run(['hyprctl','monitors','-j']))[0]
    run(['/tmp/martin-bundle-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);time.sleep(.3)
files=runtime.parent/'peek-fixtures';files.mkdir(exist_ok=True)
note=files/'Note #1.txt';note.write_text('Martin OS file peek\nمرحبا\nRead-only text preview.\n')
pdf=files/'Two pages.pdf';make_pdf(pdf,2)
image=files/'pixel.png'
def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
image.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0\xff\0\0\xff'))+chunk(b'IEND',b''))

archive=files/'sample.zip'
with zipfile.ZipFile(archive,'w') as z:z.writestr('note.txt','contents')
audio=files/'silence.wav'
with wave.open(str(audio),'w') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*16000)
digests={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in [note,pdf,image,archive,audio]}
out=Path.home()/'diagnostics/martin-file-peek';out.mkdir(parents=True,exist_ok=True)
try:
    ipc('filePeek',note.as_uri());f=wait(lambda f:f['open'] and not f['busy'] and f['data'].get('kind')=='text')
    assert 'مرحبا' in f['data']['body']
    print('PASS actual bounded Unicode text preview',flush=True)
    ipc('filePeek',pdf.as_uri());f=wait(lambda f:not f['busy'] and f['data'].get('kind')=='pdf' and f['imageStatus']==1)
    assert f['data']['pages']==2
    pointer(f['next']);f=wait(lambda f:not f['busy'] and f['data']['page']==2 and f['imageStatus']==1)
    pointer(f['previous']);wait(lambda f:not f['busy'] and f['data']['page']==1)
    print('PASS real PDF render and actual page buttons',flush=True)
    ipc('filePeek',image.as_uri());wait(lambda f:not f['busy'] and f['data'].get('kind')=='image' and f['imageStatus']==1)
    ipc('filePeek',archive.as_uri());f=wait(lambda f:not f['busy'] and f['data'].get('kind')=='archive');assert 'note.txt' in f['data']['body']
    ipc('filePeek',files.as_uri());f=wait(lambda f:not f['busy'] and f['data'].get('kind')=='folder');assert 'Note #1.txt' in f['data']['body']
    ipc('filePeek',audio.as_uri());f=wait(lambda f:not f['busy'] and f['data'].get('kind')=='audio' and f.get('duration',0)==1000)
    print('PASS image decode, archive/folder listing and paused audio duration',flush=True)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',home/'.config/martin/os/theme.json')
        ipc('filePeek',pdf.as_uri());wait(lambda f:not f['busy'] and f['data'].get('kind')=='pdf' and f['imageStatus']==1);time.sleep(.3);run(['grim','-o','MARTIN-QA',str(out/(realm+'.png'))])
    print('PASS seven realm PDF previews',flush=True)
    ipc('filePeek','');f=wait(lambda f:f['open'] and not f['busy'] and not f['data'] and 'path' in f)
    pointer(f['path']);run(['wtype',str(note)]);pointer(form()['inspect']);wait(lambda f:not f['busy'] and f['data'].get('name')==note.name)
    print('PASS typed absolute path with spaces and hash',flush=True)
    ipc('dismiss');ipc('stagingShelf')
    for _ in range(80):
        shelf=json.loads(ipc('shelfForm'))
        if not shelf['busy'] and not shelf['loading']:break
        time.sleep(.1)
    ipc('shelfRequest',json.dumps(dict(action='stage',urls=[note.as_uri()])))
    for _ in range(80):
        shelf=json.loads(ipc('shelfForm'));match=next((i for i in shelf['items'] if i['path']==str(note)),None)
        if match and any(r['id']==match['id'] for r in shelf.get('files',[])):break
        time.sleep(.1)
    row=next(r for r in shelf['files'] if r['id']==match['id'])
    layer=next(l for o in json.loads(run(['hyprctl','layers','-j'])).values() for g in o['levels'].values() for l in g if l['namespace']=='martin-staging-shelf')
    pointer(dict(x=layer['x']+row['select']['x'],y=layer['y']+row['select']['y']))
    run(['wtype','-k','space']);f=wait(lambda f:f['open'] and not f['busy'] and f['data'].get('name')==note.name)
    assert f['shelfOpen'];run(['wtype','-k','Escape']);wait(lambda f:not f['open'] and f['shelfOpen'])
    print('PASS Space peeks a shelf file; Escape returns to the shelf',flush=True)
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in digests.items())
    print('PASS all source files unchanged',flush=True)
finally:ipc('dismiss')
