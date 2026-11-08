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
fixtures=runtime.parent/'file-review-fixtures';fixtures.mkdir(exist_ok=True)
out=runtime.parent/'file-review-captures';out.mkdir(exist_ok=True)
preferences=home/'.config/martin/os/ui-preferences.json';preferences.write_text('{"textScale":1.25,"reducedMotion":true}')
for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
    theme=home/'.config/martin/os/theme.json';temporary=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',temporary);temporary.replace(theme);time.sleep(.4)
    source=fixtures/(realm+' source '+str(time.time_ns()));source.mkdir(exist_ok=True)
    dest=fixtures/(realm+' destination '+str(time.time_ns()));dest.mkdir(exist_ok=True)
    files=[source/'A file #1.txt',source/'مرحبا.txt']
    for i,p in enumerate(files):p.write_text('original '+str(i))
    ipc('fileOperations');f=wait(lambda f:f.get('open') and not f['busy'] and 'sources' in f)
    subprocess.run(['wl-copy','--type','text/uri-list'],input='\r\n'.join(p.as_uri() for p in files)+'\r\n',text=True,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
    click(f['clipboard']);f=wait(lambda f:not f['busy'] and f.get('paths')==[str(p) for p in files])
    type_at(f['sources'],'\n'.join(str(p) for p in files));type_at(form()['destination'],str(dest))
    click(form()['preview']);f=wait(lambda f:not f['busy'] and bool(f['token']))
    assert len(f['rows'])==2 and not list(dest.iterdir())
    run(['grim',str(out/(realm+'-copy-review.png'))])
    click(f['apply']);f=wait(lambda f:not f['busy'] and any(r.get('phase')=='done' for r in f['rows']))
    assert all((dest/p.name).read_bytes()==p.read_bytes() for p in files)
    assert not f['token']
    receipt=f['receipts'][0]['id'];click(f['undoLatest'])
    f=wait(lambda f:not f['busy'] and bool(f['token']))
    assert list(dest.iterdir()) and all(r['operation']=='remove-copy' for r in f['rows'])
    click(f['apply']);wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']))
    assert not list(dest.iterdir()) and all(p.exists() for p in files)
    # Prefix mode uses the same exact review and actual Apply button.
    click(form()['rename']);type_at(form()['prefix'],'Reviewed ');click(form()['preview'])
    f=wait(lambda f:not f['busy'] and bool(f['token']));run(['grim',str(out/(realm+'-rename-review.png'))])
    click(f['apply']);f=wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']))
    assert all(not p.exists() and p.with_name('Reviewed '+p.name).exists() for p in files)
    receipt=f['receipts'][0]['id'];click(f['undoLatest'])
    f=wait(lambda f:not f['busy'] and bool(f['token']));click(f['apply']);wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']))
    assert all(p.read_text()=='original '+str(i) for i,p in enumerate(files))
    click(form()['move']);type_at(form()['destination'],str(dest));click(form()['preview'])
    f=wait(lambda f:not f['busy'] and bool(f['token']));click(f['apply'])
    f=wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']))
    assert all(not p.exists() and (dest/p.name).exists() for p in files)
    click(f['undoLatest']);f=wait(lambda f:not f['busy'] and bool(f['token']));click(f['apply'])
    wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']))
    assert all(p.read_text()=='original '+str(i) for i,p in enumerate(files))
    run(['wtype','-k','Escape']);time.sleep(.3)
    print('PASS',realm,'real copy/move/rename review, Apply, reviewed undo and original preservation',flush=True)
print('Captures:',out)

# The shelf entry carries selected paths through the actual native button.
ipc('stagingShelf')
def shelf():return json.loads(ipc('shelfForm'))
for _ in range(100):
    f=shelf()
    if f.get('open') and not f['busy'] and not f['loading'] and 'review' in f:break
    time.sleep(.1)
version=f['version'];ipc('shelfRequest',json.dumps({'action':'stage','urls':[p.as_uri() for p in files]}))
for _ in range(100):
    f=shelf()
    if not f['busy'] and f['version']!=version:break
    time.sleep(.1)
layer=next(l for o in json.loads(run(['hyprctl','layers','-j'])).values() for g in o['levels'].values() for l in g if l['namespace']=='martin-staging-shelf')
def shelfclick(p):click({'x':layer['x']+p['x'],'y':layer['y']+p['y']})
for p in files:
    f=shelf();item=next(i for i in f['items'] if i['path']==str(p))
    shelfclick(next(r for r in f['files'] if r['id']==item['id'])['select'])
f=shelf();shelfclick(f['review'])
f=wait(lambda f:f.get('open') and not f['busy'] and f['paths']==[str(p) for p in files])
print('PASS selected shelf files open the real review panel',flush=True)
run(['wtype','-k','Escape'])
