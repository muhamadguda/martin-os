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
async def main():
    extension=home/'.config/omarchy/extensions/omarchy-menu.jsonc';extension.parent.mkdir(parents=True,exist_ok=True)
    old=extension.read_bytes() if extension.exists() else None
    directory=home/'.local/share/applications'
    fixtures=[directory/'martin-rank-editor-qa.desktop',directory/'martin-rank-palette-qa.desktop']
    for path,title in zip(fixtures,['QA Exact Editor','QA Palette Helper']):
        path.write_text('[Desktop Entry]\nType=Application\nName='+title+'\nExec=true\nIcon=utilities-terminal\nTerminal=false\n')
    extension.write_text(json.dumps({
        'qa.palette':dict(label='QA Palette',aliases=['qaled'],action='true'),
        'qa.twin-one':dict(label='QA Twin',action='true'),
        'qa.twin-two':dict(label='QA Twin',action='true')}))
    try:
        await asyncio.sleep(2);await ipc('previewReloadCommands');await asyncio.sleep(1)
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
            print('PASS',name,'native/catalog app dedup, exact ranking, aliases, polite launch, command identity',flush=True)
    finally:
        if old is None:extension.unlink(missing_ok=True)
        else:extension.write_bytes(old)
        for path in fixtures:path.unlink(missing_ok=True)
        await ipc('previewReloadCommands');await ipc('dismiss')

asyncio.run(main())
