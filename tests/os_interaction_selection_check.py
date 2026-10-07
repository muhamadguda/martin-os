"""Stationary pointer cannot override keyboard selection or newly rebuilt search results."""
import asyncio,json,time
from os_intent_continuity_check import home,ipc,key,realm,run,form,replace,wait

async def main():
    extension=home/'.config/omarchy/extensions/omarchy-menu.jsonc'
    extension.parent.mkdir(parents=True,exist_ok=True)
    original=extension.read_bytes() if extension.exists() else None
    extension.write_text(json.dumps({f'qa.interaction.{i}':dict(label=f'QA Interaction {i}',action='true') for i in range(5)}))
    monitor=json.loads(run(['hyprctl','monitors','-j']))[0]
    async def move(x,y):
        await asyncio.to_thread(run,['/tmp/martin-qa-pointer','move',str(round(x)),str(round(y)),str(monitor['width']),str(monitor['height'])])
        await asyncio.sleep(.15)
    try:
        await ipc('previewReloadCommands');await asyncio.sleep(1)
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await move(1,1);await realm(name);await ipc('intent');await asyncio.sleep(.4)
            await replace('QA Interaction');state=await wait(lambda s:len(s.get('selection',{}).get('rows',[]))>=4)
            await asyncio.sleep(.3);state=await form()
            assert state['selection']['selected']==0,(name,state)
            point=next(row for row in state['selection']['rows'] if row['index']==2)
            layers=json.loads(run(['hyprctl','layers','-j']))
            namespace=state['categoryGeometry']['namespace']
            surface=next(layer for screen in layers.values() for level in screen['levels'].values() for layer in level if layer['namespace']==namespace)
            x=surface['x']+point['x'];y=surface['y']+point['y']
            await move(x-5,y);await move(x,y)
            await wait(lambda s:s['selection']['selected']==2)
            await key('-k','Tab');state=await wait(lambda s:s['selection']['selected']!=2)
            assert state['selection']['selected']==3,(name,'Tab did not advance',state)
            await key('-M','shift','-k','Tab','-m','shift');await wait(lambda s:s['selection']['selected']==2)
            await key('-k','End');state=await wait(lambda s:s['selection']['selected']==len(s['items'])-1)
            await key('-k','Home');await wait(lambda s:s['selection']['selected']==0)
            await key('-k','Tab');state=await wait(lambda s:s['selection']['selected']==1)
            selected=state['selection']['selected'];await asyncio.sleep(.4)
            assert (await form())['selection']['selected']==selected,(name,'stationary hover overrode keyboard')
            await replace('QA Interaction');await asyncio.sleep(.4)
            assert (await form())['selection']['selected']==0,(name,'rebuilt results stole selection',await form())
            await key('-M','alt','-k','5','-m','alt');await wait(lambda s:s['category']=='ask')
            await key('-M','alt','-k','1','-m','alt');await wait(lambda s:s['category']=='all')
            await asyncio.sleep(.4);assert (await form())['selection']['selected']==0,(name,'category rebuild stole selection')
            # Real movement restores pointer selection after keyboard mode.
            await move(x+5,y);await move(x,y);await wait(lambda s:s['selection']['selected']==2)
            print('PASS',name,'stationary pointer, keyboard choice, query/category rebuild and deliberate pointer movement',flush=True)
            await ipc('dismiss')
    finally:
        if original is None:extension.unlink(missing_ok=True)
        else:extension.write_bytes(original)
        await ipc('previewReloadCommands');await ipc('dismiss')
asyncio.run(main())
