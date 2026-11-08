"""Real realm buttons and UDisks D-Bus protocol against an isolated service fixture."""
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
fixture_log=(runtime.parent/'device-fixture.log').open('w')
(runtime.parent/'device-fixture-effects.json').unlink(missing_ok=True)
fixture=subprocess.Popen(['python3',str(ROOT/'tests/udisks_fixture.py')],env=env,stdout=fixture_log,stderr=subprocess.STDOUT)
shell=None
try:
    deadline=time.monotonic()+10
    while not (runtime.parent/'device-fixture-effects.json').exists():
        if fixture.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Storage fixture failed; inspect device-fixture.log')
        time.sleep(.1)
    subprocess.run(['quickshell','kill','-p',str(ROOT/'os/shell')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
    shell_log=(runtime.parent/'device-dock-shell.log').open('w')
    shell=subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=shell_log,stderr=subprocess.STDOUT)
    time.sleep(3)
    def ipc(action):return run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action])
    def form():return json.loads(ipc('deviceDockForm'))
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
    out=runtime.parent/'device-dock-captures';out.mkdir(exist_ok=True)
    (home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":true}')
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        theme=home/'.config/martin/os/theme.json';tmp=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',tmp);tmp.replace(theme);time.sleep(.7)
        ipc('deviceDockShow');f=wait(lambda f:f.get('open') and not f['busy'] and len(f['rows'])==1);time.sleep(.6);f=form()
        assert not f['rows'][0]['mounts']
        before=json.loads((runtime.parent/'device-fixture-effects.json').read_text())['calls']
        click(f['volumes'][0]['change']);f=wait(lambda f:not f['busy'] and bool(f['token']))
        assert json.loads((runtime.parent/'device-fixture-effects.json').read_text())['calls']==before
        run(['grim',str(out/(realm+'-mount-review.png'))]);click(f['apply']);f=wait(lambda f:not f['busy'] and bool(f['rows'][0]['mounts']))
        assert not f['token'];assert json.loads((runtime.parent/'device-fixture-effects.json').read_text())['calls'][-1]=='mount'
        click(f['volumes'][0]['change']);f=wait(lambda f:not f['busy'] and bool(f['token']))
        assert f['rows'][0]['mounts'];run(['grim',str(out/(realm+'-unmount-review.png'))]);click(f['apply']);f=wait(lambda f:not f['busy'] and not f['rows'][0]['mounts'])
        assert json.loads((runtime.parent/'device-fixture-effects.json').read_text())['calls'][-1]=='unmount'
        assert (runtime.parent/'device-fixture-volume/مرحبا #1.txt').read_text()=='unchanged storage fixture'
        run(['wtype','-k','Escape']);print('PASS',realm,'native review/apply and private D-Bus mount/unmount, unchanged fixture file',flush=True)
finally:
    for proc in (shell,fixture,bus):
        if proc and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    fixture_log.close()
