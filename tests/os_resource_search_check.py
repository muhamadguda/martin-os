"""Actual local source search and preview across all realms, with stale-query isolation."""
import asyncio,json,time
from pathlib import Path
from os_intent_continuity_check import home,ipc,key,realm,run,form,replace,wait
from resource_search_check import fixture

async def main():
    fixture(home)
    shots=Path('/home/guda/diagnostics/martin-ux-release/16-search');shots.mkdir(parents=True,exist_ok=True)
    async def preview():return json.loads(await ipc('resourceForm'))
    async def ready():
        until=time.monotonic()+8
        while True:
            s=await preview()
            if s.get('open') and s.get('ready') and not s.get('busy'):return s
            assert time.monotonic()<until,s
            await asyncio.sleep(.1)
    try:
        m=json.loads(run(['hyprctl','monitors','-j']))[0]
        run(['/tmp/martin-qa-pointer','move','1','1',str(m['width']),str(m['height'])])
        for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
            await realm(name);await ipc('intent');await asyncio.sleep(.4)
            await replace('Aurora');await wait(lambda s:not s['resourceBusy'] and {'file','memory','output'}.issubset({x['kind'] for x in s['items']}))
            for digit,category,kind,body in [('6','files','file','Current source details'),('7','memory','memory','calm blue'),('8','results','output','delivery is ready')]:
                await key('-M','alt','-k',digit,'-m','alt');s=await wait(lambda s:s['category']==category and len(s['items'])==1)
                assert s['items'][0]['kind']==kind and s['items'][0]['path'],s
                await key('-k','Return');s=await ready();assert s['detail']['ok'] and body in s['body'],(name,s)
                assert 0<s['back']['y']<m['height'] and s['reveal']['enabled'],s
                if kind=='file':assert '<b>remain literal</b>' in s['body']
                if kind=='output':assert s['rich'] and s['source']['enabled'],'Saved results must render and open their source offline'
                run(['grim',str(shots/(name+'-'+category+'.png'))]);await key('-k','Escape');await asyncio.sleep(.2);assert not (await preview())['open']
                await ipc('intent');await asyncio.sleep(.2);await replace('Aurora');await wait(lambda s:not s['resourceBusy'] and any(x['kind']==kind for x in s['items']))
            # A finished older process cannot publish under the newer query.
            await replace('Aurora');await replace('NoMatchingSourceZebra');await key('-M','alt','-k','6','-m','alt')
            s=await wait(lambda s:not s['resourceBusy']);assert not s['items'] and 'No matches' in s['emptyMessage'],s
            await ipc('dismiss');print('PASS',name,'files/memory/results categories, actual current-source previews, offline truth, Escape and stale-query isolation',flush=True)
    finally:await ipc('dismiss')
asyncio.run(main())
