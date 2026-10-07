"""Exercise sourced suggestions through actual realm input and disposable WS state."""
import asyncio
import json
from pathlib import Path
import time
import websockets
from os_intent_continuity_check import home,ipc,key,realm,run,form,replace,wait

async def main():
    received=[];sockets=set();jobs=[]
    async def state():
        for socket in tuple(sockets):await socket.send(json.dumps(dict(type='state',state='idle',jobs=jobs,attention=dict(mode='auto'))))
    async def handler(socket):
        sockets.add(socket)
        try:
            await state()
            async for raw in socket:received.append(json.loads(raw))
        finally:sockets.discard(socket)
    missions=home/'.config/martin/missions.json';original=missions.read_bytes()
    goal='Make "premium" work feel calm, with a deliberate next step.'
    data=json.loads(original);data['QA Context']=dict(goal=goal,created=1)
    stage=missions.with_suffix('.tmp');stage.write_text(json.dumps(data));stage.replace(missions)
    monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
    run(['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
    async def open_query(text):
        await ipc('dismiss');await ipc('intent');await asyncio.sleep(.35);return await replace(text)
    try:
        async with websockets.serve(handler,'127.0.0.1',0) as server:
            endpoint=f'ws://127.0.0.1:{server.sockets[0].getsockname()[1]}'
            for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
                await realm(name);run(['hyprctl','dispatch','workspace','name:QA Context']);await ipc('previewReloadMissions')
                jobs=[];received.clear();await ipc('previewAgentEndpoint',endpoint)
                end=time.monotonic()+8
                while not json.loads(await ipc('status'))['brainOnline']:
                    assert time.monotonic()<end;await asyncio.sleep(.05)
                await open_query('');default=await form();assert len(default['items'])==6,default
                assert default['items'][5]['source']=='mission goal',default
                assert not any(c.get('cmd')=='ask' for c in received)
                shots=Path('/home/guda/diagnostics/martin-ux-release/09-context');shots.mkdir(parents=True,exist_ok=True)
                await asyncio.sleep(.7);run(['grim',str(shots/(name+'-'+str(monitor['width'])+'.png'))])
                await replace('Plan the next step');await wait(lambda f:f['items'][0]['source']=='mission goal')
                request=(await form())['items'][0]['request'];assert json.dumps(goal,ensure_ascii=False) in request
                await key('-k','Return');await wait(lambda f:not f['open']);await asyncio.sleep(.2)
                assert [c['text'] for c in received if c.get('cmd')=='ask']==[request],received
                jobs=[dict(id='qa-context-decision',title='A real pending choice',status='running',pending=[dict(id='choice',kind='approval',text='Review this change')])]
                await state();await open_query('Review a decision');await wait(lambda f:f['items'][0]['jobId']=='qa-context-decision')
                await key('-k','Return');await asyncio.sleep(.4)
                work=json.loads(await ipc('workForm'));assert work['open'] and work['selected']=='qa-context-decision',work
                jobs=[dict(id='qa-context-result',title='A saved output',status='done',artifact='qa-artifact',pending=[])]
                await state();await open_query('Review a result');await wait(lambda f:f['items'][0]['jobId']=='qa-context-result')
                await key('-k','Return');await asyncio.sleep(.4)
                work=json.loads(await ipc('workForm'));assert work['open'] and work['selected']=='qa-context-result',work
                await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await asyncio.sleep(.3)
                await open_query('Plan the next step');await key('-k','Return');await wait(lambda f:f['failed'])
                assert (await form())['open'] and (await form())['text']=='Plan the next step'
                print('PASS',name,'sourced goal, no auto-send, exact plan request, exact decision/result selection, offline retention',flush=True)
    finally:
        missions.write_bytes(original);await ipc('previewReloadMissions');run(['hyprctl','dispatch','workspace','1']);await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('dismiss')
asyncio.run(main())
