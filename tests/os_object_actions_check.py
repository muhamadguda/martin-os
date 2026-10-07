"""Native external Wayland file drop, clipboard and exact-once reviewed agent requests."""
import asyncio,json,subprocess,time,sys
from pathlib import Path
import websockets
from os_intent_continuity_check import home,env,ipc,key,realm,run
async def main():
    file=home/'Documents'/'Dropped special $(literal).txt';file.write_text('A deliberate local file drop, with premium details.')
    received=[]
    async def handler(socket):
        await socket.send(json.dumps(dict(type='state',state='idle',jobs=[])))
        async for raw in socket:received.append(json.loads(raw))
    async def state():return json.loads(await ipc('resourceForm'))
    async def until(predicate):
        end=time.monotonic()+8
        while True:
            s=await state()
            if s.get('open') and s.get('ready') and predicate(s):return s
            assert time.monotonic()<end,s
            await asyncio.sleep(.1)
    m=json.loads(run(['hyprctl','monitors','-j']))[0]
    async def click(p):run(['/tmp/martin-qa-pointer','click',str(round(p['x'])),str(round(p['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.15)
    source=subprocess.Popen(['/tmp/martin-qa-file-drag',str(file)],env=env,stdout=subprocess.DEVNULL,stderr=open(str(home/'drag.log'),'w'))
    try:
        for name in (sys.argv[2:] or ['halo','monolith','solace','vanguard','atlas','tide','observatory']):
            await realm(name);await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('dismiss')
            end=time.monotonic()+8
            while True:
                clients=json.loads(run(['hyprctl','clients','-j']));client=next((c for c in clients if c['title']=='File-Drag-QA'),None)
                if client:break
                assert time.monotonic()<end;await asyncio.sleep(.1)
            address='address:'+client['address'];run(['hyprctl','dispatch','setfloating',address]);run(['hyprctl','dispatch','resizewindowpixel','exact 240 100,'+address]);run(['hyprctl','dispatch','movewindowpixel','exact 450 240,'+address]);run(['hyprctl','dispatch','focuswindow',address]);await asyncio.sleep(.4)
            orb=json.loads(await ipc('voiceForm'))['orb']
            namespace={'halo':'martin-halo','monolith':'martin-spine','solace':'martin-corner','vanguard':'martin-crew'}.get(name,'martin-realm-seat')
            layers=json.loads(run(['hyprctl','layers','-j']))
            layer=next(row for screen in layers.values() for level in screen['levels'].values() for row in level if row['namespace']==namespace)
            orb=dict(x=layer['x']+orb['localX'],y=layer['y']+orb['localY'])
            run(['/tmp/martin-qa-pointer','drag','570','290',str(m['width']),str(m['height']),str(round(orb['x'])),str(round(orb['y']))])
            s=await until(lambda s:not s['busy']);assert s['detail']['ok'] and s['resource']['path']==str(file) and s['resource']['kind']=='attachment',s
            await click(s['copy']);s=await until(lambda s:s['receipt']=='Source path copied.');assert run(['wl-paste','--no-newline'])==str(file)
            await click(s['use']);await key('Summarize this selected file');s=await until(lambda s:s['requestText']=='Summarize this selected file');assert not s['use']['enabled'],s
            await key('-k','Escape');await asyncio.sleep(.2);run(['hyprctl','dispatch','focuswindow',address]);await asyncio.sleep(.2)
            run(['/tmp/martin-qa-pointer','drag','570','290',str(m['width']),str(m['height']),str(round(orb['x'])),str(round(orb['y']))])
            s=await until(lambda s:not s['busy'] and s['requestText']=='Summarize this selected file');await asyncio.sleep(.7);run(['grim','/home/guda/diagnostics/martin-ux-release/17-'+name+'-file-review.png'])
            async with websockets.serve(handler,'127.0.0.1',0) as server:
                received.clear();await ipc('previewAgentEndpoint',f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}");s=await until(lambda s:s['use']['enabled']);await asyncio.sleep(.2);assert not any(c.get('cmd')=='ask' for c in received),'Drop/reconnect sent unreviewed source'
                await click(s['use']);s=await until(lambda s:s['receipt']=='Request sent to Martin.');asks=[c for c in received if c.get('cmd')=='ask'];assert len(asks)==1 and 'Summarize this selected file' in asks[0]['text'] and str(file) in asks[0]['text'],received
            await key('-k','Escape');await asyncio.sleep(.15);assert not (await state())['open']
            print('PASS',name,'actual external file drop, exact clipboard path, offline draft and explicit exact-once request',flush=True)
    finally:
        await ipc('dismiss');await ipc('previewAgentEndpoint','ws://127.0.0.1:1');source.terminate();source.wait(timeout=5)
asyncio.run(main())
