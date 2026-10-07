"""Native historical corrections and explicit reload after a stale draft."""
import asyncio,json,uuid
from pathlib import Path
from unittest.mock import patch
from os_intent_continuity_check import home,ipc,key,realm,run
from os_memory_library_check import form,ready,click
from martin import memory_control as M
async def search_source(query,path):
 await ipc('memory');s=await ready(lambda s:s.get('open') and not s.get('busy'));await click(s['search']);await key('-M','ctrl','-k','a','-m','ctrl',query)
 s=await ready(lambda s:not s.get('busy') and len(s.get('items',[]))==1 and s['items'][0]['path']==str(path))
 await click(s['rows'][0]['point']);s=await ready(lambda s:s.get('loaded') and not s.get('busy'))
 if 'Source changed' in s['receipt']:await click(s['reload']);s=await ready(lambda s:not s.get('busy') and 'Source changed' not in s.get('receipt',''))
 return s
async def main():
 logs=home/'Martin/logs';logs.mkdir(parents=True,exist_ok=True);path=logs/'2099-12-31.jsonl';original=''
 try:
  for name in ['halo','monolith','solace','vanguard','atlas','tide','observatory']:
   record={'ts':'2026-10-01T13:00:00','heard':name+' exchange question '+uuid.uuid4().hex[:8],'reply':'Old red preference.'};original+=json.dumps(record)+'\n';path.write_text(original)
   await realm(name);s=await search_source(name+' exchange question',path)
   assert s['selected']['kind']=='exchange';await click(s['editor']);await key('-M','ctrl','-k','a','-m','ctrl',name+' corrected preference is amber.');await click((await form())['save'])
   s=await ready(lambda s:not s.get('busy') and s.get('receipt','').startswith('Correction saved'))
   assert path.read_text()==original and s['selected']['kind']=='note'
   with patch.object(Path,'home',return_value=home):assert next(i for i in M.listing(name+' exchange question')['items'] if i['kind']=='exchange')['forgotten']
   print('PASS',name,'native correction note and unchanged conversation history',flush=True)
  await realm('halo');note=home/'Martin/memory/qa-stale.md';note.write_text('QA stale memory: original blue.')
  s=await search_source('QA stale memory',note);await click(s['editor']);await key('-M','ctrl','-k','a','-m','ctrl','QA stale memory: proposed amber.')
  note.write_text('QA stale memory: independent green edit.');await click((await form())['save']);s=await ready(lambda s:not s.get('busy') and 'source changed' in s.get('receipt','').lower())
  assert 'proposed amber' in s['body'] and 'green' in note.read_text()
  await click(s['refresh']);s=await ready(lambda s:not s.get('busy') and 'Reload source' in s.get('receipt',''));await click(s['save']);await ready(lambda s:not s.get('busy') and 'source changed' in s.get('receipt','').lower())
  await click((await form())['reload']);s=await ready(lambda s:not s.get('busy') and 'independent green' in s.get('body',''))
  assert note.read_text().endswith('independent green edit.');print('PASS stale native draft retained; refresh cannot grant overwrite; explicit reload displays newer source',flush=True)
 finally:await ipc('dismiss')
asyncio.run(main())
