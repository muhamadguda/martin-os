"""Real profile trial, keep, return and shell-independent NetworkManager rollback."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
runtime=Path(sys.argv[1]).resolve();assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home'
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),QT_QPA_PLATFORM='wayland',MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_ROOT=str(ROOT),MARTIN_WS='ws://127.0.0.1:1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=20).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
env['DBUS_SYSTEM_BUS_ADDRESS']=bus.stdout.readline().strip()
fixture_log=(runtime.parent/'network-fixture.log').open('w')
(runtime.parent/'network-fixture-effects.json').unlink(missing_ok=True)
fixture=subprocess.Popen(['python3',str(ROOT/'tests/network_fixture.py')],env=env,stdout=fixture_log,stderr=subprocess.STDOUT)
shell=None
try:
    deadline=time.monotonic()+10
    while not (runtime.parent/'network-fixture-effects.json').exists():
        if fixture.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Storage fixture failed; inspect network-fixture.log')
        time.sleep(.1)
    subprocess.run(['quickshell','kill','-p',str(ROOT/'os/shell')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
    shell_log=(runtime.parent/'network-profiles-shell.log').open('w')
    shell=subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=shell_log,stderr=subprocess.STDOUT)
    time.sleep(3)
    def ipc(action):return run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action])
    def form():return json.loads(ipc('networkProfilesForm'))
    def wait(predicate):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            f=form()
            if predicate(f):return f
            time.sleep(.15)
        raise AssertionError(form())
    def click(p):
        monitor,=json.loads(run(['hyprctl','monitors','-j']))
        run(['/tmp/martin-bundle-pointer','click-settled',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])]);time.sleep(.2)
    out=runtime.parent/'network-profiles-captures';out.mkdir(exist_ok=True)
    (home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":true}')
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        theme=home/'.config/martin/os/theme.json';tmp=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',tmp);tmp.replace(theme);time.sleep(.7)
        ipc('networkProfilesShow');f=wait(lambda f:f.get('open') and not f['busy'] and len(f['rows'])==2);time.sleep(.6);f=form()
        old=next(r['path'] for r in f['rows'] if r['active']);target=next(r['id'] for r in f['rows'] if not r['active'])
        def review():
            f=form();click(next(p for p in f['profiles'] if p['id']==target));return wait(lambda f:not f['busy'] and bool(f['token']))
        before=json.loads((runtime.parent/'network-fixture-effects.json').read_text())['calls']
        f=review();assert json.loads((runtime.parent/'network-fixture-effects.json').read_text())['calls']==before
        run(['grim',str(out/(realm+'-review.png'))]);click(f['apply']);f=wait(lambda f:not f['busy'] and bool(f['trial']))
        assert not f['token'];run(['grim',str(out/(realm+'-trial.png'))]);click(f['rollback']);wait(lambda f:not f['busy'] and not f['trial'])
        assert json.loads((runtime.parent/'network-fixture-effects.json').read_text())['current']==old
        f=review();click(f['apply']);f=wait(lambda f:not f['busy'] and bool(f['trial']));click(f['keep']);wait(lambda f:not f['busy'] and not f['trial'])
        state=json.loads((runtime.parent/'network-fixture-effects.json').read_text());assert not state['checkpoints'] and state['current']!=old
        run(['wtype','-k','Escape']);print('PASS',realm,'native preview, trial, Keep and Return with private NetworkManager D-Bus',flush=True)
    # Start a trial, terminate the entire UI, then let the service restore it.
    ipc('networkProfilesShow');f=wait(lambda f:f.get('open') and not f['busy'] and len(f['rows'])==2)
    old=next(r['path'] for r in f['rows'] if r['active']);time.sleep(.6);f=form()
    click(next(p for p in f['profiles'] if not p['active']));f=wait(lambda f:not f['busy'] and bool(f['token']))
    click(f['apply']);f=wait(lambda f:not f['busy'] and bool(f['trial']))
    shell.terminate();shell.wait(timeout=5)
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        state=json.loads((runtime.parent/'network-fixture-effects.json').read_text())
        if not state['checkpoints']:break
        time.sleep(.5)
    assert not state['checkpoints'] and state['current']==old and state['calls'][-1]=='timeout-rollback'
    print('PASS service-owned 30-second rollback after shell termination',flush=True)

finally:
    for proc in (shell,fixture,bus):
        if proc and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    fixture_log.close()
