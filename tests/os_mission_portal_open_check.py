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


def form():return json.loads(ipc('missionFolderForm'))
application=home/'.local/share/applications/martin-portal-qa.desktop';application.parent.mkdir(parents=True,exist_ok=True)
helper=home/'portal-opener';record=home/'opened-portal.json'
helper.write_text('#!/usr/bin/python3\nimport json,os,sys\nfrom pathlib import Path\nPath.home().joinpath("opened-portal.json").write_text(json.dumps(sys.argv[1:]))\nos.execvp("foot",["foot","--app-id=martin-portal-qa","--title=Portal-QA","-e","sleep","30"])\n');helper.chmod(0o700)
application.write_text('[Desktop Entry]\nType=Application\nName=Portal QA\nExec='+str(helper)+' %f\nMimeType=text/plain;inode/directory;\nTerminal=false\n')
mime=home/'.config/mimeapps.list';original=mime.read_bytes() if mime.exists() else None
mime.write_text('[Default Applications]\ntext/plain=martin-portal-qa.desktop\ninode/directory=martin-portal-qa.desktop\n')
fixtures=runtime.parent/'portal-fixtures'
try:
    ipc('missionFolder');f=wait(lambda f:f.get('open') and not f['busy'] and 'folder' in f)
    type_at(f['folder'],str(fixtures));click(form()['link']);f=wait(lambda f:not f['busy'] and f['root']==str(fixtures) and len(f['entries'])==3)
    for p in [fixtures,fixtures/'A file.txt']:
        record.unlink(missing_ok=True)
        f=form();click(f['openFolder'] if p==fixtures else next(e for e in f['entries'] if e['path']==str(p)))
        for _ in range(100):
            if record.exists() and any(c['class']=='martin-portal-qa' for c in json.loads(run(['hyprctl','clients','-j']))):break
            time.sleep(.1)
        assert record.exists() and json.loads(record.read_text())==[str(p)]
        assert any(c['class']=='martin-portal-qa' for c in json.loads(run(['hyprctl','clients','-j'])))
        for c in json.loads(run(['hyprctl','clients','-j'])):
            if c['class']=='martin-portal-qa':run(['hyprctl','dispatch','closewindow','address:'+c['address']])
        print('PASS explicit portal Open maps a real app with exact path',p,flush=True)
    saved=json.loads((home/'.config/martin/missions.json').read_text());assert saved[f['mission']]['folder']==str(fixtures)
    click(form()['unlink']);wait(lambda f:not f['root']);run(['wtype','-k','Escape'])
finally:
    if original is None:mime.unlink(missing_ok=True)
    else:mime.write_bytes(original)
    for c in json.loads(run(['hyprctl','clients','-j'])):
        if c['class']=='martin-portal-qa':run(['hyprctl','dispatch','closewindow','address:'+c['address']])
