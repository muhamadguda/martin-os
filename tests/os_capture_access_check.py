"""Native access views/badges observe a real private PipeWire capture stream."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];runtime=Path(sys.argv[1]).resolve()
assert runtime.name=='run' and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home';env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),QT_QPA_PLATFORM='wayland');env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=15).strip()
instance,=json.loads(run(['hyprctl','instances','-j']));env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
def ipc(action):
    for _ in range(50):
        result=run(['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',action])
        if 'Not ready' not in result:return result
        time.sleep(.1)
    raise RuntimeError('Isolated shell not ready')
def form():return json.loads(ipc('captureAccessForm'))
def wait(predicate):
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        f=form()
        if predicate(f):return f
        time.sleep(.2)
    raise AssertionError(form())
def click(p):
    m,=json.loads(run(['hyprctl','monitors','-j']))
    run(['/tmp/martin-bundle-pointer','click-settled',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);time.sleep(.2)
def badges():
    layers=json.loads(run(['hyprctl','layers','-j']))
    return [layer for monitor in layers.values() for level in monitor['levels'].values() for layer in level if layer['namespace']=='martin-capture-access-badge']
assert not (runtime/'pipewire-0').exists()
log=(runtime.parent/'capture-access-audio.log').open('w');server=subprocess.Popen(['pipewire'],env=env,stdout=log,stderr=subprocess.STDOUT);recorder=None
try:
    deadline=time.monotonic()+10
    while not (runtime/'pipewire-0').exists():
        if server.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Private PipeWire failed')
        time.sleep(.1)
    (home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":true}')
    ipc('captureAccessShow');f=wait(lambda f:f.get('open') and f.get('available'))
    assert not f['streams'];assert 'not covered' in f['message'];assert not badges()
    recorder=subprocess.Popen(['pw-cat','--record','--raw','--target','0','--rate','48000','--channels','1','--format','f32','-'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(1)
    out=runtime.parent/'capture-access-captures';out.mkdir(exist_ok=True)
    for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
        theme=home/'.config/martin/os/theme.json';tmp=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',tmp);tmp.replace(theme);time.sleep(.7)
        ipc('captureAccessShow');f=wait(lambda f:f.get('open') and len(f.get('streams',[]))==1)
        assert f['streams'][0]['kind']=='Microphone/audio'
        run(['grim',str(out/(realm+'-access.png'))]);run(['wtype','-k','Escape']);time.sleep(.2)
        assert not badges(), 'Capture access must not create an overlay'
        time.sleep(.6);control=form()['control'];assert control['realm']==realm
        layers=json.loads(run(['hyprctl','layers','-j']))
        surface,=[l for m in layers.values() for group in m['levels'].values() for l in group if l['namespace']==control['namespace']]
        assert control['width']>0 and control['height']<=36
        assert 0<=control['x'] and 0<=control['y'] and control['x']+control['width']<=surface['w'] and control['y']+control['height']<=surface['h'],(control,surface)
        run(['grim',str(out/(realm+'-taskbar.png'))])
        click({'x':surface['x']+control['x']+control['width']/2,'y':surface['y']+control['y']+control['height']/2});wait(lambda f:f.get('open') and len(f['streams'])==1)
        run(['wtype','-k','Escape']);print('PASS',realm,'real PipeWire capture stream, reserved taskbar control and native inspect click',flush=True)
    recorder.terminate();recorder.wait(timeout=5);ipc('captureAccessShow');f=wait(lambda f:f.get('available') and not f['streams']);run(['wtype','-k','Escape']);assert not badges()
    print('PASS stream exit clears observed access; no floating indicator exists',flush=True)
finally:
    for proc in (recorder,server):
        if proc and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    log.close()
