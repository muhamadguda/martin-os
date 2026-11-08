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
ipc('captureStudioShow');f=wait(lambda f:f.get('open') and not f['busy'] and 'region' in f)
old=f['selected']['path'] if f['selected'] else ''
def selection_ready():
    for _ in range(100):
        layers=json.loads(run(['hyprctl','layers','-j']))
        if any(l['namespace']=='selection' for o in layers.values() for g in o['levels'].values() for l in g):return
        time.sleep(.1)
    raise AssertionError('Region selector did not appear')
click(f['region']);selection_ready()
m,=json.loads(run(['hyprctl','monitors','-j']))
run(['/tmp/martin-bundle-pointer','drag-slow','100','100',str(m['width']),str(m['height']),'399','299'])
f=wait(lambda f:f.get('open') and not f['busy'] and f['selected'] and f['selected']['path']!=old and f['imageStatus']==1)
assert f['selected']['width']==300 and f['selected']['height']==200,f
count=len(f['items']);click(f['region']);selection_ready();run(['wtype','-k','Escape']);f=wait(lambda f:f.get('open') and not f['busy'] and 'cancelled' in f['message']);assert len(f['items'])==count
run(['wtype','-k','Escape']);print('PASS actual region pointer selection captures 300×200 and Escape cancels without a new image',flush=True)
