#!/usr/bin/env python3
"""Real display trials, confirmation and detached rollback on isolated outputs."""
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
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),
         MARTIN_ROOT=str(ROOT),MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_WS='ws://127.0.0.1:1',PYTHONPATH=str(ROOT))
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)


def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()


instance,=json.loads(run(['hyprctl','instances','-j']))
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])


def ipc(action,*args):
    for _ in range(30):
        value=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in value:return value
        time.sleep(.1)
    raise RuntimeError('Test shell not ready')


def form():return json.loads(ipc('displayForm'))
def monitors():return json.loads(run(['hyprctl','monitors','-j']))


def wait(predicate):
    for _ in range(100):
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())


def request(action,**kw):
    f=wait(lambda f:not f['busy'] and not f['loading'])
    version=f['version'];ipc('displayRequest',json.dumps(dict(action=action,version=version,**kw)))
    return wait(lambda f:not f['busy'] and f['version']!=version)


def point(p,target=None):
    screens=monitors()
    layers=json.loads(run(['hyprctl','layers','-j']))
    target=target or next((name for name,o in layers.items() for g in o['levels'].values() for l in g if l['namespace']=='martin-display-setups'), 'MARTIN-QA')
    m=next(m for m in screens if m['name']==target)
    run(['hyprctl','dispatch','movecursor',str(round(m['x']+p['x'])),str(round(m['y']+p['y']))])
    run(['/tmp/martin-bundle-pointer','click-current','0','0','1536','864']);time.sleep(.25)


def backend(value):
    return json.loads(subprocess.check_output(['python3','-m','martin.display_setups'],input=json.dumps(value),env=env,text=True,timeout=15))


