#!/usr/bin/env python3
"""Exercise pocket creation, edge buttons, learned sizing and release on real windows."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
runtime = Path(sys.argv[1]).resolve()
assert runtime.name == 'run' and runtime.parent.name.startswith('mqa-')
home = runtime.parent / 'home'
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home/'.config'), XDG_RUNTIME_DIR=str(runtime),
           MARTIN_ROOT=str(ROOT), MARTIN_OS_TEST='1', MARTIN_OS_SESSION='0', MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)


def run(args): return subprocess.check_output(args, env=env, text=True, timeout=15).strip()


instance, = json.loads(run(['hyprctl', 'instances', '-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'], WAYLAND_DISPLAY=instance['wl_socket'])


def ipc(action, *args):
    for _ in range(30):
        value = run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in value: return value
        time.sleep(.1)
    raise RuntimeError('Test shell not ready')


def form(): return json.loads(ipc('pocketForm'))
def clients(): return {c['address']:c for c in json.loads(run(['hyprctl','clients','-j'])) if c['initialClass']=='martin-pocket-qa'}


def wait(predicate):
    for _ in range(80):
        f=form()
        if predicate(f): return f
        time.sleep(.1)
    raise AssertionError(form())


def point(p):
    monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
    run(['/tmp/martin-bundle-pointer','click',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])])
    time.sleep(.25)


def request(action, **kw):
    f=wait(lambda f:not f['busy'] and not f['loading'])
    version=f['version']
    ipc('pocketRequest',json.dumps(dict(action=action,version=version,**kw)))
    return wait(lambda f:not f['busy'] and f['version']!=version)


def rail_click():
    for _ in range(40):
        layers=json.loads(run(['hyprctl','layers','-j']))
        matches=[l for o in layers.values() for g in o['levels'].values() for l in g if l['namespace']=='martin-pocket-rail']
        if matches:break
        time.sleep(.1)
    panel=matches[0]
    f=wait(lambda f:len(f.get('rail',[]))>0)
    point(dict(x=panel['x']+f['rail'][0]['x'],y=panel['y']+f['rail'][0]['y']))


procs=[]
out=Path.home()/'diagnostics/martin-app-pockets';out.mkdir(parents=True,exist_ok=True)
try:
    ipc('pockets'); f=wait(lambda f:not f['loading'])
    for item in f['items']: request('release',id=item['id'])
    ipc('dismiss');run(['hyprctl','dispatch','workspace','1']);ipc('freeWindows')
    for i in range(2):
        procs.append(subprocess.Popen(['foot','--app-id=martin-pocket-qa','--title=Pocket '+str(i),'-e','sleep','600'],env=env,
                                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    for _ in range(60):
        if len(clients())==2:break
        time.sleep(.1)
    assert len(clients())==2
    time.sleep(.7)
    for i,a in enumerate(clients()):
        run(['hyprctl','dispatch','setfloating','address:'+a])
        run(['hyprctl','dispatch','resizewindowpixel','exact 420 280,address:'+a])
        run(['hyprctl','dispatch','movewindowpixel',f'exact {60+i*500} 100,address:'+a])
    time.sleep(.4); original=clients()
    ipc('pockets');f=wait(lambda f:len(f.get('choices',[]))==2 and not f['loading'])
    point(f['name']);run(['wtype','Terminal pocket']);point(f['choices'][0]);point(form()['save'])
    f=wait(lambda f:len(f['items'])==1 and not f['busy']);item=f['items'][0]
    a=item['member']['address'];other=next(key for key in original if key!=a)
    run(['grim',str(out/'created.png')]);ipc('dismiss');time.sleep(.4)
    rail_click();wait(lambda f:not f['items'][0]['shown'])
    assert clients()[a]['workspace']['name'].startswith('special:martin-pocket-')
    assert clients()[other]['workspace']==original[other]['workspace']
    assert clients()[other]['at']==original[other]['at']
    print('PASS real pointer: pocket creation and edge-button parking; outsider unchanged',flush=True)
    run(['hyprctl','dispatch','workspace','name:Pocket destination']);time.sleep(.3)
    rail_click();wait(lambda f:f['items'][0]['shown']);time.sleep(.4)
    current=clients()[a]
    assert current['workspace']['name']=='Pocket destination'
    assert current['floating'] and current['size']==original[a]['size']
    assert clients()[other]['workspace']['id']==1
    # Tiling the mission must leave its pocket floating.
    ipc('tileWindows');time.sleep(.4);assert clients()[a]['floating']
    run(['hyprctl','dispatch','resizewindowpixel','exact 510 310,address:'+a]);time.sleep(.3)
    rail_click();wait(lambda f:not f['items'][0]['shown'])
    rail_click();wait(lambda f:f['items'][0]['shown']);time.sleep(.4)
    assert clients()[a]['size']==[510,310],clients()[a]['size']
    print('PASS cross-mission pull-out, tiling exclusion and learned size',flush=True)
    # Parked windows stay out of the ordinary switcher.
    rail_click();wait(lambda f:not f['items'][0]['shown']);ipc('windows');time.sleep(.4)
    windowform=json.loads(ipc('windowForm'));assert 'address:'+a not in windowform.get('order',[])
    ipc('dismiss')
    tiled=subprocess.Popen(['foot','--app-id=martin-pocket-clearance-qa','--title=Pocket clearance','-e','sleep','300'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    procs.append(tiled)
    time.sleep(.6)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        for src,dst in [('shell/theme.json','theme.json'),('hypr/theme.conf','hypr-theme.conf')]:
            shutil.copy2(ROOT/'identity/themes'/realm/src,home/'.config/martin/os'/dst)
        run(['hyprctl','reload']);time.sleep(1)
        layers=json.loads(run(['hyprctl','layers','-j']))
        panel=next(l for o in layers.values() for g in o['levels'].values() for l in g if l['namespace']=='martin-pocket-rail')
        client=next(c for c in json.loads(run(['hyprctl','clients','-j'])) if c['pid']==tiled.pid)
        assert client['at'][0]+client['size'][0]<=panel['x'],(realm,client,panel)
        run(['grim',str(out/(realm+'-rail.png'))])
        rail_click();wait(lambda f:f['items'][0]['shown'])
        rail_click();wait(lambda f:not f['items'][0]['shown'])
        ipc('pockets');time.sleep(1);assert form()['open'];run(['grim',str(out/(realm+'.png'))]);ipc('dismiss')
    tiled.terminate();tiled.wait(timeout=3)
    print('PASS seven realms: rail outside tiled app, actual pull-out/park clicks, themed sheets',flush=True)
    request('release',id=item['id']);wait(lambda f:not f['items']);time.sleep(.4)
    assert clients()[a]['workspace']['name']=='Pocket destination'
    assert len(clients())==2
    print('PASS release returns live app to current mission without closing it',flush=True)
    # Closed members retain an editable named pocket without adopting another app.
    c=clients()[a];member={key:c[key] for key in ('address','pid','initialClass')}
    request('save',name='Reusable pocket',member=member)
    run(['hyprctl','dispatch','closewindow','address:'+a])
    wait(lambda f:f['items'] and not f['items'][0]['available'])
    request('release',id=form()['items'][0]['id']);wait(lambda f:not f['items'])
    print('PASS closed-window expiry and empty-pocket removal',flush=True)
finally:
    ipc('dismiss')
    for proc in procs:
        if proc.poll() is None:proc.terminate()
        try:proc.wait(timeout=3)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
