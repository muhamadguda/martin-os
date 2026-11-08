"""Native companion controls with real local token store and a private service fixture."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from martin import remote
ROOT=Path(__file__).resolve().parents[1];runtime=Path(sys.argv[1]).resolve();assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home';env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),QT_QPA_PLATFORM='wayland',MARTIN_OS_TEST='1',MARTIN_OS_SESSION='0',MARTIN_ROOT=str(ROOT),MARTIN_WS='ws://127.0.0.1:1',MARTIN_PYTHON=sys.executable,MARTIN_REMOTE_URL='https://192.0.2.1:47801',MARTIN_REMOTE_HOME=str(home/'.config/martin'));env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
fixture=runtime.parent/'phone-fixture';fixture.mkdir(exist_ok=True)
state=fixture/'state';state.write_text('inactive')
helper=fixture/'systemctl';helper.write_text('#!/usr/bin/python3\nimport sys\nfrom pathlib import Path\np=Path('+repr(str(state))+')\nif "show" in sys.argv:print(p.read_text())\nelif "start" in sys.argv:p.write_text("active")\nelif "stop" in sys.argv:p.write_text("inactive")\nelse:raise SystemExit(1)\n');helper.chmod(0o700)
env['PATH']=str(fixture)+':'+env['PATH']
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=20).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
subprocess.run(['quickshell','kill','-p',str(ROOT/'os/shell')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
log=(runtime.parent/'phone-companion-shell.log').open('w');shell=subprocess.Popen(['quickshell','-p',str(ROOT/'os/shell')],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
    time.sleep(3)
    def ipc(action):return run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action])
    def form():return json.loads(ipc('phoneCompanionForm'))
    def wait(predicate):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            f=form()
            if predicate(f):return f
            time.sleep(.2)
        raise AssertionError(form())
    def click(p):
        m,=json.loads(run(['hyprctl','monitors','-j']));run(['/tmp/martin-bundle-pointer','click-settled',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);time.sleep(.2)
    store=remote.Store(home/'.config/martin')
    with store.transaction() as data:data['devices']={};data['pairs']={}
    out=runtime.parent/'phone-companion-captures';out.mkdir(exist_ok=True)
    (home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":true}')
    for realm in os.environ.get('MARTIN_QA_REALMS','halo,monolith,solace,vanguard,atlas,tide,observatory').split(','):
        # Real pairing tokens remain local; never put token hashes in UI geometry.
        token=store.redeem(store.pair_code(),'QA phone')
        theme=home/'.config/martin/os/theme.json';tmp=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',tmp);tmp.replace(theme);time.sleep(.7)
        ipc('phoneCompanionShow');f=wait(lambda f:f.get('open') and not f['busy'] and f.get('state')=='inactive');time.sleep(.6);f=form()
        m,=json.loads(run(['hyprctl','monitors','-j']));assert 0<f['back']['x']<m['width'] and 0<f['back']['y']<m['height'],f
        click(f['service']);f=wait(lambda f:not f['busy'] and bool(f['token']));assert state.read_text()=='inactive';click(f['apply']);f=wait(lambda f:not f['busy'] and f['state']=='active')
        click(f['pair']);f=wait(lambda f:not f['busy'] and f['linkValid']);run(['grim',str(out/(realm+'-pairing.png'))])
        assert 'url' not in f and 'hash' not in json.dumps(f)
        click(f['cancel']);wait(lambda f:not f['busy'] and not f['linkValid'])
        with store.transaction() as data:assert not data['pairs']
        click(form()['revoke'][0]);f=wait(lambda f:not f['busy'] and bool(f['token']));assert store.valid(token)
        click(f['apply']);wait(lambda f:not f['busy'] and not f['devices']);assert not store.valid(token)
        click(form()['service']);f=wait(lambda f:not f['busy'] and bool(f['token']));assert state.read_text()=='active';click(f['apply']);wait(lambda f:not f['busy'] and f['state']=='inactive')
        run(['wtype','-k','Escape']);print('PASS',realm,'native reviewed start/stop/revoke, real pairing/cancellation and token invalidation',flush=True)
finally:
    shell.terminate()
    try:shell.wait(timeout=5)
    except subprocess.TimeoutExpired:shell.kill();shell.wait()
    log.close()
