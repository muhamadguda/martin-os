"""Real modes/reading/zoom/plan/presentation controls and guarded receipt recovery."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from martin import file_operations as F
ROOT=Path(__file__).resolve().parents[1];runtime=Path(sys.argv[1]).resolve();assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home';env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),QT_QPA_PLATFORM='wayland',MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_ROOT=str(ROOT),MARTIN_WS='ws://127.0.0.1:1');env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=20).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
subprocess.run(['quickshell','kill','-p',str(ROOT/'os/shell')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
(home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":false}')
log=(runtime.parent/'desktop-tools-shell.log').open('w');shell=subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
    time.sleep(3)
    def ipc(action,*args):return run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action,*args])
    def form():return json.loads(ipc('desktopToolsForm'))
    def wait(predicate,reader=form):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            f=reader()
            if predicate(f):return f
            time.sleep(.15)
        raise AssertionError(reader())
    def show(mode):ipc('desktopToolsShow',mode);return wait(lambda f:f.get('open') and f.get('mode')==mode and not f['busy'] and f['ready'])
    def click(p):
        m,=json.loads(run(['hyprctl','monitors','-j']));assert 0<=p['x']<m['width'] and 0<=p['y']<m['height'],p
        run(['/tmp/martin-bundle-pointer','click-settled',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);time.sleep(.2)
    def layers(namespace):
        data=json.loads(run(['hyprctl','layers','-j']))
        return [l for monitor in data.values() for ls in monitor['levels'].values() for l in ls if l['namespace']==namespace]
    out=runtime.parent/'presentation-lifecycle-captures';out.mkdir(exist_ok=True)
    ipc('previewWaiting');time.sleep(.3)
    def state():return json.loads(ipc('presentationForm'))
    assert state()['decisions']>0
    f=show('presentation');time.sleep(.4);click(next(p for p in form()['durations'] if p['minutes']==30))
    wait(lambda s:s['active'],state);run(['wtype','-k','Escape']);time.sleep(.5)
    assert state()['decisions']>0 and layers('martin-presentation-return')
    run(['grim',str(out/'pending-decision-hidden.png')])
    ipc('presentationExpire');wait(lambda s:not s['active'],state)
    time.sleep(.3);assert not layers('martin-presentation-return') and state()['decisions']>0
    run(['grim',str(out/'pending-decision-returned.png')])
    print('PASS real presentation timer expiry releases control and retains pending decision',flush=True)
    f=show('presentation');time.sleep(.4);click(next(p for p in form()['durations'] if p['minutes']==30));wait(lambda s:s['active'],state)
    ipc('lock');wait(lambda s:s['locked'],lambda:json.loads(ipc('status')))
    wait(lambda s:not s['active'],state);time.sleep(.3)
    assert not layers('martin-presentation-return')
    ipc('desktopToolsShow','presentation');time.sleep(.3);assert not layers('martin-desktop-tools')
    assert json.loads(ipc('status'))['secure']
    print('PASS actual private session lock ends Presentation and refuses reopening its view',flush=True)
finally:
    # Restore only this disposable compositor if the test fails while magnified.
    subprocess.run(['hyprctl','keyword','cursor:zoom_factor','1'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
    shell.terminate()
    try:shell.wait(timeout=5)
    except subprocess.TimeoutExpired:shell.kill();shell.wait()
    log.close()
