#!/usr/bin/env python3
"""Verify UI surfaces on an already running, isolated os_nested.py preview."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('runtime', type=Path)
parser.add_argument('--lock-only', action='store_true')
parser.add_argument('--realms', nargs='+', choices=['halo','monolith','solace','vanguard','atlas','tide','observatory'], default=['halo','monolith','solace','vanguard','atlas','tide','observatory'])
parser.add_argument('--assets', action='store_true', help='Render the new realm wallpapers inside this test desktop')
parser.add_argument('--interactions',action='store_true',help='Check actual mission-creation clicks in each realm without locking afterward')
parser.add_argument('--window-interactions',action='store_true',help='Click and drag the actual floating window frame')
parser.add_argument('--orb-interactions',action='store_true',help='Click both Observatory orbs and verify their final centre matches')
parser.add_argument('--keyboard-interactions',action='store_true',help='Verify cycle actions, arrows, Enter, and Escape with real app windows')
parser.add_argument('--navigation-interactions',action='store_true',help='Use previews to switch, minimize, restore, and drag real apps between missions')
parser.add_argument('--stop', action='store_true', help='Stop only the isolated test compositor')
parser.add_argument('--output', type=Path, default=ROOT / 'os/previews')
args = parser.parse_args()
runtime = args.runtime.resolve()
assert runtime.parent.name.startswith('mqa-') and runtime.name == 'run', 'Only isolated QA runtime directories are allowed'
home = runtime.parent / 'home'
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
           XDG_RUNTIME_DIR=str(runtime), MARTIN_OS_TEST='1', MARTIN_OS_SESSION='0',
           MARTIN_ROOT=str(ROOT), MARTIN_WS='ws://127.0.0.1:1')
env.pop('XDG_SESSION_ID', None)
env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
def run(cmd):
    return subprocess.run(cmd, env=env, text=True, capture_output=True, check=True, timeout=15).stdout
instances = json.loads(run(['hyprctl', 'instances', '-j']))
assert len(instances) == 1, 'Expected one isolated compositor'
env['HYPRLAND_INSTANCE_SIGNATURE'] = instances[0]['instance']
env['WAYLAND_DISPLAY'] = instances[0]['wl_socket']
if args.stop:
    run(['hyprctl', 'dispatch', 'exit'])
    raise SystemExit(0)
if args.assets:
    for name in ['atlas','tide','observatory']:
        subprocess.run(['python3','-m','forge','wallpaper',name],env=env,cwd=ROOT/'identity',check=True,timeout=120)
        subprocess.run(['/home/guda/.local/share/martin/venv/bin/python','-m','forge','sounds',name],env=env,cwd=ROOT/'identity',check=True,timeout=30)
    raise SystemExit(0)
args.output.mkdir(parents=True, exist_ok=True)
def ipc(verb):
    for _ in range(20):
        result=run(['quickshell', '-p', str(ROOT/'os/shell'), 'ipc', 'call', 'shell', verb]).strip()
        if 'Not ready' not in result:
            return result
        time.sleep(0.2)
    raise RuntimeError('Quickshell IPC did not become ready: '+verb)
def capture(name):
    time.sleep(0.7)
    run(['grim', str(args.output/(name+'.png'))])
def realm(name):
    config = home/'.config/martin/os'
    for source, target in [('shell/theme.json','theme.json'),('hypr/theme.conf','hypr-theme.conf')]:
        temp = config/(target+'.tmp')
        shutil.copy2(ROOT/'identity/themes'/name/source, temp)
        temp.replace(config/target)
    run(['hyprctl','reload'])
    time.sleep(1.0)
def pointer(verb,x,y):
    monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
    run(['/tmp/martin-qa-pointer',verb,str(round(x)),str(round(y)),str(monitor['width']),str(monitor['height'])])
    time.sleep(0.3)
if args.window_interactions or args.navigation_interactions or args.orb_interactions or args.interactions:
    subprocess.run(['cc',str(ROOT/'tests/wayland_pointer.c'),'-o','/tmp/martin-qa-pointer','-lwayland-client'],check=True)
def mission_check(name):
    realm(name)
    ipc('create');time.sleep(1)
    form=json.loads(ipc('missionForm'))
    pointer('click',form['create']['x'],form['create']['y'])
    form=json.loads(ipc('missionForm'))
    assert form['error'], 'Empty name must give visible feedback'
    pointer('click',form['name']['x'],form['name']['y'])
    mission='QA '+name
    run(['wtype',mission])
    pointer('click',form['create']['x'],form['create']['y'])
    workspace=json.loads(run(['hyprctl','activeworkspace','-j']))
    assert workspace['name']==mission, (name,workspace)
    saved=json.loads((home/'.config/martin/missions.json').read_text())
    assert mission in saved, name
    print('PASS',name,'real mouse mission creation, feedback, persistence, and workspace entry',flush=True)
if args.interactions:
    for name in args.realms: mission_check(name)
    raise SystemExit(0)
if args.orb_interactions:
    realm('observatory');time.sleep(1)
    for origin in ['desktop','edge']:
        form=json.loads(ipc('orbForm'));assert not form['open']
        pointer('click',form[origin]['x'],form[origin]['y']);time.sleep(1)
        form=json.loads(ipc('orbForm'));assert form['open'],origin+' orb did not open'
        assert abs(form['portal']['x']-form['desktop']['x'])<1 and abs(form['portal']['y']-form['desktop']['y'])<1,form
        capture('observatory-'+origin+'-orb')
        pointer('click',form['portal']['x'],form['portal']['y']);time.sleep(0.5)
        assert not json.loads(ipc('orbForm'))['open'],'Core orb did not close field'
    print('PASS Observatory: actual desktop and edge orb clicks, common final centre, core click closes',flush=True)
    raise SystemExit(0)
if args.keyboard_interactions:
    realm('tide')
    procs=[]
    try:
        for title in ['Keyboard first','Keyboard second','Keyboard third']:
            procs.append(subprocess.Popen(['foot','--app-id=martin-keyboard-qa','--title='+title,'-e','sleep','120'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        def clients():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-keyboard-qa']
        for _ in range(40):
            if len(clients())==3:break
            time.sleep(0.15)
        assert len(clients())==3,'Need three keyboard test apps'
        def active():return json.loads(run(['hyprctl','activewindow','-j']))['address']
        original=active()
        ipc('cycle');time.sleep(0.8)
        assert json.loads(ipc('windowForm'))['open'],'Cycle must open switcher'
        run(['wtype','-k','Return']);time.sleep(0.5)
        assert not json.loads(ipc('windowForm'))['open'],'Enter must accept cycle selection'
        assert active()!=original,('Cycle must focus another app',original,json.loads(ipc('windowForm')),clients())
        ipc('previous');time.sleep(0.8)
        run(['wtype','-k','Return']);time.sleep(0.5)
        assert not json.loads(ipc('windowForm'))['open'],'Reverse cycle must dismiss'
        before=active()
        ipc('windows');time.sleep(0.8)
        run(['wtype','-k','Escape']);time.sleep(0.5)
        assert not json.loads(ipc('windowForm'))['open'],'Escape must dismiss'
        assert active()==before,'Escape must preserve focus'
        ipc('windows');time.sleep(0.8)
        run(['wtype','-k','Right','-k','Return']);time.sleep(0.5)
        assert not json.loads(ipc('windowForm'))['open'],'Enter must accept arrow selection'
        assert active()!=before,'Arrow selection must change focused app'
        print('PASS switcher keyboard: cycle and reverse actions, Escape preserves focus, arrows and Enter (compositor shortcut injection unsupported)',flush=True)
    finally:
        for proc in procs:
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=5)
    raise SystemExit(0)
if args.navigation_interactions:
    realm('tide')
    run(['hyprctl','keyword','unbind','SUPER,mouse:272'])
    run(['hyprctl','keyword','unbind','SUPER,mouse:273'])
    procs=[]
    try:
        for title in ['Sketchbook','Reading notes','Build log']:
            procs.append(subprocess.Popen(['foot','--app-id=martin-navigation-qa','--title='+title,'-e','sleep','120'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        def clients():return [c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-navigation-qa']
        for _ in range(40):
            if len(clients())==3:break
            time.sleep(0.15)
        assert len(clients())==3,'Need three real test apps'
        app=clients()[0]
        ipc('windows');time.sleep(1)
        capture('navigation-three-apps')
        form=json.loads(ipc('windowForm'));assert len(form['rows'])==3,form
        row=next(r for r in form['rows'] if r['address']=='address:'+app['address'])
        destination=next(m for m in form['missions'] if m['name']=='Design studio')
        monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','drag',str(round(row['point']['x'])),str(round(row['point']['y'])),str(monitor['width']),str(monitor['height']),str(round(destination['point']['x'])),str(round(destination['point']['y']))])
        time.sleep(1)
        app=next(c for c in clients() if c['address']==app['address'])
        assert app['workspace']['name']=='Design studio',('Preview drag did not move mission',app)
        form=json.loads(ipc('windowForm'))
        row=next(r for r in form['rows'] if r['address']=='address:'+app['address'])
        pointer('click',row['point']['x'],row['point']['y']);time.sleep(1)
        assert json.loads(run(['hyprctl','activewindow','-j']))['address']==app['address'],'One-click return failed'
        assert json.loads(run(['hyprctl','activeworkspace','-j']))['name']=='Design studio','Return must switch mission'
        assert not json.loads(ipc('windowForm'))['open'],'Return must dismiss overview'
        ipc('windows');time.sleep(1)
        form=json.loads(ipc('windowForm'));row=next(r for r in form['rows'] if r['address']=='address:'+app['address'])
        pointer('click',row['minimize']['x'],row['minimize']['y']);time.sleep(0.5)
        assert next(c for c in clients() if c['address']==app['address'])['workspace']['name']=='special:martin-hidden','Card minimize failed'
        form=json.loads(ipc('windowForm'));pointer('click',form['minimized']['x'],form['minimized']['y'])
        form=json.loads(ipc('windowForm'));assert len(form['rows'])==1,form
        capture('navigation-minimized-only')
        pointer('click',form['rows'][0]['point']['x'],form['rows'][0]['point']['y']);time.sleep(1)
        assert next(c for c in clients() if c['address']==app['address'])['workspace']['name']=='Design studio','Restore must return to original mission'
        assert not json.loads(ipc('windowForm'))['open'],'Restore must need only one click'
        print('PASS multi-window navigation: preview drag to mission, one-click return across missions, card minimize, minimized filter, one-click restore to origin',flush=True)
    finally:
        for proc in procs:
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=5)
    raise SystemExit(0)
def window_check():
    proc=subprocess.Popen(['foot','--app-id=martin-qa','-e','sleep','120'], env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        client=None
        for _ in range(30):
            client=next((c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-qa'),None)
            if client: break
            time.sleep(0.1)
        assert client, 'Test window did not appear'
        addr='address:'+client['address']
        def dispatch(verb,arg):
            assert run(['hyprctl','dispatch',verb,arg]).strip()=='ok', (verb,arg)
            time.sleep(0.15)
        def current():
            return next(c for c in json.loads(run(['hyprctl','clients','-j'])) if c['address']==client['address'])
        dispatch('setfloating',addr)
        before=current()
        assert before['floating']
        dispatch('movewindowpixel','50 0,'+addr)
        assert current()['at'][0]==before['at'][0]+50
        before=current()
        dispatch('resizewindowpixel','80 60,'+addr)
        assert current()['size']==[before['size'][0]+80,before['size'][1]+60]
        dispatch('movetoworkspacesilent','special:martin-hidden,'+addr)
        assert current()['workspace']['name']=='special:martin-hidden'
        dispatch('movetoworkspacesilent','1,'+addr)
        assert current()['workspace']['id']==1
        dispatch('settiled',addr)
        assert not current()['floating']
        dispatch('closewindow',addr)
        print('PASS disposable window: move, resize, hide, restore, tile, close',flush=True)
    finally:
        proc.terminate()
        proc.wait(timeout=5)
if args.window_interactions:
    run(['hyprctl','keyword','unbind','SUPER,mouse:272'])
    run(['hyprctl','keyword','unbind','SUPER,mouse:273'])
    proc=subprocess.Popen(['foot','--app-id=martin-frame-qa','-e','sleep','120'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        def client():
            return next((c for c in json.loads(run(['hyprctl','clients','-j'])) if c['class']=='martin-frame-qa'),None)
        for _ in range(40):
            if client():break
            time.sleep(0.1)
        assert client(),'Test app missing'
        ipc('freeWindows');time.sleep(1)
        c=client();assert c['floating'];original_mission=c['workspace']['name']
        capture('window-frame')
        x,y=c['at'];w,h=c['size']
        monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','drag',str(x+60),str(max(0,y-34)+17),str(monitor['width']),str(monitor['height']),str(x+120),str(max(0,y-34)+57)])
        time.sleep(1);moved=client();assert moved['at']!=c['at'],('Title drag failed',c,moved)
        x,y=moved['at'];w,h=moved['size']
        run(['/tmp/martin-qa-pointer','drag',str(x+w-12),str(y+h-12),str(monitor['width']),str(monitor['height']),str(x+w+48),str(y+h+28)])
        time.sleep(1);resized=client();assert resized['size']!=moved['size'],('Resize grip failed',moved,resized)
        x,y=resized['at'];w,h=resized['size']
        pointer('click',x+w-56,max(0,y-34)+17)
        time.sleep(1);assert client()['size'][0]>resized['size'][0],'Maximize failed'
        c=client();x,y=c['at'];w,h=c['size']
        pointer('click',x+w-56,max(0,y-34)+17)
        time.sleep(1);assert client()['size']==resized['size'],'Restore size failed'
        c=client();x,y=c['at'];w,h=c['size']
        pointer('click',x+w-92,max(0,y-34)+17)
        time.sleep(1);assert client()['workspace']['name']=='special:martin-hidden','Minimize failed'
        ipc('windows');capture('window-minimized')
        form=json.loads(ipc('windowForm'))
        row=next(row for row in form['rows'] if row['address']=='address:'+c['address'])
        pointer('click',row['point']['x'],row['point']['y'])
        time.sleep(1);assert client()['workspace']['name']==original_mission,'Mouse restore failed'
        assert not json.loads(ipc('windowForm'))['open'],'Preview should return in one click'
        c=client();x,y=c['at'];w,h=c['size']
        pointer('click',x+w-20,max(0,y-34)+17)
        time.sleep(1);assert client() is None,'Frame close failed'
        print('PASS actual frame clicks/drags: move, resize, maximize, restore size, minimize, close',flush=True)
    finally:
        if proc.poll() is None:proc.terminate()
        proc.wait(timeout=5)
    raise SystemExit(0)
if args.lock_only:
    print(run(['quickshell', 'list', '--all']), flush=True)
    print(run(['quickshell', '-p', str(ROOT/'os/shell'), 'ipc', 'show']), flush=True)
    print('Before:', repr(ipc('status')), flush=True)
    ipc('lock')
    time.sleep(1)
    print('After:', repr(ipc('status')), 'locked:', repr(ipc('locked')), flush=True)
    raise SystemExit(0)
window_check()
for name in args.realms:
    realm(name)
    assert not run(['hyprctl','configerrors']).strip(), name
    capture(name+'-desktop')
    for surface in ['intent','now','missions','picker','explore','windows','guide','controls']:
        ipc(surface)
        capture(name+'-'+surface)
        run(['wtype','-k','Escape'])
    print('PASS',name,'desktop, intent, Now, missions, picker, Explore, windows, guide', flush=True)
log = (runtime.parent/'gate-preview.log').open('w')
proc = subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell/gate-preview.qml')],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
    time.sleep(1.5)
    for name in args.realms:
        realm(name)
        run(['quickshell','-p',str(ROOT/'os/shell/gate-preview.qml'),'ipc','call','preview','lock'])
        capture(name+'-lock')
        run(['quickshell','-p',str(ROOT/'os/shell/gate-preview.qml'),'ipc','call','preview','entry'])
        capture(name+'-entry')
        print('PASS',name,'entry and lock composition',flush=True)
finally:
    proc.terminate()
    proc.wait(timeout=10)
    log.close()
# The protocol test ends with the isolated compositor locked, never the real desktop.
ipc('lock')
time.sleep(0.8)
status=json.loads(ipc('status'))
assert status['locked'] and status['secure'], status
print('PASS isolated session lock acquired; credentials and unlock success require user validation',flush=True)
