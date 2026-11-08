#!/usr/bin/env python3
"""Verify live spatial previews, selection, cross-mission movement and themes."""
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
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),MARTIN_ROOT=str(ROOT),MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()
instance,=json.loads(run(['hyprctl','instances','-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(action,*args):
    for _ in range(40):
        value=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in value:return value
        time.sleep(.2)
    raise RuntimeError('Shell not ready')
def form():return json.loads(ipc('desktopMapForm'))
def wait(predicate):
    for _ in range(80):
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())
def windows():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['initialClass']=='martin-map-qa']
def pointer(p,action='click',end=None):
    m=json.loads(run(['hyprctl','monitors','-j']))[0]
    args=['/tmp/martin-bundle-pointer',action,str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]
    if end:args += [str(round(end['x'])),str(round(end['y']))]
    run(args);time.sleep(.3)
apps=[]
out=Path.home()/'diagnostics/martin-desktop-map';out.mkdir(parents=True,exist_ok=True)
try:
    ipc('dismiss');run(['hyprctl','dispatch','workspace','name:Map source']);ipc('freeWindows')
    for i in range(2):
        apps.append(subprocess.Popen(['foot','--app-id=martin-map-qa','--title=Map app '+str(i),'-e','sleep','600'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    for _ in range(80):
        if len(windows())==2:break
        time.sleep(.1)
    assert len(windows())==2
    clients=windows();first=clients[0]['address'];outsider=clients[1]['address']
    for i,c in enumerate(clients):
        run(['hyprctl','dispatch','setfloating','address:'+c['address']])
        run(['hyprctl','dispatch','resizewindowpixel','exact 450 280,address:'+c['address']])
        run(['hyprctl','dispatch','movewindowpixel','exact '+str(100+i*650)+' 150,address:'+c['address']])
    run(['hyprctl','dispatch','workspace','name:Map destination']);ipc('freeWindows')
    run(['hyprctl','dispatch','workspace','name:Map source']);ipc('desktopMap')
    f=wait(lambda f:f['open'] and any(m['name']=='Map source' and len(m['windows'])==2 for m in f.get('missions',[])))
    pointer(f['find']);run(['wtype','Map '])
    f=wait(lambda f:f['search']=='Map ' and all(m['name'].startswith('Map ') for m in f['missions']))
    source=next(m for m in f['missions'] if m['name']=='Map source')
    pointer(next(w for w in source['windows'] if w['address']==first))
    wait(lambda f:f['selected']==first)
    print('PASS pointer selects a real spatial window preview',flush=True)
    # Retain the otherwise empty destination as a saved mission.
    meta=home/'.config/martin/missions.json';data=json.loads(meta.read_text());data['Map destination']=dict(goal='Map target',created=1);meta.write_text(json.dumps(data));time.sleep(.4)
    f=wait(lambda f:any(m['name']=='Map destination' for m in f['missions']))
    destination=next(m for m in f['missions'] if m['name']=='Map destination')
    pointer(destination['move'])
    for _ in range(50):
        if next(c for c in windows() if c['address']==first)['workspace']['name']=='Map destination':break
        time.sleep(.1)
    assert next(c for c in windows() if c['address']==first)['workspace']['name']=='Map destination'
    assert next(c for c in windows() if c['address']==outsider)['workspace']['name']=='Map source'
    print('PASS selected-window move preserves outsider',flush=True)
    f=wait(lambda f:any(m['name']=='Map destination' and len(m['windows'])==1 for m in f['missions']))
    src=next(m for m in f['missions'] if m['name']=='Map destination')['windows'][0]
    target=next(m for m in f['missions'] if m['name']=='Map source')['enter']
    pointer(src,'drag',target)
    for _ in range(50):
        if next(c for c in windows() if c['address']==first)['workspace']['name']=='Map source':break
        time.sleep(.1)
    assert next(c for c in windows() if c['address']==first)['workspace']['name']=='Map source'
    print('PASS actual drag moves a window between mission maps',flush=True)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',home/'.config/martin/os/theme.json')
        ipc('desktopMap');time.sleep(.5);assert form()['open'];run(['grim','-o','MARTIN-QA',str(out/(realm+'.png'))])
    print('PASS seven realm spatial map captures',flush=True)
    f=wait(lambda f:'find' in f)
    pointer(f['find']);run(['wtype','Map '])
    f=wait(lambda f:f['search']=='Map ' and any(m['name']=='Map source' and len(m['windows'])==2 for m in f['missions']))
    pointer(next(w for m in f['missions'] for w in m['windows'] if w['address']==first))
    run(['wtype','-k','Return']);wait(lambda f:not f['open']);time.sleep(.3)
    assert json.loads(run(['hyprctl','activewindow','-j']))['address']==first
    print('PASS keyboard Return focuses selected live app',flush=True)
    run(['hyprctl','output','create','headless','MAP-SECOND'])
    run(['hyprctl','keyword','monitor','MAP-SECOND,1280x720@60,1536x0,1'])
    run(['hyprctl','dispatch','focusmonitor','MARTIN-QA']);ipc('desktopMap')
    f=wait(lambda f:len(f['screens'])==2)
    assert next(m for m in f['screens'] if m['name']=='MAP-SECOND')['x']==1536
    run(['grim','-o','MARTIN-QA',str(out/'two-displays.png')])
    print('PASS actual second-output arrangement appears in the map',flush=True)
    run(['wtype','-k','Escape']);wait(lambda f:not f['open'])
    assert len(windows())==2
    print('PASS Escape preserves all live apps',flush=True)
finally:
    ipc('dismiss');time.sleep(.5)
    for app in apps:app.terminate()
    if any(m['name']=='MAP-SECOND' for m in json.loads(run(['hyprctl','monitors','-j']))):run(['hyprctl','output','remove','MAP-SECOND'])

time.sleep(.5)
assert "desktopMap" in run(["quickshell","-p",str(ROOT/"os/shell"),"ipc","show"])
print("PASS shell remains healthy after apps close",flush=True)
