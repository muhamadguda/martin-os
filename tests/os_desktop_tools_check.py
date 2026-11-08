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
    out=runtime.parent/'desktop-tools-captures';out.mkdir(exist_ok=True)
    fixture=runtime.parent/'recovery-fixtures';fixture.mkdir(exist_ok=True)
    for realm in os.environ.get('MARTIN_QA_REALMS','halo,monolith,solace,vanguard,atlas,tide,observatory').split(','):
        theme=home/'.config/martin/os/theme.json';tmp=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',tmp);tmp.replace(theme);time.sleep(.7)
        f=show('behavior');time.sleep(.6);f=form();quiet=f['quiet'];motion=f['motion']
        click(f['focus']);f=wait(lambda f:f['desktopMode']['mode']=='focus' and f['quiet']);assert f['motion']==motion
        saved=json.loads((home/'.config/martin/os/desktop-mode.json').read_text());assert saved['before']==dict(quiet=quiet,motion=motion)
        click(f['calm']);f=wait(lambda f:f['desktopMode']['mode']=='calm' and f['motion']);run(['grim',str(out/(realm+'-behavior.png'))])
        click(f['everyday']);f=wait(lambda f:f['desktopMode']['mode']=='everyday');assert f['quiet']==quiet and f['motion']==motion
        f=show('battery');wait(lambda f:'batteries' in f['data']);time.sleep(.4);f=form();minutes=f['minutes']
        click(f['minuteMore']);click(form()['calculate']);f=wait(lambda f:not f['busy'] and f['data'].get('minutes')==minutes+15);assert f['data']['reserve']==20;run(['grim',str(out/(realm+'-battery.png'))])
        f=show('precision');wait(lambda f:'zoom' in f['data']);time.sleep(.4);f=form();before=f['data']['zoom']
        click(next(p for p in f['scales'] if p['value']==1));wait(lambda f:f['textScale']==1)
        click(next(p for p in form()['scales'] if p['value']==1.25));wait(lambda f:f['textScale']==1.25)
        click(form()['motionButton']);wait(lambda f:f['motion']!=motion);click(form()['motionButton']);wait(lambda f:f['motion']==motion)
        click(next(p for p in form()['zooms'] if p['value']==2));wait(lambda f:not f['busy'] and f['data'].get('zoom')==2)
        assert json.loads(run(['hyprctl','getoption','cursor:zoom_factor','-j']))['float']==2
        run(['wtype','-k','Escape']);wait(lambda f:not f['busy'] and f['data'].get('zoom')==before and not f['data']['canRestore']);time.sleep(1);run(['grim',str(out/(realm+'-precision.png'))])
        f=show('presentation');time.sleep(.4);f=form();click(next(p for p in f['durations'] if p['minutes']==30));wait(lambda f:f['presentation']);run(['wtype','-k','Escape']);time.sleep(.3)
        seat,=layers('martin-presentation-return');run(['grim',str(out/(realm+'-presentation.png'))]);click({'x':seat['x']+seat['w']/2,'y':seat['y']+seat['h']/2});assert not layers('martin-presentation-return')
        # Create a genuine copy receipt and route its exact inverse through the timeline.
        source=fixture/(realm+'.txt');source.write_text('preserve '+realm);dest=fixture/(realm+'-out');dest.mkdir(exist_ok=True)
        review=F.handle(dict(action='preview',operation='copy',paths=[str(source)],destination=str(dest)),home/'.config/martin/os/file-operations')
        receipt=F.handle(dict(action='apply',token=review['token']),home/'.config/martin/os/file-operations')['receipt']
        f=show('recovery');wait(lambda f:any(e['ref']==receipt['id'] for e in f['events']));time.sleep(.4);f=form();run(['grim',str(out/(realm+'-recovery.png'))])
        click(next(e for e in f['events'] if e['ref']==receipt['id']))
        def files():return json.loads(ipc('fileOperationsForm'))
        f=wait(lambda f:f.get('open') and not f['busy'] and bool(f['token']),files);assert (dest/source.name).exists();assert f['rows'][0]['operation']=='remove-copy'
        click(f['apply']);wait(lambda f:not f['busy'] and all(r.get('phase')=='done' for r in f['rows']),files)
        assert source.read_text()=='preserve '+realm and not (dest/source.name).exists()
        run(['wtype','-k','Escape']);print('PASS',realm,'exact mode return, battery plan, text/motion, compositor zoom return, presentation End and real reviewed file undo',flush=True)
finally:
    # Restore only this disposable compositor if the test fails while magnified.
    subprocess.run(['hyprctl','keyword','cursor:zoom_factor','1'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
    shell.terminate()
    try:shell.wait(timeout=5)
    except subprocess.TimeoutExpired:shell.kill();shell.wait()
    log.close()
