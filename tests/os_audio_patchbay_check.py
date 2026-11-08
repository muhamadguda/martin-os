"""Native reviewed PipeWire connections on private dummy audio devices."""
import atexit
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
def form():return json.loads(ipc('audioPatchbayForm'))
def wait(predicate):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
        f=form()
        if predicate(f):return f
        time.sleep(.1)
    raise AssertionError(form())
def click(p):
    monitor,=json.loads(run(['hyprctl','monitors','-j']))
    run(['/tmp/martin-bundle-pointer','click-settled',str(round(p['x'])),str(round(p['y'])),str(monitor['width']),str(monitor['height'])]);time.sleep(.2)
def type_at(p,text):click(p);run(['wtype','-M','ctrl','-k','a','-m','ctrl',text])


# Own a private audio server so this check is reproducible and never touches
# the user's devices. Refuse an existing server rather than altering its graph.
if (runtime/'pipewire-0').exists():
    raise RuntimeError('Use a fresh disposable runtime without an existing PipeWire server.')
config=home/'.config/pipewire/pipewire.conf.d';config.mkdir(parents=True,exist_ok=True)
(config/'qa.conf').write_text("""
context.objects = [
 { factory = adapter args = { factory.name = support.null-audio-sink node.name = qa-output node.description = "QA Output" media.class = Audio/Sink audio.position = [ MONO ] adapter.auto-port-config = { mode = dsp monitor = true position = preserve } } }
 { factory = adapter args = { factory.name = support.null-audio-sink node.name = qa-sink node.description = "QA Sink" media.class = Audio/Sink audio.position = [ MONO ] adapter.auto-port-config = { mode = dsp monitor = false position = preserve } } }
]
""")
audio_log=(runtime.parent/'audio-patchbay-server.log').open('w')
audio=subprocess.Popen(['pipewire'],env=env,stdout=audio_log,stderr=subprocess.STDOUT)
def stop_audio():
    if audio.poll() is None:
        audio.terminate()
        try:audio.wait(timeout=5)
        except subprocess.TimeoutExpired:audio.kill();audio.wait()
    audio_log.close()
atexit.register(stop_audio)
deadline=time.monotonic()+10
while not (runtime/'pipewire-0').exists():
    if audio.poll() is not None or time.monotonic()>deadline:
        raise RuntimeError('Private PipeWire failed; inspect audio-patchbay-server.log.')
    time.sleep(.1)
out=runtime.parent/'audio-patchbay-captures';out.mkdir(exist_ok=True)
(home/'.config/martin/os/ui-preferences.json').write_text('{"textScale":1.25,"reducedMotion":true}')
time.sleep(1)
for realm in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
    theme=home/'.config/martin/os/theme.json';temporary=theme.with_suffix('.tmp');shutil.copy2(ROOT/'identity/themes'/realm/'shell/theme.json',temporary);temporary.replace(theme);time.sleep(.6)
    ipc('audioPatchbay');f=wait(lambda f:f.get('open') and not f['busy'] and len(f.get('outputs',[]))>0)
    # Allow the message/header layout to settle before reading pointer geometry.
    time.sleep(.6);f=form()
    output=next(p for p in f['outputs'] if p['device']=='QA Output');inp=next(p for p in f['inputs'] if p['device']=='QA Sink')
    click(output);f=wait(lambda f:f.get('outputSerial')==output['serial']);click(next(p for p in f['inputs'] if p['device']=='QA Sink'));wait(lambda f:f.get('inputSerial')==inp['serial']);click(form()['preview']);f=wait(lambda f:not f['busy'] and bool(f['token']))
    assert not any(l['output']==output['id'] and l['input']==inp['id'] for l in f['links'])
    run(['grim',str(out/(realm+'.png'))]);click(f['apply']);f=wait(lambda f:not f['busy'] and any(l['output']==output['id'] and l['input']==inp['id'] for l in f['links']))
    assert not f['token'];link=next(l for l in f['links'] if l['output']==output['id'] and l['input']==inp['id'])
    click(next(p for p in f['disconnect'] if p['serial']==link['serial']));f=wait(lambda f:not f['busy'] and bool(f['token']))
    assert any(l['serial']==link['serial'] for l in f['links']);click(f['apply']);f=wait(lambda f:not f['busy'] and not any(l['serial']==link['serial'] for l in f['links']))
    run(['wtype','-k','Escape']);print('PASS',realm,'native port selection, no-effect preview, actual PipeWire connect and reviewed disconnect',flush=True)