out=Path.home()/'diagnostics/martin-display-setups';out.mkdir(parents=True,exist_ok=True)
shell=None
app=None
try:
    ipc('displays');f=wait(lambda f:not f['loading'])
    if f['pending'].get('active'):request('revert',trial=f['pending']['id'])
    for item in f['items']:request('delete',id=item['id'])
    if not any(m['name']=='DISPLAY-SECOND' for m in monitors()):run(['hyprctl','output','create','headless','DISPLAY-SECOND'])
    run(['hyprctl','keyword','monitor','MARTIN-QA,1536x864@60,0x0,1'])
    run(['hyprctl','keyword','monitor','DISPLAY-SECOND,1280x720@60,1536x0,1'])
    ipc('dismiss');run(['hyprctl','dispatch','focusmonitor','MARTIN-QA']);ipc('freeWindows')
    app=subprocess.Popen(['foot','--app-id=martin-display-qa','--title=Display placement','-e','sleep','600'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(80):
        windows=[c for c in json.loads(run(['hyprctl','clients','-j'])) if c['initialClass']=='martin-display-qa']
        if windows:break
        time.sleep(.1)
    client=windows[0];address=client['address']
    run(['hyprctl','dispatch','setfloating','address:'+address])
    run(['hyprctl','dispatch','resizewindowpixel','exact 450 280,address:'+address])
    run(['hyprctl','dispatch','movewindowpixel','exact 180 160,address:'+address]);time.sleep(.3)
    placement=next(c for c in json.loads(run(['hyprctl','clients','-j'])) if c['address']==address)
    run(['hyprctl','dispatch','focusmonitor','MARTIN-QA']);ipc('displays');time.sleep(.7)
    f=wait(lambda f:len(f['monitors'])==2 and not f['loading'] and 'name' in f)
    point(f['name']);run(['wtype','Desk layout']);point(form()['save'])
    f=wait(lambda f:len(f['items'])==1 and not f['busy']);item=f['items'][0]
    assert item['name']=='Desk layout' and item['matches']
    baseline={m['name']:(m['x'],m['y'],m['scale'],m['transform']) for m in monitors()}
    print('PASS actual pointer saves a two-display setup',flush=True)
    run(['hyprctl','keyword','monitor','DISPLAY-SECOND,1280x720@60,0x864,1,transform,1']);time.sleep(.4)
    run(['hyprctl','dispatch','movewindowpixel','exact 600 420,address:'+address])
    request('apply',id=item['id']);f=wait(lambda f:f['pending'].get('active'))
    actual={m['name']:(m['x'],m['y'],m['scale'],m['transform']) for m in monitors()}
    assert actual==baseline,(actual,baseline)
    restored=next(c for c in json.loads(run(['hyprctl','clients','-j'])) if c['address']==address)
    assert restored['at']==placement['at'] and restored['size']==placement['size'],(restored,placement)
    print('PASS live floating-window placement restored',flush=True)
    # Close the manager and use the persistent actual Keep button.
    ipc("dismiss");time.sleep(.3)
    # Use the actual Keep button, positioned by the compositor layer.
    layers=json.loads(run(['hyprctl','layers','-j']))
    target,panel=next((name,l) for name,o in layers.items() for g in o['levels'].values() for l in g if l['namespace']=='martin-display-trial')
    geometry=wait(lambda f:'keep' in f['trialGeometry'])['trialGeometry']['keep']
    m=next(m for m in monitors() if m['name']==target)
    point(dict(x=panel['x']-m['x']+geometry['x'],y=panel['y']-m['y']+geometry['y']),target)
    f=wait(lambda f:not f['pending'].get('active'))
    assert f['items'][0]['confirmed']
    print('PASS trial restores placement/rotation and actual Keep confirms it',flush=True)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',home/'.config/martin/os/theme.json')
        ipc('displays');time.sleep(.5);assert form()['open'];run(['grim','-o','MARTIN-QA',str(out/(realm+'.png'))])
    print('PASS seven realm display sheets',flush=True)
    # Opt-in automatic matching uses only confirmed hardware-identical layouts.
    request('automatic',enabled=True)
    run(['hyprctl','keyword','monitor','DISPLAY-SECOND,1280x720@60,0x864,1'])
    request('hotplug');f=wait(lambda f:f['pending'].get('active'))
    assert next(m for m in monitors() if m['name']=='DISPLAY-SECOND')['x']==1536
    request('keep',trial=f['pending']['id'])
    run(['hyprctl','output','remove','DISPLAY-SECOND']);time.sleep(2)
    run(['hyprctl','output','create','headless','DISPLAY-SECOND'])
    f=wait(lambda f:f['pending'].get('active'))
    assert next(m for m in monitors() if m['name']=='DISPLAY-SECOND')['x']==1536
    request('keep',trial=f['pending']['id']);request('automatic',enabled=False)
    print('PASS confirmed-layout matching and actual disconnect/reconnect watcher',flush=True)
    # Now prove rollback independently of all shell UI and IPC.
    run(['hyprctl','keyword','monitor','DISPLAY-SECOND,1280x720@60,0x864,1']);time.sleep(.4)
    before={m['name']:(m['x'],m['y'],m['scale'],m['transform']) for m in monitors()}
    request('apply',id=item['id']);f=wait(lambda f:f['pending'].get('active'))
    deadline=f['pending']['deadline']
    run(['quickshell','kill','-p',str(ROOT/'os/shell')])
    print('Trial UI stopped; waiting for the independent rollback watchdog',flush=True)
    while time.time()<deadline+2:time.sleep(.25)
    reply=backend(dict(action='list'))
    assert not reply['pending'].get('active'),reply
    actual={m['name']:(m['x'],m['y'],m['scale'],m['transform']) for m in monitors()}
    assert actual==before,(actual,before)
    print('PASS detached watchdog restores layout after the UI shell is stopped',flush=True)
finally:
    if app is not None:app.terminate()
    receipt=backend(dict(action='list'))
    if receipt.get('pending',{}).get('active'):backend(dict(action='revert',version=receipt['version'],trial=receipt['pending']['id']))
    if any(m['name']=='DISPLAY-SECOND' for m in monitors()):run(['hyprctl','output','remove','DISPLAY-SECOND'])
    # Leave a single isolated shell available for subsequent feature checks.
    listing=run(['quickshell','list','--all','--json'])
    for existing in (json.loads(listing) if listing.startswith('[') else []):
        if existing['config_path']==str(ROOT/'os/shell/shell.qml'):os.kill(existing['pid'],15)
    subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=(runtime.parent/'display-restart.log').open('w'),stderr=subprocess.STDOUT,start_new_session=True)
