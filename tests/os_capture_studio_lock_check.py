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
ipc('captureStudioShow');f=wait(lambda f:f.get('open') and not f['busy'] and f['selected'])
target=runtime.parent/'occupied-capture-export.png';target.write_bytes(b'keep original')
type_at(f['destination'],str(target));click(form()['exportImage']);wait(lambda f:not f['busy'] and 'already exists' in f['message']);assert target.read_bytes()==b'keep original'
captures=home/'.local/share/martin/captures';count=len(list(captures.glob('capture-*.png')))
ipc('lock')
for _ in range(100):
    if json.loads(ipc('status'))['locked']:break
    time.sleep(.1)
assert json.loads(ipc('status'))['locked']
ipc('captureStudioShow');time.sleep(.5)
layers=json.loads(run(['hyprctl','layers','-j']))
assert not any(l['namespace']=='martin-capture-studio' for o in layers.values() for g in o['levels'].values() for l in g)
assert len(list(captures.glob('capture-*.png')))==count
print('PASS existing export remains unchanged; actual private lock hides studio and refuses reopening',flush=True)
