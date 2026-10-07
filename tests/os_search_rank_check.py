"""Verify real desktop/catalog overlap and aliases in every realm's search UI."""
import asyncio
import json
from pathlib import Path
import time
from os_intent_continuity_check import home,ipc,key,realm,run

async def form():return json.loads(await ipc('intentForm'))
async def query(text):
    await ipc('dismiss');await ipc('intent');await asyncio.sleep(.25)
    await key('-M','ctrl','-k','a','-m','ctrl','-k','BackSpace',text)
    until=time.monotonic()+6
    while True:
        value=await form()
        if value.get('text')==text and value.get('items'):return value['items']
        assert time.monotonic()<until,value
        await asyncio.sleep(.05)
async def category(number):
    expected=['all','apps','missions','commands','ask'][number-1]
    await key('-M','alt','-k',str(number),'-m','alt')
    until=time.monotonic()+5
    while True:
        state=await form()
        if state.get('category')==expected:return state
        assert time.monotonic()<until,state
        await asyncio.sleep(.05)
async def click_category(identifier):
    await asyncio.sleep(.25)
    state=await form();geometry=state['categoryGeometry']
    point=next(point for point in geometry['buttons'] if point['id']==identifier)
    layers=json.loads(await asyncio.to_thread(run,['hyprctl','layers','-j']))
    surface=next(layer for screen in layers.values() for level in screen['levels'].values() for layer in level if layer['namespace']==geometry['namespace'])
    monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
    await asyncio.to_thread(run,['/tmp/martin-qa-pointer','click',str(surface['x']+point['x']),str(surface['y']+point['y']),str(monitor['width']),str(monitor['height'])])
    await asyncio.sleep(.2);state=await form()
    assert state['open'] and state['category']==identifier,('category click dismissed or failed',state)
    return state
async def main():
    extension=home/'.config/omarchy/extensions/omarchy-menu.jsonc';extension.parent.mkdir(parents=True,exist_ok=True)
    old=extension.read_bytes() if extension.exists() else None
    missions=home/'.config/martin/missions.json';old_missions=missions.read_bytes()
    places=json.loads(old_missions)
    places.update({'QA Saved Alpha':dict(goal='Keep alpha reachable',created=1),'QA Saved Beta':dict(goal='Keep beta reachable',created=2)})
    staging=missions.with_suffix('.tmp');staging.write_text(json.dumps(places));staging.replace(missions)
    directory=home/'.local/share/applications'
    fixtures=[directory/'martin-rank-editor-qa.desktop',directory/'martin-rank-palette-qa.desktop']
    for path,title in zip(fixtures,['QA Exact Editor','QA Palette Helper']):
        path.write_text('[Desktop Entry]\nType=Application\nName='+title+'\nExec=true\nIcon=utilities-terminal\nTerminal=false\n')
    extension.write_text(json.dumps({
        'qa.palette':dict(label='QA Palette',aliases=['qaled'],action='true'),
        'qa.twin-one':dict(label='QA Twin',action='true'),
        'qa.twin-two':dict(label='QA Twin',action='true')}))
    try:
        await asyncio.sleep(2);await ipc('previewReloadCommands');await ipc('previewReloadMissions');await asyncio.sleep(1)
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name)
            monitor=json.loads(await asyncio.to_thread(run,['hyprctl','monitors','-j']))[0]
            await asyncio.to_thread(run,['/tmp/martin-qa-pointer','move','1','1',str(monitor['width']),str(monitor['height'])])
            rows=await query('QA Exact Editor')
            exact=[row for row in rows if row['title']=='QA Exact Editor' and row['kind'] in ['app','cmd']]
            assert len(exact)==1 and exact[0]['kind']=='app',(name,'duplicate app',rows)
            rows=await query('QA Palette')
            assert rows[0]['title']=='QA Palette' and rows[0]['kind']=='cmd',(name,'exact command outranked',rows)
            rows=await query('qaled');assert rows[0]['title']=='QA Palette',(name,'alias',rows)
            rows=await query('Please could you open QA Exact Editor please')
            assert rows[0]['title']=='QA Exact Editor' and rows[0]['kind']=='app',(name,'polite launch',rows)
            rows=await query('log out')
            assert sum(row['id']=='cmd:system.logout' for row in rows)==1,(name,'duplicate logout',rows)
            rows=await query('QA Twin')
            assert {row['id'] for row in rows if row['title']=='QA Twin' and row['kind']=='cmd'}=={'cmd:qa.twin-one','cmd:qa.twin-two'},(name,'distinct actions lost',rows)
            rows=await query('QA Saved')
            assert {row['title'] for row in rows if row['kind']=='mission'}=={'QA Saved Alpha','QA Saved Beta'},(name,'saved missions merged',rows)
            await query('QA Exact Editor')
            state=await category(2);assert state['items'] and all(row['category']=='apps' for row in state['items']),state
            state=await category(4);assert not state['items'] and state['emptyMessage'],state
            state=await category(5);assert len(state['items'])==1 and state['items'][0]['kind']=='ask',state
            await query('Design');state=await category(3)
            assert state['items'] and all(row['category']=='missions' for row in state['items']),state
            await query('QA Palette');state=await category(4)
            assert state['items'] and all(row['category']=='commands' for row in state['items']),state
            await category(1)
            await click_category('commands');await click_category('all')
            output=Path.home()/'diagnostics/martin-ux-release/08-categories';output.mkdir(parents=True,exist_ok=True)
            await asyncio.sleep(.7)
            await asyncio.to_thread(run,['grim',str(output/(name+'.png'))])
            # Closing restores the universal category while preserving the thought.
            await category(4);await key('-k','Escape');await ipc('intent');await asyncio.sleep(.3)
            assert (await form())['category']=='all',(name,'category not reset')
            print('PASS',name,'ranking/dedup plus all five categories, empty feedback and reopening',flush=True)
    finally:
        if old is None:extension.unlink(missing_ok=True)
        else:extension.write_bytes(old)
        for path in fixtures:path.unlink(missing_ok=True)
        staging=missions.with_suffix('.tmp');staging.write_bytes(old_missions);staging.replace(missions)
        await ipc('previewReloadMissions')
        await ipc('previewReloadCommands');await ipc('dismiss')

asyncio.run(main())
