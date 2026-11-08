#!/usr/bin/env python3
"""Native app-to-shelf and shelf-to-app file drags on an isolated desktop."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
runtime=Path(sys.argv[1]).resolve()
assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home'
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),MARTIN_ROOT=str(ROOT),MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_WS='ws://127.0.0.1:1',QT_QPA_PLATFORM='wayland')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()
instance,=json.loads(run(['hyprctl','instances','-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(action,*args):
    for _ in range(50):
        value=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in value:return value
        time.sleep(.2)
    raise RuntimeError('Shell not ready')
def form():return json.loads(ipc('shelfForm'))
def wait(predicate):
    for _ in range(100):
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())
def request(action,**kw):
    f=wait(lambda f:not f['busy'] and not f['loading']);version=f['version'];ipc('shelfRequest',json.dumps(dict(action=action,**kw)));return wait(lambda f:not f['busy'] and f['version']!=version)
def scene():
    return next(l for o in json.loads(run(['hyprctl','layers','-j'])).values() for g in o['levels'].values() for l in g if l['namespace']=='martin-staging-shelf')
def global_point(p):
    layer=scene();return dict(x=layer['x']+p['x'],y=layer['y']+p['y'])
def pointer(p,action='click',end=None):
    m=json.loads(run(['hyprctl','monitors','-j']))[0]
    args=['/tmp/martin-bundle-pointer',action,str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]
    if end:args += [str(round(end['x'])),str(round(end['y']))]
    run(args);time.sleep(.3)
def clients():return json.loads(run(['hyprctl','clients','-j']))
def arrange(classname,at,size):
    for _ in range(80):
        matches=[c for c in clients() if c['initialClass']==classname]
        if matches:break
        time.sleep(.1)
    c=matches[0];a='address:'+c['address'];run(['hyprctl','dispatch','setfloating',a]);run(['hyprctl','dispatch','resizewindowpixel','exact '+size+','+a]);run(['hyprctl','dispatch','movewindowpixel','exact '+at+','+a]);time.sleep(.3);return next(c for c in clients() if c['address']==a[8:])
apps=[]
files=runtime.parent/'shelf-fixtures';files.mkdir(exist_ok=True)
first=files/'A file #1.txt';second=files/'مرحبا.txt';first.write_text('original one');second.write_text('original two')
digests={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in [first,second]}
received=runtime.parent/'shelf-drop.txt';received.unlink(missing_ok=True)
out=runtime.parent/'shelf-captures';out.mkdir(parents=True,exist_ok=True)
try:
    ipc('dismiss');run(['hyprctl','dispatch','workspace','name:Shelf QA']);ipc('freeWindows')
    apps.append(subprocess.Popen(['/tmp/martin-file-drag',str(first)],env=env,stdout=subprocess.DEVNULL,stderr=(runtime.parent/'shelf-source.log').open('w')))
    source=arrange('martin-file-drag-qa','60 140','240 100')
    apps.append(subprocess.Popen(['/tmp/martin-file-drop',str(received)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    receiver=arrange('martin-file-drop-qa','60 340','260 130')
    ipc('stagingShelf');f=wait(lambda f:f['open'] and not f['loading'] and 'drop' in f)
    if f['items']:request('remove',ids=[i['id'] for i in f['items']])
    for g in form()['groups']:
        if g['id']!='inbox':request('deleteGroup',group=g['id'])
    pointer(dict(x=source['at'][0]+120,y=source['at'][1]+50),'drag-slow',global_point(form()['drop']))
    f=wait(lambda f:len(f['items'])==1 and not f['busy'])
    assert f['items'][0]['path']==str(first)
    print('PASS real external file drag stages a reference',flush=True)
    subprocess.run(['wl-copy','--type','text/uri-list'],input=first.as_uri()+'\r\n'+second.as_uri()+'\r\n',text=True,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
    pointer(global_point(form()['paste']));f=wait(lambda f:len(f['items'])==2 and not f['busy'])
    ids=[row['id'] for row in f['files']]
    for id in ids:
        pointer(global_point(next(row for row in form()['files'] if row['id']==id)['select']))
    f=wait(lambda f:len(f['selected'])==2)
    pointer(global_point(f['copy']));wait(lambda f:not f['busy'] and 'Copied file references' in f['message'])
    content=run(['wl-paste','--type','text/uri-list','--no-newline'])
    assert set(content.splitlines())=={first.as_uri(),second.as_uri()},content
    print('PASS real clipboard import/copy with Unicode and encoded paths',flush=True)
    f=form();pointer(global_point(f['files'][0]['drag']),'drag-slow',dict(x=receiver['at'][0]+130,y=receiver['at'][1]+65))
    for _ in range(80):
        if received.exists():break
        time.sleep(.1)
    assert received.exists(),form()
    assert set(received.read_text().splitlines())=={first.as_uri(),second.as_uri()},received.read_text()
    print('PASS native outbound multi-file drag reaches another app',flush=True)
    pointer(global_point(form()['name']));run(['wtype','Research kit']);pointer(global_point(form()['create']))
    wait(lambda f:any(g['name']=='Research kit' for g in f['groups']))
    print('PASS actual collection creation',flush=True)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',home/'.config/martin/os/theme.json')
        ipc('stagingShelf');time.sleep(.5);assert form()['open'];run(['grim','-o','MARTIN-QA',str(out/(realm+'.png'))])
    print('PASS seven realm shelf captures',flush=True)
    # Native drags must reach the integrated target in every panel geometry.
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        request('remove',ids=[i['id'] for i in form()['items']]);ipc('dismiss')
        shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',home/'.config/martin/os/theme.json')
        time.sleep(1)
        source=next(c for c in clients() if c['initialClass']=='martin-file-drag-qa')
        control=form()['control'];assert control['realm']==realm
        layers=json.loads(run(['hyprctl','layers','-j']));edge=next(l for o in layers.values() for g in o['levels'].values() for l in g if l['namespace']==control['namespace'])
        pointer(dict(x=source['at'][0]+120,y=source['at'][1]+50),'drag-slow',dict(x=edge['x']+control['x']+control['width']/2,y=edge['y']+control['y']+control['height']/2))
        wait(lambda f:f['open'] and len(f['items'])==1)
        print('PASS',realm,'native drop opens the populated shelf',flush=True)
    run(['quickshell','kill','-p',str(ROOT/'os/shell')])
    subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=(runtime.parent/'shelf-restart.log').open('w'),stderr=subprocess.STDOUT,start_new_session=True)
    time.sleep(1);ipc('stagingShelf');f=wait(lambda f:f['open'] and len(f['items'])==1 and not f['loading'])
    assert f['items'][0]['path']==str(first) and any(g['name']=='Research kit' for g in f['groups'])
    print('PASS files and collections survive a shell restart',flush=True)
    assert all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in digests.items())
    print('PASS originals retain their paths and contents',flush=True)
    run(['wtype','-k','Escape']);wait(lambda f:not f['open'])
finally:
    ipc('dismiss')
    for app in apps:app.terminate()
