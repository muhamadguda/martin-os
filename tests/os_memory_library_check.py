"""Real offline memory edits, pin context, reviewed exclusions and restored recall."""
import asyncio,json,time
from pathlib import Path
from unittest.mock import patch
from os_intent_continuity_check import home,ipc,key,realm,run
from martin import memory_control as M
async def form():return json.loads(await ipc('memoryForm'))
async def ready(check):
 end=time.monotonic()+10
 while True:
  s=await form()
  if check(s):return s
  assert time.monotonic()<end,s
  await asyncio.sleep(.12)
async def click(point):
 m=json.loads(run(['hyprctl','monitors','-j']))[0]
 assert 0<point['x']<m['width'] and 0<point['y']<m['height'],point
 run(['/tmp/martin-qa-pointer','click',str(round(point['x'])),str(round(point['y'])),str(m['width']),str(m['height'])]);await asyncio.sleep(.25)
async def main():
 notes=home/'Martin/memory';notes.mkdir(parents=True,exist_ok=True)
 try:
  for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
   path=notes/('qa-'+name+'-memory.md');path.write_text('# '+name.title()+' preference\nI prefer quiet blue spaces.')
   await realm(name);await ipc('previewAgentEndpoint','ws://127.0.0.1:1');await ipc('memory');s=await ready(lambda s:s.get('open') and not s.get('busy'))
   await click(s['search']);await key('-M','ctrl','-k','a','-m','ctrl',name+' preference');s=await ready(lambda s:not s.get('busy') and len(s.get('items',[]))==1 and s['items'][0]['path']==str(path))
   await click(s['rows'][0]['point']);s=await ready(lambda s:s.get('loaded') and not s.get('busy'))
   if 'Source changed' in s['receipt']:
    await click(s['reload']);s=await ready(lambda s:s.get('loaded') and not s.get('busy') and 'Source changed' not in s['receipt'])
   await click(s['editor']);await key('-M','ctrl','-k','a','-m','ctrl',name.title()+' preference: warm amber spaces.')
   await key('-k','Escape');await asyncio.sleep(.2);await ipc('memory');s=await ready(lambda s:s.get('open') and not s.get('busy'));await click(s['rows'][0]['point']);s=await ready(lambda s:s.get('loaded') and not s.get('busy'))
   assert 'warm amber' in s['body'];await click(s['save']);s=await ready(lambda s:'Memory note saved.' in s.get('receipt','') and not s.get('busy'));assert 'warm amber' in path.read_text()
   await click(s['pin']);s=await ready(lambda s:not s.get('busy') and s.get('selected',{}).get('pinned'))
   with patch.object(Path,'home',return_value=home):assert 'warm amber' in M.pinned_context(name)
   await click(s['forget']);s=await ready(lambda s:s.get('confirming'));assert not s['selected']['forgotten'];await click(s['forget']);s=await ready(lambda s:not s.get('busy') and s.get('selected',{}).get('forgotten'))
   assert path.exists() and not s['items'];await click(s['excluded']);s=await ready(lambda s:len(s.get('items',[]))==1 and s['filter']=='forgotten')
   run(['grim',f'/home/guda/diagnostics/martin-ux-release/23-{name}-memory.png'])
   await click(s['forget']);s=await ready(lambda s:not s.get('busy') and not s.get('selected',{}).get('forgotten'));await click(s['active'])
   s=await ready(lambda s:len(s.get('items',[]))==1 and s['filter']=='active')
   print('PASS',name,'retained offline draft, real edit, future-request pin, reviewed exclusion and restore',flush=True)
 finally:await ipc('dismiss')
if __name__=="__main__":asyncio.run(main())
