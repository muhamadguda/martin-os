"""Exercise unsent drafts, realm changes and reconnection with actual keyboard input."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import websockets

ROOT=Path(__file__).resolve().parents[1]
runtime=Path(sys.argv[1]).resolve()
assert runtime.parent.parent==Path('/tmp') and runtime.parent.name.startswith('mqa-')
home=runtime.parent/'home'
env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'),XDG_RUNTIME_DIR=str(runtime),MARTIN_OS_TEST='1')
env.pop('HYPRLAND_INSTANCE_SIGNATURE',None)
def run(args):return subprocess.check_output(args,env=env,text=True,timeout=10).strip()
instance=json.loads(run(['hyprctl','instances','-j']))[0]
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance['instance'],WAYLAND_DISPLAY=instance['wl_socket'])
async def ipc(verb,*args):
    for _ in range(40):
        result=await asyncio.to_thread(run,['quickshell','-p',str(ROOT/'os/shell'),'ipc','call','shell',verb,*args])
        if 'Not ready' not in result and (result or verb not in ['intentForm','status']):return result
        await asyncio.sleep(.1)
    raise AssertionError('Shell IPC did not become ready: '+verb)
async def form():return json.loads(await ipc('intentForm'))
async def key(*args):await asyncio.to_thread(run,['wtype',*args])
async def wait(predicate):
    until=time.monotonic()+8
    while True:
        value=await form()
        if predicate(value):return value
        assert time.monotonic()<until,value
        await asyncio.sleep(.05)
async def realm(name):
    await ipc('dismiss')
    config=home/'.config/martin/os'
    for source,target in [('shell/theme.json','theme.json'),('hypr/theme.conf','hypr-theme.conf')]:
        stage=config/(target+'.tmp');shutil.copy2(ROOT/'identity/themes'/name/source,stage);stage.replace(config/target)
    await asyncio.to_thread(run,['hyprctl','reload']);await asyncio.sleep(.8)
async def replace(text):
    await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace',text)
    return await wait(lambda value:value.get('text')==text)

async def main():
    received=[]
    async def handler(socket):
        await socket.send(json.dumps(dict(type='state',state='idle',jobs=[],attention=dict(mode='auto'))))
        async for raw in socket:
            command=json.loads(raw);received.append(command)
            if command.get('cmd')=='attention':
                await asyncio.sleep(.8)
                await socket.send(json.dumps(dict(type='state',state='idle',jobs=[],attention=dict(mode=command['mode']))))
    monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
    await asyncio.to_thread(run,['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
    previous=None
    try:
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name);await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
            await ipc('intent');await asyncio.sleep(.4)
            if previous:assert (await form())['text']==previous,(name,'draft lost during realm change',await form())
            draft=f'How can we make {name} feel like home?'
            await replace(draft)
            await key('-k','Escape');await asyncio.sleep(.3)
            await ipc('intent');await wait(lambda s:s.get('open'))
            assert (await form())['text']==draft,(name,'draft lost after Escape')
            await key('-k','Return')
            await wait(lambda s:s.get('failed'))
            assert (await form())['text']==draft
            # Reconnect without replaying the unsent thought.
            received.clear()
            async with websockets.serve(handler,'127.0.0.1',0) as server:
                port=server.sockets[0].getsockname()[1]
                await ipc('previewAgentEndpoint',f'ws://127.0.0.1:{port}')
                until=time.monotonic()+8
                while not json.loads(await ipc('status'))['brainOnline']:
                    assert time.monotonic()<until;await asyncio.sleep(.05)
                await wait(lambda s:'Martin is back' in s.get('message',''))
                await asyncio.sleep(.2)
                assert not any(c.get('cmd')=='ask' for c in received),'Unsent draft replayed on reconnect'
                assert (await form())['text']==draft
                await key('-k','Return')
                await wait(lambda s:not s.get('open'))
                until=time.monotonic()+3
                while not any(c.get('cmd')=='ask' for c in received):
                    assert time.monotonic()<until;await asyncio.sleep(.05)
                assert [c['text'] for c in received if c.get('cmd')=='ask']==[draft]
                await ipc('intent');await wait(lambda s:s.get('open'))
                assert (await form())['text']=='',(name,'sent draft retained')
                await replace('Listening mode');await key('-k','Return')
                await wait(lambda s:s.get('busy'))
                newer='A newer thought while the old action finishes'
                await replace(newer);await wait(lambda s:not s.get('busy'))
                await asyncio.sleep(1.2)
                state=await form()
                assert state['open'] and state['text']==newer,(name,'old action dismissed newer input',state)
                previous='Unsent thought carried from '+name
                await replace(previous)
            print('PASS',name,'Escape retention, realm continuity, offline recovery and exact-once explicit retry',flush=True)
    finally:
        await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('dismiss')

if __name__ == "__main__":
    asyncio.run(main())
