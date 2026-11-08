"""Real pointer/keyboard review, apply and guarded undo with disposable local files."""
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
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),QT_QPA_PLATFORM='wayland')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(action,*args):
    for _ in range(50):
        result=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
        if 'Not ready' not in result:return result
        time.sleep(.1)
    raise RuntimeError('Isolated shell not ready: '+action)
def form():return json.loads(ipc('fileOperationsForm'))
def wait(predicate):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())
def click(p):
    monitor,=json.loads(run(['hyprctl','monitors','-j']))
    run(['/tmp/martin-bundle-pointer','click',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])]);time.sleep(.2)
def type_at(p,text):click(p);run(['wtype','-M','ctrl','-k','a','-m','ctrl',text])


def form():return json.loads(ipc('captureForm'))
out=runtime.parent/'capture-studio-captures';out.mkdir(exist_ok=True)
for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
    theme=home/'.config/martin/os/theme.json';temporary=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',temporary);temporary.replace(theme);time.sleep(.6)
    ipc('captureStudioShow');f=wait(lambda f:f.get('open') and not f['busy'] and 'screen' in f)
    old=f['selected']['path'] if f['selected'] else ''
    click(f['screen']);f=wait(lambda f:f.get('open') and not f['busy'] and f['selected'] and f['selected']['path']!=old and f['imageStatus']==1)
    monitor,=json.loads(run(['hyprctl','monitors','-j']));assert f['selected']['width']==monitor['width'] and f['selected']['height']==monitor['height']
    p=Path(f['selected']['path']);assert p.stat().st_mode & 0o777==0o600
    click(f['copy']);f=wait(lambda f:not f['busy'] and 'PNG copied' in f['message'])
    data=subprocess.check_output(['wl-paste','--type','image/png','--no-newline'],env=env,timeout=5);assert data==p.read_bytes()
    target=runtime.parent/(realm+' export '+str(time.time_ns())+'.png');type_at(f['destination'],str(target));click(form()['exportImage']);f=wait(lambda f:not f['busy'] and 'Exported PNG' in f['message']);assert target.read_bytes()==data
    click(f['exportImage']);wait(lambda f:not f['busy'] and 'already exists' in f['message']);assert target.read_bytes()==data
    run(['grim',str(out/(realm+'.png'))]);run(['wtype','-k','Escape'])
    ipc('captureStudioShow');f=wait(lambda f:f.get('open') and not f['busy'] and len(f['items'])>0);assert any(i['path']==str(p) for i in f['items'])
    run(['wtype','-k','Escape']);print('PASS',realm,'actual screen capture, image decode, PNG clipboard, no-overwrite export and history',flush=True)
