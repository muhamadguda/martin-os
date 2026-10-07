"""Real pointer/keyboard voice revision over a disposable daemon connection."""
import asyncio
import json
from pathlib import Path
import time
import sys
import websockets
from os_intent_continuity_check import ipc,key,realm,run

async def form():return json.loads(await ipc('voiceReviewForm'))
async def wait(predicate):
    deadline=time.monotonic()+8
    while True:
        value=await form()
        if predicate(value):return value
        assert time.monotonic()<deadline,value
        await asyncio.sleep(.05)
async def click(point):
    monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
    await asyncio.to_thread(run,['/tmp/martin-qa-pointer','click',str(point['x']),str(point['y']),str(monitor['width']),str(monitor['height'])])

async def main():
    output=Path.home()/'diagnostics/martin-ux-release/06-voice';output.mkdir(parents=True,exist_ok=True)
    received=[]
    state=dict(type='state',state='idle',heard='',partial='',reply='',jobs=[])
    async def handler(socket):
        await socket.send(json.dumps(state))
        async for raw in socket:
            cmd=json.loads(raw);received.append(cmd)
            if cmd.get('cmd')=='listen':
                if state['state']=='listening':state.update(state='thinking',heard=state['partial'],partial='',activity='Understanding your request')
                else:state.update(state='listening',partial='Put the red file in the blue folder',heard='')
            elif cmd.get('cmd')=='cancel':state.update(state='idle',partial='',activity='')
            elif cmd.get('cmd')=='ask':state.update(state='speaking',heard=cmd['text'],reply='The corrected request arrived.',spoken=-1)
            await socket.send(json.dumps(state))
    try:
        for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
            await realm(name);received.clear();state.update(state='idle',heard='',partial='',reply='',activity='')
            monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
            await asyncio.to_thread(run,['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
            async with websockets.serve(handler,'127.0.0.1',0) as server:
                port=server.sockets[0].getsockname()[1]
                await ipc('previewAgentEndpoint',f'ws://127.0.0.1:{port}')
                until=time.monotonic()+8
                while not json.loads(await ipc('status'))['brainOnline']:
                    assert time.monotonic()<until;await asyncio.sleep(.05)
                # The actual search route is exercised, not just the test opening verb.
                await ipc('intent');await asyncio.sleep(.4)
                await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace','Voice & transcript')
                await asyncio.sleep(.2);await key('-k','Return')
                value=await wait(lambda s:s.get('open') and s.get('ready') and s.get('status')=='Ready to listen')
                await click(value['listen'])
                try:
                    value=await wait(lambda s:s.get('status','').startswith('Listening') and bool(s.get('transcript')))
                except AssertionError as error:
                    raise AssertionError((name,received,await form())) from error
                assert value['transcript']=='Put the red file in the blue folder'
                await click(value['listen'])
                value=await wait(lambda s:s.get('status')=='Working on your request')
                await click(value['edit'])
                value=await wait(lambda s:s.get('editing'))
                assert value['draft']=='Put the red file in the blue folder'
                await click(value['input'])
                corrected=f'Put the blue file in the red folder for {name}'
                if name=='observatory':corrected+='\n'+'\n'.join(f'Keep detail {n} in this revised request.' for n in range(20))
                await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace',corrected)
                value=await wait(lambda s:s.get('draft')==corrected and s.get('cursorVisible'))
                await asyncio.to_thread(run,['grim',str(output/(name+'-edited.png'))])
                # Escape retains the edit.
                await key('-k','Escape');await asyncio.sleep(.3);await ipc('voiceReview')
                value=await wait(lambda s:s.get('open') and s.get('ready') and s.get('editing'))
                assert value['draft']==corrected
                await click(value['send'])
                await wait(lambda s:s.get('status','').startswith('Speaking'))
                asks=[c for c in received if c.get('cmd')=='ask']
                assert [c['text'] for c in asks]==[corrected],received
                commands=[c['cmd'] for c in received]
                assert commands.index('cancel')<commands.index('ask'),commands
                value=await form();await click(value['stop'])
                await wait(lambda s:s.get('status')=='Ready to listen')
                # An offline edit remains available but sending is disabled.
                value=await form();await click(value['edit']);await wait(lambda s:s.get('editing'))
                await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
                value=await wait(lambda s:s.get('status','').startswith('Voice is unavailable'))
                count=len([c for c in received if c.get('cmd')=='ask'])
                await click(value['send']);await asyncio.sleep(.25)
                assert (await form())['draft']==corrected
                assert len([c for c in received if c.get('cmd')=='ask'])==count
                await ipc('dismiss')
                # Finish the disposable edit through the same actual send flow.
                await ipc('previewAgentEndpoint',f'ws://127.0.0.1:{port}')
                await ipc('voiceReview')
                await wait(lambda s:s.get('status')=='Ready to listen')
                value=await wait(lambda s:s.get('open') and s.get('ready'))
                await click(value['send']);await wait(lambda s:not s.get('editing'))
            await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1')
            until=time.monotonic()+8
            while json.loads(await ipc('status'))['brainOnline']:
                assert time.monotonic()<until;await asyncio.sleep(.05)
            point=json.loads(await ipc('voiceForm'))['orb']
            if name in ['atlas','tide','observatory']:
                layers=json.loads(await asyncio.to_thread(run,['hyprctl','layers','-j']))
                seat=next(layer for screen in layers.values() for level in screen['levels'].values() for layer in level if layer['namespace']=='martin-realm-seat')
                point=dict(x=seat['x']+point['localX'],y=seat['y']+point['localY'])
            await asyncio.to_thread(run,['/tmp/martin-qa-pointer','right',str(point['x']),str(point['y']),str(monitor['width']),str(monitor['height'])])
            await wait(lambda s:s.get('open') and s.get('status','').startswith('Voice is unavailable'))
            print('PASS',name,'voice states, stop/edit/resend, retained revision, offline send disabled',flush=True)
    finally:
        await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('dismiss')

asyncio.run(main())
