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

fixtures=runtime.parent/'portal-fixtures';fixtures.mkdir(exist_ok=True)
child=fixtures/'Child folder';child.mkdir(exist_ok=True)
(child/'مرحبا #1.txt').write_text('original');(fixtures/'A file.txt').write_text('unchanged');(fixtures/'unavailable').symlink_to('/etc') if not (fixtures/'unavailable').exists() else None
out=runtime.parent/'portal-captures';out.mkdir(exist_ok=True)
def form():return json.loads(ipc('missionFolderForm'))
for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
    theme=home/'.config/martin/os/theme.json';temporary=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',temporary);temporary.replace(theme);time.sleep(.6)
    ipc('missionFolder');f=wait(lambda f:f.get('open') and not f['busy'] and 'folder' in f)
    type_at(f['folder'],str(fixtures));click(form()['link']);f=wait(lambda f:not f['busy'] and f['root']==str(fixtures) and len(f['entries'])==3)
    run(['grim',str(out/(realm+'.png'))])
    click(next(e for e in f['entries'] if e['kind']=='folder'));f=wait(lambda f:not f['busy'] and f['path']==str(child))
    assert len(f['entries'])==1
    click(f['up']);f=wait(lambda f:not f['busy'] and f['path']==str(fixtures) and len(f['entries'])==3)
    run(['wtype','-k','Escape']);ipc('missionFolder');f=wait(lambda f:f.get('open') and not f['busy'] and f['root']==str(fixtures) and len(f['entries'])==3)
    click(f['unlink']);wait(lambda f:not f['busy'] and not f['root'])
    assert (child/'مرحبا #1.txt').read_text()=='original' and (fixtures/'A file.txt').read_text()=='unchanged'
    run(['wtype','-k','Escape']);print('PASS',realm,'native folder link, browse, Up, persistent reopen and unlink',flush=True)
